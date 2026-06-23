"""LangSmith monitoring and observability helpers."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.core.logging_config import setup_logging

logger = setup_logging(name="monitoring")


class MonitoringService:
    """Configure LangSmith tracing and collect local metrics."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.metrics_file: Path = self.settings.data_dir / "monitoring.json"
        self.metrics: list[dict[str, Any]] = []
        self.configure_langsmith()
        self._load_metrics()

    def configure_langsmith(self) -> None:
        """Enable LangSmith tracing when credentials are available."""
        if self.settings.langchain_tracing_v2 and self.settings.langchain_api_key:
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGCHAIN_API_KEY"] = self.settings.langchain_api_key
            os.environ["LANGCHAIN_PROJECT"] = self.settings.langchain_project
            logger.info("LangSmith tracing enabled for project '%s'", self.settings.langchain_project)
        else:
            os.environ["LANGCHAIN_TRACING_V2"] = "false"
            logger.info("LangSmith tracing disabled (missing API key).")

    def record_event(self, event_type: str, payload: dict[str, Any]) -> None:
        """Record a monitoring event for dashboard display."""
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            **payload,
        }
        self.metrics.append(event)
        self._save_metrics()
        logger.info("Monitoring event recorded: %s", event_type)

    def get_summary(self) -> dict[str, Any]:
        """Return aggregated metrics for dashboard charts."""
        uploads = sum(1 for m in self.metrics if m.get("event_type") == "document_upload")
        questions = sum(1 for m in self.metrics if m.get("event_type") == "question_asked")
        matches = sum(
            1
            for m in self.metrics
            if m.get("event_type") == "question_asked" and bool(m.get("matched"))
        )
        no_matches = sum(
            1
            for m in self.metrics
            if m.get("event_type") == "question_asked" and not bool(m.get("matched"))
        )

        return {
            "total_events": len(self.metrics),
            "uploads": uploads,
            "questions": questions,
            "matches": matches,
            "no_matches": no_matches,
            "events": self.metrics[-50:],
        }

    def _load_metrics(self) -> None:
        """Load persisted monitoring metrics from disk."""
        if not self.metrics_file.exists():
            self.metrics = []
            return

        try:
            self.metrics = json.loads(self.metrics_file.read_text(encoding="utf-8"))
        except Exception:
            logger.exception("Failed to load monitoring metrics; starting fresh.")
            self.metrics = []

    def _save_metrics(self) -> None:
        """Persist monitoring metrics to disk."""
        try:
            self.metrics_file.parent.mkdir(parents=True, exist_ok=True)
            self.metrics_file.write_text(
                json.dumps(self.metrics, indent=2), encoding="utf-8"
            )
        except Exception:
            logger.exception("Failed to save monitoring metrics.")
