"""
Configuração do Email Ingest Service.
Carrega variáveis de ambiente e valida configurações.
"""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Configurações do serviço."""

    # Service
    service_name: str = "email-ingest"
    service_port: int = 8001
    log_level: str = "INFO"

    # Gmail OAuth2
    gmail_client_id: str
    gmail_client_secret: str
    gmail_refresh_token: str
    gmail_user_email: str

    # Gmail Filters
    gmail_label_to_process: str = "Suporte"
    gmail_max_results: int = 10

    # Downstream Services
    preprocessing_service_url: str = "http://preprocessing:8002"
    orchestrator_mode: bool = True

    # Environment
    environment: str = "development"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def get_settings() -> Settings:
    """Retorna singleton de configurações."""
    return Settings()
