"""
Configuração do RAG Retrieval Service.
"""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Configurações do serviço."""

    # Service
    service_name: str = "rag-retrieval"
    service_port: int = 8003
    log_level: str = "INFO"

    # OpenAI
    openai_api_key: str
    embedding_model: str = "text-embedding-ada-002"
    embedding_dimension: int = 1536

    # Pinecone
    pinecone_api_key: str
    pinecone_environment: str = "us-east-1"
    pinecone_index_name: str = "support-knowledge"
    pinecone_namespace: Optional[str] = None

    # RAG Settings
    rag_top_k: int = 5
    rag_min_score: float = 0.3

    # Downstream Services
    knowledge_filter_url: str = "http://knowledge-filter:8004"

    # Environment
    environment: str = "development"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def get_settings() -> Settings:
    """Retorna singleton de configurações."""
    return Settings()
