from pathlib import Path

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "RAG Research Assistant"
    environment: str = "development"
    api_prefix: str = "/api"
    debug: bool = True
    data_dir_name: str = "data"
    uploads_dir_name: str = "uploads"
    database_file_name: str = "app.db"
    chunk_size: int = 1000
    chunk_overlap: int = 200
    embedding_provider: str = "local"
    llm_provider: str = "gemini"
    openai_api_key: str | None = None
    gemini_api_key: str | None = None
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chat_model: str = "gpt-4o-mini"
    gemini_model: str = "gemini-1.5-flash"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None
    qdrant_collection_name: str = "document_chunks"
    qdrant_timeout_seconds: float = 10.0
    default_top_k: int = 5
    retrieval_score_threshold: float = 0.3
    prompt_history_message_limit: int = 4

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @computed_field
    @property
    def backend_dir(self) -> Path:
        return Path(__file__).resolve().parents[2]

    @computed_field
    @property
    def data_dir(self) -> Path:
        return self.backend_dir / self.data_dir_name

    @computed_field
    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / self.uploads_dir_name

    @computed_field
    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.data_dir / self.database_file_name}"


settings = Settings()
