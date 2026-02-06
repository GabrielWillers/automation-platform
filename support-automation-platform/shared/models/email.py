"""
Modelos de dados para e-mail.
Utilizados em toda a plataforma para garantir consistência.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field


class EmailMessage(BaseModel):
    """Representa um e-mail recebido do Gmail."""

    message_id: str = Field(..., description="ID único da mensagem no Gmail")
    thread_id: str = Field(..., description="ID da thread/conversa")
    sender: str = Field(..., description="E-mail do remetente")
    sender_name: Optional[str] = Field(None, description="Nome do remetente se disponível")
    subject: str = Field(..., description="Assunto do e-mail")
    body: str = Field(..., description="Corpo do e-mail em texto")
    body_html: Optional[str] = Field(None, description="Corpo em HTML se disponível")
    snippet: Optional[str] = Field(None, description="Preview curto do e-mail")
    received_at: datetime = Field(default_factory=datetime.utcnow)
    labels: List[str] = Field(default_factory=list)

    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "18abc123def456",
                "thread_id": "18abc123def456",
                "sender": "cliente@empresa.com",
                "sender_name": "João Silva",
                "subject": "Dúvida sobre VHF",
                "body": "Olá, gostaria de saber como configurar o VHF...",
                "labels": ["INBOX", "UNREAD", "Label_Suporte"]
            }
        }


class EmailResponse(BaseModel):
    """Representa uma resposta a ser enviada."""

    thread_id: str = Field(..., description="ID da thread para responder")
    to: str = Field(..., description="Destinatário")
    subject: str = Field(..., description="Assunto (geralmente Re: original)")
    body_html: str = Field(..., description="Corpo da resposta em HTML")
    in_reply_to: Optional[str] = Field(None, description="Message-ID original")

    class Config:
        json_schema_extra = {
            "example": {
                "thread_id": "18abc123def456",
                "to": "cliente@empresa.com",
                "subject": "Re: Dúvida sobre VHF",
                "body_html": "<p>Olá João!</p><p>Para configurar o VHF...</p>"
            }
        }


class ProcessedEmail(BaseModel):
    """E-mail após processamento inicial."""

    original: EmailMessage
    normalized_query: str = Field(..., description="Query normalizada para RAG")
    expanded_terms: List[str] = Field(default_factory=list, description="Termos expandidos")
    language: str = Field(default="pt-br", description="Idioma detectado")
