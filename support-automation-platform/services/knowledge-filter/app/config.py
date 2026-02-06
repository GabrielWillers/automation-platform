"""
Configuração do Knowledge Filter Service.
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configurações do serviço."""

    # Service
    service_name: str = "knowledge-filter"
    service_port: int = 8004
    log_level: str = "INFO"

    # Filter Settings
    min_score_threshold: float = 0.50
    high_confidence_threshold: float = 0.75
    max_knowledge_length: int = 3000
    max_sources: int = 3

    # Downstream Services
    ai_response_url: str = "http://ai-response:8005"

    # Environment
    environment: str = "development"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def get_settings() -> Settings:
    """Retorna singleton de configurações."""
    return Settings()
