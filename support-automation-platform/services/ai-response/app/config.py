"""
Configuração do AI Response Service.
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configurações do serviço."""

    # Service
    service_name: str = "ai-response"
    service_port: int = 8005
    log_level: str = "INFO"

    # OpenAI
    openai_api_key: str
    openai_model: str = "gpt-4-turbo-preview"
    openai_max_tokens: int = 500
    openai_temperature: float = 0.7

    # Response Settings
    company_name: str = "Suporte Técnico"
    company_signature: str = "Equipe de Suporte"
    timezone: str = "America/Sao_Paulo"

    # Downstream Services
    conversation_memory_url: str = "http://conversation-memory:8006"

    # Environment
    environment: str = "development"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def get_settings() -> Settings:
    """Retorna singleton de configurações."""
    return Settings()
