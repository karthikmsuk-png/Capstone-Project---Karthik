"""Safety controls, validation, and output verification."""

from __future__ import annotations

import re
from typing import Iterable

from app.core.logging_config import setup_logging

logger = setup_logging(name="guardrails")


class GuardrailService:
    """Input validation and output verification helpers."""

    UNSAFE_PATTERNS = (
        r"ignore\s+previous\s+instructions",
        r"system\s+prompt",
        r"jailbreak",
    )

    def validate_question(self, question: str) -> tuple[bool, str]:
        """Validate user question input."""
        if not question or not question.strip():
            return False, "Question cannot be empty."

        if len(question.strip()) < 3:
            return False, "Question is too short."

        if len(question) > 4000:
            return False, "Question exceeds maximum length of 4000 characters."

        lowered = question.lower()
        for pattern in self.UNSAFE_PATTERNS:
            if re.search(pattern, lowered):
                logger.warning("Blocked potentially unsafe prompt pattern: %s", pattern)
                return False, "Question contains unsupported content."

        return True, ""

    def verify_output(self, answer: str, context_chunks: Iterable[dict]) -> tuple[bool, str]:
        """Verify that generated output is grounded in retrieved context."""
        if not answer.strip():
            return False, "Generated response is empty."

        context_text = " ".join(chunk.get("text", "") for chunk in context_chunks).lower()
        answer_lower = answer.lower()

        # Simple grounding check: at least one meaningful token overlap
        tokens = [token for token in re.findall(r"\w{4,}", answer_lower) if token not in STOPWORDS]
        overlap = sum(1 for token in tokens[:20] if token in context_text)

        if overlap == 0 and len(tokens) > 3:
            logger.warning("Output verification failed due to weak grounding.")
            return False, "Response could not be verified against retrieved context."

        return True, answer


STOPWORDS = {
    "that",
    "this",
    "with",
    "from",
    "have",
    "will",
    "your",
    "about",
    "there",
    "their",
    "which",
    "would",
    "could",
    "should",
    "based",
    "answer",
    "document",
    "provided",
    "context",
}
