"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_base_url: str = "http://localhost:8000/v1"
    llm_api_key: str = "not-needed-for-local"
    llm_model: str = "Qwen/Qwen3-4B-Instruct-2507"

    database_url: str = "sqlite:///./data/tariflens.db"
    log_jsonl_path: str = "./logs/inference_metrics.jsonl"
    document_cache_dir: str = "./data/doc_cache"

    # Austrian electricity market defaults (20% USt)
    vat_rate: float = 0.20
    default_annual_consumption_kwh: float = 3500.0

    enable_document_cache: bool = True
    enable_retrieval_cache: bool = True

    embedding_model: str = "intfloat/multilingual-e5-small"
    rag_top_k: int = 5


settings = Settings()
