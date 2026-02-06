"""
Configuração do Preprocessing Service.
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configurações do serviço."""

    # Service
    service_name: str = "preprocessing"
    service_port: int = 8002
    log_level: str = "INFO"

    # Text Processing
    max_query_length: int = 2000
    min_query_length: int = 10

    # Downstream Services
    rag_service_url: str = "http://rag-retrieval:8003"

    # Environment
    environment: str = "development"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def get_settings() -> Settings:
    """Retorna singleton de configurações."""
    return Settings()
