"""
Modelos Pydantic para mensagens RabbitMQ.
Define estrutura de mensagens para comunicação entre microserviços.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class QueueMessage(BaseModel):
    """
    Modelo base para todas as mensagens de fila.
    Contém campos comuns para rastreamento, deduplicação e retry.
    """
    message_id: str = Field(..., description="ID único da mensagem (para deduplicação)")
    correlation_id: str = Field(..., description="ID de correlação para rastreamento end-to-end")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Timestamp de criação")
    retry_count: int = Field(default=0, description="Número de tentativas de processamento")
    priority: int = Field(default=0, ge=0, le=2, description="Prioridade (0=normal, 1=high, 2=urgent)")
    source_service: str = Field(..., description="Serviço que originou a mensagem")
    payload: Dict[str, Any] = Field(..., description="Dados específicos da mensagem")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadados adicionais")

    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "msg_123456",
                "correlation_id": "corr_789",
                "timestamp": "2026-02-05T10:00:00Z",
                "retry_count": 0,
                "priority": 0,
                "source_service": "email-ingest",
                "payload": {},
                "metadata": {}
            }
        }


# ========== Mensagens Específicas por Serviço ==========


class EmailIngestMessage(QueueMessage):
    """
    Mensagem de email-ingest → preprocessing.
    Contém email bruto para processamento.
    """
    source_service: str = Field(default="email-ingest")

    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "msg_email_123",
                "correlation_id": "corr_pipeline_456",
                "source_service": "email-ingest",
                "payload": {
                    "thread_id": "thread_789",
                    "sender": "user@example.com",
                    "sender_name": "João Silva",
                    "subject": "Problema com VPN",
                    "body": "Não consigo conectar à VPN...",
                    "labels": ["Suporte"]
                }
            }
        }


class PreprocessingMessage(QueueMessage):
    """
    Mensagem de preprocessing → rag-retrieval.
    Contém texto normalizado e expandido para busca RAG.
    """
    source_service: str = Field(default="preprocessing")

    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "msg_prep_123",
                "correlation_id": "corr_pipeline_456",
                "source_service": "preprocessing",
                "payload": {
                    "thread_id": "thread_789",
                    "sender": "user@example.com",
                    "sender_name": "João Silva",
                    "subject": "Problema com VPN",
                    "original_body": "Não consigo conectar à VPN...",
                    "query": "problema vpn não consigo conectar",
                    "expanded_query": "problema vpn virtual private network não consigo conectar",
                    "expanded_terms": ["vpn", "virtual private network"],
                    "language": "pt-br"
                }
            }
        }


class RAGRetrievalMessage(QueueMessage):
    """
    Mensagem de rag-retrieval → knowledge-filter.
    Contém resultados da busca vetorial.
    """
    source_service: str = Field(default="rag-retrieval")

    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "msg_rag_123",
                "correlation_id": "corr_pipeline_456",
                "source_service": "rag-retrieval",
                "payload": {
                    "thread_id": "thread_789",
                    "sender": "user@example.com",
                    "query": "problema vpn virtual private network não consigo conectar",
                    "language": "pt-br",
                    "matches": [
                        {
                            "doc_id": "doc_123",
                            "content": "Para problemas de VPN, verificar...",
                            "score": 0.87,
                            "metadata": {"category": "vpn", "source": "manual"},
                            "source": "knowledge_base"
                        }
                    ],
                    "total_matches": 5,
                    "processing_time_ms": 245
                }
            }
        }


class KnowledgeFilterMessage(QueueMessage):
    """
    Mensagem de knowledge-filter → ai-response.
    Contém conhecimento filtrado e decisão de resposta.
    """
    source_service: str = Field(default="knowledge-filter")

    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "msg_filter_123",
                "correlation_id": "corr_pipeline_456",
                "source_service": "knowledge-filter",
                "payload": {
                    "thread_id": "thread_789",
                    "sender": "user@example.com",
                    "sender_name": "João Silva",
                    "query": "problema vpn virtual private network não consigo conectar",
                    "should_reply": True,
                    "best_score": 0.87,
                    "consolidated_knowledge": "Para problemas de VPN, verificar configurações...",
                    "sources": ["doc_123", "doc_456"],
                    "confidence_level": "high",
                    "reason": "Múltiplas soluções relevantes encontradas"
                }
            }
        }


class AIResponseMessage(QueueMessage):
    """
    Mensagem de ai-response → conversation-memory.
    Contém resposta gerada pela IA.
    """
    source_service: str = Field(default="ai-response")

    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "msg_ai_123",
                "correlation_id": "corr_pipeline_456",
                "source_service": "ai-response",
                "payload": {
                    "thread_id": "thread_789",
                    "sender": "user@example.com",
                    "sender_name": "João Silva",
                    "question": "Não consigo conectar à VPN",
                    "response": "Olá João! Para resolver o problema...",
                    "response_html": "<p>Olá João! Para resolver...</p>",
                    "score": 0.87,
                    "sources": ["doc_123", "doc_456"],
                    "asked_for_info": False,
                    "tokens_used": {
                        "prompt": 150,
                        "completion": 80,
                        "total": 230
                    },
                    "model": "gpt-4-turbo",
                    "send_email": True
                }
            }
        }


class ConversationMemoryMessage(QueueMessage):
    """
    Mensagem de conversation-memory → email-response.
    Contém conversação armazenada e flag para envio.
    """
    source_service: str = Field(default="conversation-memory")

    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "msg_conv_123",
                "correlation_id": "corr_pipeline_456",
                "source_service": "conversation-memory",
                "payload": {
                    "conversation_id": "conv_123",
                    "thread_id": "thread_789",
                    "to": "user@example.com",
                    "to_name": "João Silva",
                    "subject": "Re: Problema com VPN",
                    "response_html": "<p>Olá João! Para resolver...</p>",
                    "original_message_id": "msg_original_123",
                    "send_email": True,
                    "mark_original_read": True,
                    "remove_label": "Suporte",
                    "stored_at": "2026-02-05T10:05:00Z"
                }
            }
        }


# ========== Mensagens de Controle ==========


class PipelineStatusMessage(QueueMessage):
    """
    Mensagem de status do pipeline (para monitoramento).
    Pode ser publicada por qualquer serviço.
    """
    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "msg_status_123",
                "correlation_id": "corr_pipeline_456",
                "source_service": "knowledge-filter",
                "payload": {
                    "pipeline_stage": "knowledge_filter",
                    "status": "completed",
                    "duration_ms": 123,
                    "success": True,
                    "error": None,
                    "timestamp": "2026-02-05T10:03:00Z"
                }
            }
        }


class ErrorMessage(QueueMessage):
    """
    Mensagem de erro (para DLQ e monitoramento).
    Contém detalhes do erro para análise.
    """
    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "msg_error_123",
                "correlation_id": "corr_pipeline_456",
                "source_service": "rag-retrieval",
                "payload": {
                    "error_type": "OpenAIError",
                    "error_message": "Rate limit exceeded",
                    "error_traceback": "Traceback...",
                    "original_message": {},
                    "failed_at": "2026-02-05T10:02:00Z",
                    "retry_count": 3
                }
            }
        }


# ========== Helpers ==========


def create_message_from_payload(
    message_type: str,
    message_id: str,
    correlation_id: str,
    source_service: str,
    payload: Dict[str, Any],
    priority: int = 0,
    metadata: Optional[Dict[str, Any]] = None
) -> QueueMessage:
    """
    Factory para criar mensagens baseado no tipo.

    Args:
        message_type: Tipo da mensagem (email_ingest, preprocessing, etc)
        message_id: ID único da mensagem
        correlation_id: ID de correlação
        source_service: Serviço de origem
        payload: Dados da mensagem
        priority: Prioridade (0-2)
        metadata: Metadados adicionais

    Returns:
        Instância do modelo correto

    Raises:
        ValueError: Se message_type não for reconhecido
    """
    message_classes = {
        "email_ingest": EmailIngestMessage,
        "preprocessing": PreprocessingMessage,
        "rag_retrieval": RAGRetrievalMessage,
        "knowledge_filter": KnowledgeFilterMessage,
        "ai_response": AIResponseMessage,
        "conversation_memory": ConversationMemoryMessage,
        "pipeline_status": PipelineStatusMessage,
        "error": ErrorMessage
    }

    message_class = message_classes.get(message_type)
    if not message_class:
        raise ValueError(
            f"Tipo de mensagem inválido: {message_type}. "
            f"Tipos válidos: {list(message_classes.keys())}"
        )

    return message_class(
        message_id=message_id,
        correlation_id=correlation_id,
        source_service=source_service,
        payload=payload,
        priority=priority,
        metadata=metadata or {}
    )
