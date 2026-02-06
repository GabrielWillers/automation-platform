"""
Configuração do Conversation Memory Service.
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configurações do serviço."""

    # Service
    service_name: str = "conversation-memory"
    service_port: int = 8006
    log_level: str = "INFO"

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/support_db"
    database_pool_size: int = 5
    database_max_overflow: int = 10

    # Context Settings
    max_context_messages: int = 5
    context_summary_length: int = 500

    # Downstream Services
    email_response_url: str = "http://email-response:8007"

    # Environment
    environment: str = "development"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def get_settings() -> Settings:
    """Retorna singleton de configurações."""
    return Settings()
