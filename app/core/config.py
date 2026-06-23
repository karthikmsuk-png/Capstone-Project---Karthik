"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the GenAI Document Assistant."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "GenAI Document Assistant"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"

    # Server
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    gradio_port: int = 7860

    # Paths
    base_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2])
    data_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2] / "data")
    upload_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[2] / "data" / "uploads"
    )
    chroma_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[2] / "data" / "chroma_db"
    )

    # OpenAI / LLM
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"

    # LangSmith
    langchain_tracing_v2: bool = True
    langchain_api_key: str = ""
    langchain_project: str = "genai-doc-assistant"

    # RAG / retrieval
    chunk_size: int = 200
    chunk_overlap: int = 40
    top_k: int = 5
    similarity_threshold: float = 0.35

    # Upload constraints
    max_file_size_mb: int = 25
    allowed_extensions: tuple[str, ...] = (
        ".pdf",
        ".txt",
        ".csv",
        ".xlsx",
        ".xls",
        ".json",
        ".yaml",
        ".yml",
    )

    def ensure_directories(self) -> None:
        """Create required directories if they do not exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.chroma_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings
