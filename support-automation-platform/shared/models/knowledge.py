"""
Modelos de dados para base de conhecimento e RAG.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class KnowledgeMatch(BaseModel):
    """Resultado de uma consulta ao Pinecone."""

    doc_id: str = Field(..., description="ID único do documento")
    content: str = Field(..., description="Conteúdo do documento")
    score: float = Field(..., ge=0.0, le=1.0, description="Score de similaridade")
    metadata: Dict[str, Any] = Field(default_factory=dict)
    source: Optional[str] = Field(None, description="Fonte do conhecimento")

    class Config:
        json_schema_extra = {
            "example": {
                "doc_id": "doc_vhf_001",
                "content": "Para configurar o VHF, acesse o menu...",
                "score": 0.87,
                "metadata": {"category": "radio", "product": "VHF-2000"},
                "source": "manual_vhf.pdf"
            }
        }


class RAGQuery(BaseModel):
    """Requisição para consulta RAG."""

    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    namespace: Optional[str] = Field(None, description="Namespace do Pinecone")
    filter: Optional[Dict[str, Any]] = Field(None, description="Filtros de metadata")


class RAGResponse(BaseModel):
    """Resposta da consulta RAG."""

    query: str
    matches: List[KnowledgeMatch]
    total_matches: int
    processing_time_ms: float


class FilteredKnowledge(BaseModel):
    """Conhecimento filtrado e consolidado."""

    should_reply: bool = Field(..., description="Se deve responder automaticamente")
    best_score: float = Field(..., description="Melhor score encontrado")
    consolidated_knowledge: str = Field(..., description="Conhecimento consolidado")
    sources: List[str] = Field(default_factory=list, description="Fontes utilizadas")
    confidence_level: str = Field(..., description="low, medium, high")
    reason: Optional[str] = Field(None, description="Razão se should_reply=False")

    class Config:
        json_schema_extra = {
            "example": {
                "should_reply": True,
                "best_score": 0.87,
                "consolidated_knowledge": "Para configurar o VHF...",
                "sources": ["manual_vhf.pdf"],
                "confidence_level": "high"
            }
        }
