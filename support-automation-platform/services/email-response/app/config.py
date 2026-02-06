"""
Configuração do Email Response Service.
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configurações do serviço."""

    # Service
    service_name: str = "email-response"
    service_port: int = 8007
    log_level: str = "INFO"

    # Gmail OAuth2
    gmail_client_id: str
    gmail_client_secret: str
    gmail_refresh_token: str
    gmail_user_email: str

    # Gmail Settings
    gmail_label_to_remove: str = "Suporte"
    from_name: str = "Suporte Técnico"

    # Environment
    environment: str = "development"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def get_settings() -> Settings:
    """Retorna singleton de configurações."""
    return Settings()
