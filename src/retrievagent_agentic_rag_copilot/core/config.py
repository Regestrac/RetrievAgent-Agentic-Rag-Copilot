from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_name: str = "RetrievAgent - Agentic RAG Copilot"
    app_env: str = "development"
    llm_provider: str = "openrouter"
    openrouter_api_key: str = ""
    openrouter_model: str = "meta/muse-ember-1.1:free"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    embedding_provider: str = "openrouter"
    embedding_size: str = "small"
    openrouter_embedding_model: str = "nvidia/nemotron-3.5-embed-1b:free"
    openrouter_embedding_model_large: str = "nvidia/nemotron-3.5-embed-8b:free"
    openai_api_key: str = ""
    tavily_api_key: str = ""
    pinecone_api_key: str = ""
    pinecone_index_name: str = "fde-it-support-rag"
    pinecone_namespace: str = "company-it-kb"
    embedding_model: str = "text-embedding-3-small"
    openai_model: str = "gpt-4o-mini"
    top_k: int = 4
    max_retries: int = 2
    admin_api_key: str = "change-me"
    audit_db_path: str = str(BASE_DIR / "data" / "audit.db")
    upload_dir: str = str(BASE_DIR / "uploads")
    sample_kb_dir: str = str(BASE_DIR / "data" / "sample_kb")

    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), extra="ignore")

@lru_cache
def get_settings() -> Settings:
    return Settings()