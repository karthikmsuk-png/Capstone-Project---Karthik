"""Shared utility helpers."""

import hashlib
import re
from pathlib import Path
from typing import Iterable


def sanitize_filename(filename: str) -> str:
    """Return a filesystem-safe filename."""
    cleaned = re.sub(r"[^\w.\-]", "_", filename.strip())
    return cleaned or "document"


def compute_file_hash(content: bytes) -> str:
    """Compute SHA-256 hash for uploaded content."""
    return hashlib.sha256(content).hexdigest()


def clean_text(text: str) -> str:
    """Remove junk characters and normalize whitespace."""
    if not text:
        return ""

    text = text.replace("\x00", " ")
    text = re.sub(r"[\x01-\x08\x0b\x0c\x0e-\x1f]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def validate_non_empty_text(text: str, min_length: int = 10) -> bool:
    """Validate that extracted text has meaningful content."""
    return bool(text and len(text.strip()) >= min_length)


def format_sources(sources: Iterable[dict]) -> str:
    """Format source metadata for display."""
    lines: list[str] = []
    for idx, source in enumerate(sources, start=1):
        filename = source.get("filename", "unknown")
        chunk_id = source.get("chunk_id", "n/a")
        score = source.get("score", 0.0)
        lines.append(f"{idx}. **{filename}** (chunk: {chunk_id}, relevance: {score:.2f})")
    return "\n".join(lines)
