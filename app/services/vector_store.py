"""ChromaDB vector store for semantic search."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import List

import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_openai import OpenAIEmbeddings

from app.core.config import Settings, get_settings
from app.core.logging_config import setup_logging
from app.services.chunking import TextChunk

logger = setup_logging(name="vector_store")


class VectorStoreService:
    """Generate embeddings and store them in ChromaDB."""

    COLLECTION_NAME = "enterprise_documents"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.embeddings = OpenAIEmbeddings(
            model=self.settings.embedding_model,
            openai_api_key=self.settings.openai_api_key or None,
        )
        self.client = None
        self.collection = None
        self._initialize_collection()

    def _initialize_collection(self) -> None:
        """Create the vector store, recovering to a fresh DB path if the persisted config is stale."""
        candidate_paths = [Path(self.settings.chroma_dir)]
        fallback_dir = Path(self.settings.chroma_dir).parent / f"{Path(self.settings.chroma_dir).name}_recovery"
        candidate_paths.append(fallback_dir)

        last_exc = None
        for index, chroma_dir in enumerate(candidate_paths):
            self.client = self._create_client(chroma_dir)
            try:
                self.collection = self.client.get_or_create_collection(
                    name=self.COLLECTION_NAME,
                    metadata={"hnsw:space": "cosine"},
                )
                return
            except Exception as exc:
                last_exc = exc
                if not self._should_reset_chroma(exc):
                    raise
                logger.warning(
                    "Detected incompatible ChromaDB metadata at %s; resetting the store.",
                    chroma_dir,
                )
                self._reset_store(chroma_dir)
                if index == len(candidate_paths) - 1:
                    raise last_exc

    def _create_client(self, chroma_dir: Path | None = None) -> chromadb.PersistentClient:
        path = chroma_dir or Path(self.settings.chroma_dir)
        path.mkdir(parents=True, exist_ok=True)
        return chromadb.PersistentClient(
            path=str(path),
            settings=ChromaSettings(anonymized_telemetry=False),
        )

    @staticmethod
    def _should_reset_chroma(exc: Exception) -> bool:
        text = str(exc)
        return (
            isinstance(exc, KeyError)
            and "_type" in text
        ) or "_load_config_from_json_str_and_migrate" in text or "configuration" in text.lower()

    def _reset_store(self, chroma_dir: Path | None = None) -> None:
        path = chroma_dir or Path(self.settings.chroma_dir)
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
        path.mkdir(parents=True, exist_ok=True)

    def add_chunks(self, chunks: List[TextChunk]) -> int:
        """Embed and index document chunks."""
        if not chunks:
            return 0

        texts = [chunk.text for chunk in chunks]
        ids = [chunk.chunk_id for chunk in chunks]
        metadatas = [chunk.metadata for chunk in chunks]
        vectors = self.embeddings.embed_documents(texts)

        self.collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=vectors,
            metadatas=metadatas,
        )
        logger.info("Indexed %s chunks in ChromaDB", len(chunks))
        return len(chunks)

    def similarity_search(self, query: str, top_k: int | None = None) -> List[dict]:
        """Perform cosine similarity search against indexed chunks."""
        k = top_k or self.settings.top_k
        query_embedding = self.embeddings.embed_query(query)

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )

        matches: List[dict] = []
        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        for doc, metadata, distance in zip(documents, metadatas, distances):
            similarity = 1 - distance
            matches.append(
                {
                    "text": doc,
                    "metadata": metadata or {},
                    "score": round(similarity, 4),
                    "chunk_id": (metadata or {}).get("chunk_id", "n/a"),
                    "filename": (metadata or {}).get("filename", "unknown"),
                }
            )

        return matches

    def has_documents(self) -> bool:
        """Return True if the collection contains indexed documents."""
        return self.collection.count() > 0

    def delete_by_filename(self, filename: str) -> int:
        """Delete all indexed entries matching a filename metadata.

        Returns the number of deleted records when supported by the collection,
        or 0 if the operation could not be completed.
        """
        try:
            # chromadb collection.delete supports a `where` filter
            self.collection.delete(where={"filename": filename})
            logger.info("Deleted documents for filename %s from vector store", filename)
            return 1
        except Exception:
            logger.exception("Failed to delete documents for %s from vector store", filename)
            return 0
