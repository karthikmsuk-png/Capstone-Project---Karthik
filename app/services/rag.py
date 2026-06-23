"""Retrieval-Augmented Generation pipeline."""

from __future__ import annotations

from typing import List

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from app.core.config import Settings, get_settings
from app.core.logging_config import setup_logging
from app.services.vector_store import VectorStoreService

logger = setup_logging(name="rag")


RAG_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are an enterprise document assistant. Answer ONLY using the provided context. "
            "If the context does not contain enough information, say you cannot answer from the "
            "provided documents. Do not invent facts. Be concise, accurate, and well formatted.",
        ),
        (
            "human",
            "Context:\n{context}\n\nQuestion:\n{question}\n\nProvide a clear, well-formatted answer.",
        ),
    ]
)


class RAGService:
    """Combine retrieval results with LLM generation."""

    NO_MATCH_MESSAGE = "No Match found. Please retry"

    def __init__(
        self,
        settings: Settings | None = None,
        vector_store: VectorStoreService | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.vector_store = vector_store or VectorStoreService(self.settings)
        self.llm = ChatOpenAI(
            model=self.settings.openai_model,
            temperature=0,
            openai_api_key=self.settings.openai_api_key or None,
        )

    def retrieve(self, question: str) -> List[dict]:
        """Retrieve top relevant chunks for a user question."""
        return self.vector_store.similarity_search(question)

    def filter_relevant_chunks(self, chunks: List[dict]) -> List[dict]:
        """Filter chunks below similarity threshold to reduce noise."""
        return [
            chunk
            for chunk in chunks
            if chunk.get("score", 0.0) >= self.settings.similarity_threshold
        ]

    def build_context(self, chunks: List[dict]) -> str:
        """Build grounded context string from retrieved chunks."""
        sections: List[str] = []
        for idx, chunk in enumerate(chunks, start=1):
            filename = chunk.get("filename", "unknown")
            sections.append(
                f"[Source {idx}: {filename} | score={chunk.get('score', 0.0)}]\n{chunk['text']}"
            )
        return "\n\n".join(sections)

    def generate_answer(self, question: str, context: str) -> str:
        """Generate a grounded answer from retrieved context."""
        chain = RAG_PROMPT | self.llm
        response = chain.invoke({"context": context, "question": question})
        return response.content.strip()

    def query(self, question: str) -> dict:
        """End-to-end RAG query with no-match handling."""
        if not self.vector_store.has_documents():
            return {
                "answer": self.NO_MATCH_MESSAGE,
                "sources": [],
                "matched": False,
            }

        retrieved = self.retrieve(question)
        relevant = self.filter_relevant_chunks(retrieved)

        if not relevant:
            logger.info("No semantic match found for question.")
            return {
                "answer": self.NO_MATCH_MESSAGE,
                "sources": [],
                "matched": False,
            }

        context = self.build_context(relevant)
        answer = self.generate_answer(question, context)
        sources = [
            {
                "filename": chunk.get("filename", "unknown"),
                "chunk_id": chunk.get("chunk_id"),
                "score": chunk.get("score", 0.0),
            }
            for chunk in relevant
        ]

        return {
            "answer": answer,
            "sources": sources,
            "matched": True,
            "context_chunks": relevant,
        }
