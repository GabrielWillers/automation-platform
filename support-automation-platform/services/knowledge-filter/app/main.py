"""
Knowledge Filter Service - Ponto de entrada principal.
Filtra e consolida conhecimento para geração de resposta.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))

from shared.models.knowledge import KnowledgeMatch, FilteredKnowledge
from shared.utils.logging_config import setup_logging
from shared.utils.http_client import ServiceClient

from .config import get_settings
from .filter_engine import KnowledgeFilterEngine

# Configuração
settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level)

# Engine e cliente
filter_engine = KnowledgeFilterEngine(
    min_score=settings.min_score_threshold,
    high_confidence=settings.high_confidence_threshold,
    max_length=settings.max_knowledge_length,
    max_sources=settings.max_sources
)
ai_response_client = ServiceClient(settings.ai_response_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia ciclo de vida da aplicação."""
    logger.info(f"Iniciando {settings.service_name} na porta {settings.service_port}")
    yield
    logger.info(f"Encerrando {settings.service_name}")
    await ai_response_client.close()


app = FastAPI(
    title="Knowledge Filter Service",
    description="Serviço de filtro e consolidação de conhecimento RAG",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ========== Models ==========

class FilterRequest(BaseModel):
    """Request para filtro com contexto de e-mail."""
    message_id: str
    thread_id: str
    sender: str
    sender_name: Optional[str] = None
    subject: str
    original_body: str
    query: str
    language: str = "pt-br"
    matches: List[Dict[str, Any]] = Field(..., description="Matches do RAG")
    process_full_pipeline: bool = False


class FilterResponse(BaseModel):
    """Response do filtro."""
    message_id: str
    thread_id: str
    should_reply: bool
    best_score: float
    consolidated_knowledge: str
    sources: List[str]
    confidence_level: str
    reason: Optional[str]
    filtered_count: int
    original_count: int
    pipeline_completed: bool = False


class SimpleFilterRequest(BaseModel):
    """Request simples para filtro."""
    matches: List[Dict[str, Any]]


# ========== Endpoints ==========

@app.get("/health")
async def health_check():
    """Verifica saúde do serviço."""
    return {
        "status": "healthy",
        "service": settings.service_name,
        "environment": settings.environment,
        "config": {
            "min_score": settings.min_score_threshold,
            "high_confidence": settings.high_confidence_threshold
        }
    }


@app.post("/filter-simple", response_model=FilteredKnowledge)
async def simple_filter(request: SimpleFilterRequest):
    """
    Filtro simples sem contexto de e-mail.
    Endpoint utilitário para testes.
    """
    try:
        result = filter_engine.process(request.matches)

        return FilteredKnowledge(
            should_reply=result["should_reply"],
            best_score=result["best_score"],
            consolidated_knowledge=result["consolidated_knowledge"],
            sources=result["sources"],
            confidence_level=result["confidence_level"],
            reason=result.get("reason")
        )

    except Exception as e:
        logger.error(f"Erro no filtro: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/filter", response_model=FilterResponse)
async def filter_knowledge(request: FilterRequest):
    """
    Filtra conhecimento com contexto de e-mail.
    Usado no pipeline de suporte.
    """
    try:
        logger.info(f"Filtrando conhecimento para: {request.message_id}")

        # Processa filtro
        result = filter_engine.process(request.matches)

        response = FilterResponse(
            message_id=request.message_id,
            thread_id=request.thread_id,
            should_reply=result["should_reply"],
            best_score=result["best_score"],
            consolidated_knowledge=result["consolidated_knowledge"],
            sources=result["sources"],
            confidence_level=result["confidence_level"],
            reason=result.get("reason"),
            filtered_count=result["filtered_count"],
            original_count=result["original_count"],
            pipeline_completed=False
        )

        # Continua pipeline se solicitado
        if request.process_full_pipeline:
            try:
                ai_response = await ai_response_client.post(
                    "/generate",
                    data={
                        "message_id": request.message_id,
                        "thread_id": request.thread_id,
                        "sender": request.sender,
                        "sender_name": request.sender_name,
                        "subject": request.subject,
                        "original_body": request.original_body,
                        "query": request.query,
                        "language": request.language,
                        "should_reply": result["should_reply"],
                        "knowledge": result["consolidated_knowledge"],
                        "confidence_level": result["confidence_level"],
                        "sources": result["sources"],
                        "best_score": result["best_score"],
                        "process_full_pipeline": True
                    }
                )
                response.pipeline_completed = ai_response.get("pipeline_completed", False)
                logger.info(f"Pipeline continuado para AI Response: {request.message_id}")
            except Exception as e:
                logger.error(f"Erro ao chamar AI Response: {e}")

        return response

    except Exception as e:
        logger.error(f"Erro no filtro: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/evaluate-score")
async def evaluate_score(score: float):
    """
    Avalia um score e retorna o nível de confiança.
    Endpoint utilitário.
    """
    confidence = filter_engine.determine_confidence_level(score)
    should_reply, reason = filter_engine.should_auto_reply(
        [{"score": score, "content": "test"}],
        score
    )

    return {
        "score": score,
        "confidence_level": confidence,
        "should_reply": should_reply,
        "reason": reason,
        "thresholds": {
            "min_score": settings.min_score_threshold,
            "high_confidence": settings.high_confidence_threshold
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.service_port,
        reload=settings.environment == "development"
    )
