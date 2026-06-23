"""Document ingestion service for multiple file formats."""

from __future__ import annotations

import json
from io import BytesIO, StringIO
from pathlib import Path
import pandas as pd
import yaml
from PyPDF2 import PdfReader

from app.core.config import Settings, get_settings
from app.core.logging_config import setup_logging
from app.utils.helpers import clean_text, validate_non_empty_text

logger = setup_logging(name="ingestion")


class DocumentIngestionError(Exception):
    """Raised when document ingestion fails."""


class DocumentIngestionService:
    """Extract, validate, and clean content from enterprise documents."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def validate_file(self, filename: str, file_size: int) -> None:
        """Validate file type and size before processing."""
        extension = Path(filename).suffix.lower()
        if extension not in self.settings.allowed_extensions:
            allowed = ", ".join(self.settings.allowed_extensions)
            raise DocumentIngestionError(
                f"Unsupported file type '{extension}'. Allowed: {allowed}"
            )

        max_bytes = self.settings.max_file_size_mb * 1024 * 1024
        if file_size > max_bytes:
            raise DocumentIngestionError(
                f"File exceeds maximum size of {self.settings.max_file_size_mb} MB."
            )

    def extract_text(self, filename: str, content: bytes) -> str:
        """Extract raw text based on file extension."""
        extension = Path(filename).suffix.lower()
        logger.info("Extracting content from %s (%s)", filename, extension)

        extractors = {
            ".pdf": self._extract_pdf,
            ".txt": self._extract_txt,
            ".csv": self._extract_csv,
            ".xlsx": self._extract_excel,
            ".xls": self._extract_excel,
            ".json": self._extract_json,
            ".yaml": self._extract_yaml,
            ".yml": self._extract_yaml,
        }

        extractor = extractors.get(extension)
        if not extractor:
            raise DocumentIngestionError(f"No extractor available for {extension}")

        raw_text = extractor(content)
        cleaned = clean_text(raw_text)

        if not validate_non_empty_text(cleaned):
            raise DocumentIngestionError(
                "Document validation failed: extracted content is empty or too short."
            )

        return cleaned

    def _extract_pdf(self, content: bytes) -> str:
        reader = PdfReader(BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)

    def _extract_txt(self, content: bytes) -> str:
        return content.decode("utf-8", errors="ignore")

    def _extract_csv(self, content: bytes) -> str:
        df = pd.read_csv(StringIO(content.decode("utf-8", errors="ignore")))
        return self._dataframe_to_text(df)

    def _extract_excel(self, content: bytes) -> str:
        excel_file = pd.ExcelFile(BytesIO(content))
        sections: list[str] = []
        for sheet in excel_file.sheet_names:
            df = pd.read_excel(excel_file, sheet_name=sheet)
            sections.append(f"Sheet: {sheet}\n{self._dataframe_to_text(df)}")
        return "\n\n".join(sections)

    def _extract_json(self, content: bytes) -> str:
        payload = json.loads(content.decode("utf-8", errors="ignore"))
        return json.dumps(payload, indent=2)

    def _extract_yaml(self, content: bytes) -> str:
        payload = yaml.safe_load(content.decode("utf-8", errors="ignore"))
        return yaml.safe_dump(payload, sort_keys=False)

    @staticmethod
    def _dataframe_to_text(df: pd.DataFrame) -> str:
        if df.empty:
            return ""
        return df.to_csv(index=False)

    def save_upload(self, filename: str, content: bytes) -> Path:
        """Persist uploaded file to disk."""
        safe_name = Path(filename).name
        destination = self.settings.upload_dir / safe_name
        destination.write_bytes(content)
        logger.info("Saved upload to %s", destination)
        return destination
