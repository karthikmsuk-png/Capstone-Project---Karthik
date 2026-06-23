"""Document processing orchestration service."""

from __future__ import annotations

from app.core.logging_config import setup_logging
from app.services.chunking import ChunkingService
from app.services.ingestion import DocumentIngestionError, DocumentIngestionService
from app.services.monitoring import MonitoringService
from app.services.vector_store import VectorStoreService
from app.utils.helpers import compute_file_hash

logger = setup_logging(name="document_service")


class DocumentService:
    """Orchestrate upload, ingestion, chunking, and indexing."""

    def __init__(
        self,
        ingestion: DocumentIngestionService | None = None,
        chunking: ChunkingService | None = None,
        vector_store: VectorStoreService | None = None,
        monitoring: MonitoringService | None = None,
    ) -> None:
        self.ingestion = ingestion or DocumentIngestionService()
        self.chunking = chunking or ChunkingService()
        self.vector_store = vector_store or VectorStoreService()
        self.monitoring = monitoring or MonitoringService()

    def process_upload(self, filename: str, content: bytes) -> dict:
        """Validate, extract, chunk, and index an uploaded document."""
        self.ingestion.validate_file(filename, len(content))
        self.ingestion.save_upload(filename, content)

        text = self.ingestion.extract_text(filename, content)
        document_id = compute_file_hash(content)[:16]
        chunks = self.chunking.chunk_document(text, filename, document_id)
        indexed = self.vector_store.add_chunks(chunks)

        result = {
            "filename": filename,
            "document_id": document_id,
            "characters_extracted": len(text),
            "chunks_indexed": indexed,
            "status": "success",
        }
        self.monitoring.record_event("document_upload", result)
        logger.info("Processed upload: %s (%s chunks)", filename, indexed)
        return result

    def list_uploads(self) -> list[str]:
        """Return a list of uploaded filenames found in the uploads directory."""
        upload_dir = self.ingestion.settings.upload_dir
        files = [p.name for p in upload_dir.glob("*") if p.is_file()]
        return files

    def delete_upload(self, filename: str) -> dict:
        """Delete an uploaded file and remove its indexed vectors.

        Returns a result dict indicating success or failure.
        """
        upload_dir = self.ingestion.settings.upload_dir
        target = upload_dir / filename
        if not target.exists():
            return {"status": "error", "message": "File not found."}

        try:
            # Remove indexed vectors by filename metadata
            deleted = self.vector_store.delete_by_filename(filename)
            target.unlink()
            self.monitoring.record_event("document_delete", {"filename": filename})
            logger.info("Deleted upload %s and removed %s vector entries", filename, deleted)
            return {"status": "success", "deleted_vectors": deleted}
        except Exception as exc:
            logger.exception("Failed to delete upload %s", filename)
            return {"status": "error", "message": str(exc)}
