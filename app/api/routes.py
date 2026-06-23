"""FastAPI route handlers."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.agents.workflow import AgentOrchestrator
from app.core.logging_config import setup_logging
from app.services.document_service import DocumentService
from app.services.ingestion import DocumentIngestionError
from app.services.monitoring import MonitoringService

logger = setup_logging(name="api.routes")
router = APIRouter()

document_service = DocumentService()
agent_orchestrator = AgentOrchestrator(
    monitoring=document_service.monitoring,
)
monitoring_service = document_service.monitoring


@router.get("/Health-check")
async def health_check() -> dict:
    """Validate that the API is running."""
    return {"status": "ok", "message": "API is up and running"}


@router.post("/Upload-Document")
async def upload_document(file: UploadFile = File(...)) -> dict:
    """Upload and index an enterprise document."""
    try:
        content = await file.read()
        if not file.filename:
            raise HTTPException(status_code=400, detail="Filename is required.")

        result = document_service.process_upload(file.filename, content)
        return result
    except DocumentIngestionError as exc:
        logger.error("Upload failed: %s", exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected upload error")
        raise HTTPException(status_code=500, detail="Failed to process document.") from exc


@router.post("/ask-questions")
@router.post("/ask-quesitons")
async def ask_questions(payload: dict) -> dict:
    """Ask a natural language question against indexed documents."""
    question = payload.get("question", "")
    try:
        result = agent_orchestrator.ask(question)
        return result
    except Exception as exc:
        logger.exception("Question processing failed")
        raise HTTPException(status_code=500, detail="Failed to process question.") from exc


@router.get("/monitoring/summary")
async def monitoring_summary() -> dict:
    """Return local monitoring metrics for dashboard charts."""
    return monitoring_service.get_summary()


@router.get("/uploads")
async def list_uploads() -> dict:
    """Return a list of uploaded filenames."""
    try:
        files = document_service.list_uploads()
        return {"uploads": files}
    except Exception:
        logger.exception("Failed to list uploads")
        raise HTTPException(status_code=500, detail="Failed to list uploads.")


@router.post("/Delete-Document")
async def delete_document(payload: dict) -> dict:
    """Delete an uploaded document by filename."""
    filename = payload.get("filename")
    if not filename:
        raise HTTPException(status_code=400, detail="filename is required")

    result = document_service.delete_upload(filename)
    if result.get("status") != "success":
        raise HTTPException(status_code=500, detail=result.get("message", "Delete failed"))
    return result
