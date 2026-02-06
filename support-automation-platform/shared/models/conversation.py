"""
Modelos de dados para histórico de conversas.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from enum import Enum


class ConversationStatus(str, Enum):
    """Status da conversa."""
    PENDING = "pending"
    REPLIED = "replied"
    NEEDS_INFO = "needs_info"
    ESCALATED = "escalated"
    CLOSED = "closed"


class ConversationEntry(BaseModel):
    """Uma entrada no histórico de conversa."""

    id: Optional[int] = None
    thread_id: str = Field(..., description="ID da thread do Gmail")
    message_id: str = Field(..., description="ID da mensagem")
    sender: str = Field(..., description="E-mail do remetente")
    sender_name: Optional[str] = None
    subject: str
    question: str = Field(..., description="Pergunta/mensagem do cliente")
    response: Optional[str] = Field(None, description="Resposta gerada")
    response_html: Optional[str] = Field(None, description="Resposta em HTML")
    score: Optional[float] = Field(None, description="Score de confiança")
    status: ConversationStatus = ConversationStatus.PENDING
    knowledge_sources: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "thread_id": "18abc123def456",
                "message_id": "18abc123def456",
                "sender": "cliente@empresa.com",
                "sender_name": "João Silva",
                "subject": "Dúvida sobre VHF",
                "question": "Como configurar o VHF?",
                "response": "Para configurar o VHF...",
                "score": 0.87,
                "status": "replied"
            }
        }


class ConversationContext(BaseModel):
    """Contexto resumido de uma conversa para uso em prompts."""

    thread_id: str
    total_messages: int
    last_question: str
    last_response: Optional[str]
    summary: Optional[str] = Field(None, description="Resumo da conversa")
    topics: List[str] = Field(default_factory=list)


class ConversationHistory(BaseModel):
    """Histórico completo de uma thread."""

    thread_id: str
    entries: List[ConversationEntry]
    context: Optional[ConversationContext] = None
