"""LangGraph agent workflow for document Q&A."""

from __future__ import annotations

from typing import Literal, TypedDict

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph

from app.core.config import Settings, get_settings
from app.core.logging_config import setup_logging
from app.services.guardrails import GuardrailService
from app.services.monitoring import MonitoringService
from app.services.rag import RAGService
from app.utils.helpers import format_sources

logger = setup_logging(name="agents")


class AgentState(TypedDict):
    """Shared state passed between LangGraph nodes."""

    question: str
    plan: str
    retrieved_chunks: list
    analysis: str
    answer: str
    sources: list
    matched: bool
    error: str


class AgentOrchestrator:
    """Multi-agent workflow: Planner -> Retriever -> Reasoning -> Response -> Verification."""

    NO_MATCH_MESSAGE = "No Match found. Please retry"

    def __init__(
        self,
        settings: Settings | None = None,
        rag_service: RAGService | None = None,
        guardrails: GuardrailService | None = None,
        monitoring: MonitoringService | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.rag_service = rag_service or RAGService(self.settings)
        self.guardrails = guardrails or GuardrailService()
        self.monitoring = monitoring or MonitoringService()
        self.llm = ChatOpenAI(
            model=self.settings.openai_model,
            temperature=0,
            openai_api_key=self.settings.openai_api_key or None,
        )
        self.graph = self._build_graph()

    def _build_graph(self):
        graph = StateGraph(AgentState)
        graph.add_node("planner", self.planner_node)
        graph.add_node("retriever", self.retriever_node)
        graph.add_node("reasoning", self.reasoning_node)
        graph.add_node("response", self.response_node)
        graph.add_node("verification", self.verification_node)

        graph.add_edge(START, "planner")
        graph.add_edge("planner", "retriever")
        graph.add_conditional_edges(
            "retriever",
            self.route_after_retrieval,
            {"continue": "reasoning", "no_match": END},
        )
        graph.add_edge("reasoning", "response")
        graph.add_edge("response", "verification")
        graph.add_edge("verification", END)
        return graph.compile()

    def planner_node(self, state: AgentState) -> AgentState:
        """Decide the steps required to answer the question."""
        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "You are a planning agent. Create a concise step-by-step plan to answer "
                    "the user's question using enterprise documents.",
                ),
                ("human", "Question: {question}"),
            ]
        )
        plan = (prompt | self.llm).invoke({"question": state["question"]}).content.strip()
        logger.info("Planner completed.")
        return {**state, "plan": plan}

    def retriever_node(self, state: AgentState) -> AgentState:
        """Fetch relevant content from the knowledge base."""
        retrieved = self.rag_service.retrieve(state["question"])
        relevant = self.rag_service.filter_relevant_chunks(retrieved)
        matched = bool(relevant)
        sources = [
            {
                "filename": chunk.get("filename", "unknown"),
                "chunk_id": chunk.get("chunk_id"),
                "score": chunk.get("score", 0.0),
            }
            for chunk in relevant
        ]
        logger.info("Retriever found %s relevant chunks.", len(relevant))
        return {
            **state,
            "retrieved_chunks": relevant,
            "sources": sources,
            "matched": matched,
            "answer": self.NO_MATCH_MESSAGE if not matched else state.get("answer", ""),
        }

    def route_after_retrieval(self, state: AgentState) -> Literal["continue", "no_match"]:
        return "no_match" if not state.get("matched") else "continue"

    def reasoning_node(self, state: AgentState) -> AgentState:
        """Analyze retrieved content before generating the final answer."""
        context = self.rag_service.build_context(state["retrieved_chunks"])
        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "You are a reasoning agent. Analyze the retrieved context and identify "
                    "key facts needed to answer the question accurately.",
                ),
                (
                    "human",
                    "Plan:\n{plan}\n\nContext:\n{context}\n\nQuestion:\n{question}",
                ),
            ]
        )
        analysis = (
            prompt | self.llm
        ).invoke(
            {
                "plan": state["plan"],
                "context": context,
                "question": state["question"],
            }
        ).content.strip()
        logger.info("Reasoning agent completed analysis.")
        return {**state, "analysis": analysis}

    def response_node(self, state: AgentState) -> AgentState:
        """Generate the final formatted response."""
        context = self.rag_service.build_context(state["retrieved_chunks"])
        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "You are a response agent. Produce a well-formatted, grounded answer "
                    "using ONLY the provided analysis and context.",
                ),
                (
                    "human",
                    "Analysis:\n{analysis}\n\nContext:\n{context}\n\nQuestion:\n{question}",
                ),
            ]
        )
        answer = (
            prompt | self.llm
        ).invoke(
            {
                "analysis": state["analysis"],
                "context": context,
                "question": state["question"],
            }
        ).content.strip()
        logger.info("Response agent generated answer.")
        return {**state, "answer": answer}

    def verification_node(self, state: AgentState) -> AgentState:
        """Verify output quality and grounding."""
        is_valid, result = self.guardrails.verify_output(
            state["answer"],
            state.get("retrieved_chunks", []),
        )
        if not is_valid:
            return {**state, "error": result, "answer": self.NO_MATCH_MESSAGE, "matched": False}

        formatted = self._format_response(result, state.get("sources", []))
        return {**state, "answer": formatted, "error": ""}

    @staticmethod
    def _format_response(answer: str, sources: list) -> str:
        source_block = format_sources(sources)
        return f"## Answer\n\n{answer}\n\n## Sources\n\n{source_block}"

    def ask(self, question: str) -> dict:
        """Run the full agent workflow for a user question."""
        is_valid, error = self.guardrails.validate_question(question)
        if not is_valid:
            return {
                "answer": error,
                "sources": [],
                "matched": False,
                "plan": "",
                "analysis": "",
            }

        initial_state: AgentState = {
            "question": question.strip(),
            "plan": "",
            "retrieved_chunks": [],
            "analysis": "",
            "answer": "",
            "sources": [],
            "matched": False,
            "error": "",
        }

        final_state = self.graph.invoke(initial_state)
        self.monitoring.record_event(
            "question_asked",
            {
                "question": question[:200],
                "matched": final_state.get("matched", False),
                "source_count": len(final_state.get("sources", [])),
            },
        )

        return {
            "answer": final_state.get("answer", self.NO_MATCH_MESSAGE),
            "sources": final_state.get("sources", []),
            "matched": final_state.get("matched", False),
            "plan": final_state.get("plan", ""),
            "analysis": final_state.get("analysis", ""),
            "error": final_state.get("error", ""),
        }
