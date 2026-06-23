"""Text chunking service with fixed size, overlap, and semantic boundaries."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

import tiktoken

from app.core.config import Settings, get_settings


@dataclass
class TextChunk:
    """Represents a chunk of document text with metadata."""

    chunk_id: str
    text: str
    token_count: int
    metadata: dict


class ChunkingService:
    """Split documents into retrieval-friendly chunks."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.encoding = tiktoken.get_encoding("cl100k_base")

    def chunk_document(
        self,
        text: str,
        filename: str,
        document_id: str,
    ) -> List[TextChunk]:
        """Chunk text using semantic boundaries with fixed token size and overlap."""
        sections = self._split_semantic_sections(text)
        chunks: List[TextChunk] = []
        chunk_index = 0

        for section in sections:
            tokens = self.encoding.encode(section)
            if not tokens:
                continue

            start = 0
            while start < len(tokens):
                end = min(start + self.settings.chunk_size, len(tokens))
                chunk_tokens = tokens[start:end]
                chunk_text = self.encoding.decode(chunk_tokens).strip()

                if chunk_text:
                    chunks.append(
                        TextChunk(
                            chunk_id=f"{document_id}_chunk_{chunk_index}",
                            text=chunk_text,
                            token_count=len(chunk_tokens),
                            metadata={
                                "filename": filename,
                                "document_id": document_id,
                                "chunk_id": f"{document_id}_chunk_{chunk_index}",
                                "chunk_index": chunk_index,
                            },
                        )
                    )
                    chunk_index += 1

                if end >= len(tokens):
                    break
                start = max(end - self.settings.chunk_overlap, start + 1)

        return chunks

    @staticmethod
    def _split_semantic_sections(text: str) -> List[str]:
        """Split text on paragraph and sentence boundaries."""
        paragraphs = re.split(r"\n\s*\n", text)
        sections: List[str] = []

        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            if len(paragraph) > 1500:
                sentences = re.split(r"(?<=[.!?])\s+", paragraph)
                sections.extend(s.strip() for s in sentences if s.strip())
            else:
                sections.append(paragraph)

        return sections or [text]
