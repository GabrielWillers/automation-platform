"""
AI Response Service - Ponto de entrada principal.
Gera respostas usando IA baseado em conhecimento.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))

from shared.utils.logging_config import setup_logging
from shared.utils.http_client import ServiceClient

from .config import get_settings
from .response_generator import ResponseGenerator

# Configuração
settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level)

# Generator e cliente
response_generator = ResponseGenerator(
    api_key=settings.openai_api_key,
    model=settings.openai_model,
    max_tokens=settings.openai_max_tokens,
    temperature=settings.openai_temperature,
    company_name=settings.company_name,
    company_signature=settings.company_signature,
    timezone=settings.timezone
)
conversation_memory_client = ServiceClient(settings.conversation_memory_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia ciclo de vida da aplicação."""
    logger.info(f"Iniciando {settings.service_name} na porta {settings.service_port}")
    yield
    logger.info(f"Encerrando {settings.service_name}")
    await conversation_memory_client.close()


app = FastAPI(
    title="AI Response Service",
    description="Serviço de geração de respostas com IA",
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

class GenerateRequest(BaseModel):
    """Request para geração de resposta."""
    message_id: str
    thread_id: str
    sender: str
    sender_name: Optional[str] = None
    subject: str
    original_body: str
    query: str
    language: str = "pt-br"
    should_reply: bool
    knowledge: str
    confidence_level: str
    sources: List[str] = []
    best_score: float
    process_full_pipeline: bool = False


class GenerateResponse(BaseModel):
    """Response da geração."""
    message_id: str
    thread_id: str
    response_html: str
    response_text: str
    model_used: str
    tokens_used: int
    confidence_level: str
    asked_for_info: bool
    pipeline_completed: bool = False


class SimpleGenerateRequest(BaseModel):
    """Request simples para geração."""
    question: str = Field(..., min_length=1)
    knowledge: str = Field(default="")
    should_reply: bool = True
    confidence_level: str = "medium"
    sender_name: Optional[str] = None


class SimpleGenerateResponse(BaseModel):
    """Response simples."""
    response_html: str
    response_text: str
    model_used: str
    tokens_used: int
    asked_for_info: bool


# ========== Endpoints ==========

@app.get("/health")
async def health_check():
    """Verifica saúde do serviço."""
    return {
        "status": "healthy",
        "service": settings.service_name,
        "environment": settings.environment,
        "model": settings.openai_model
    }


@app.post("/generate-simple", response_model=SimpleGenerateResponse)
async def simple_generate(request: SimpleGenerateRequest):
    """
    Geração simples de resposta.
    Endpoint utilitário para testes.
    """
    try:
        result = await response_generator.generate(
            question=request.question,
            knowledge=request.knowledge,
            should_reply=request.should_reply,
            confidence_level=request.confidence_level,
            sender_name=request.sender_name
        )

        return SimpleGenerateResponse(
            response_html=result["response_html"],
            response_text=result["response_text"],
            model_used=result["model_used"],
            tokens_used=result["tokens_used"],
            asked_for_info=result["asked_for_info"]
        )

    except Exception as e:
        logger.error(f"Erro na geração: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate", response_model=GenerateResponse)
async def generate_response(request: GenerateRequest):
    """
    Gera resposta com contexto de e-mail.
    Usado no pipeline de suporte.
    """
    try:
        logger.info(f"Gerando resposta para: {request.message_id}")

        # Gera resposta
        result = await response_generator.generate(
            question=request.original_body,
            knowledge=request.knowledge,
            should_reply=request.should_reply,
            confidence_level=request.confidence_level,
            sender_name=request.sender_name
        )

        response = GenerateResponse(
            message_id=request.message_id,
            thread_id=request.thread_id,
            response_html=result["response_html"],
            response_text=result["response_text"],
            model_used=result["model_used"],
            tokens_used=result["tokens_used"],
            confidence_level=result["confidence_level"],
            asked_for_info=result["asked_for_info"],
            pipeline_completed=False
        )

        # Continua pipeline se solicitado
        if request.process_full_pipeline:
            try:
                # Salva na memória de conversas
                memory_response = await conversation_memory_client.post(
                    "/store",
                    data={
                        "message_id": request.message_id,
                        "thread_id": request.thread_id,
                        "sender": request.sender,
                        "sender_name": request.sender_name,
                        "subject": request.subject,
                        "question": request.original_body,
                        "response": result["response_text"],
                        "response_html": result["response_html"],
                        "score": request.best_score,
                        "knowledge_sources": request.sources,
                        "send_email": True,  # Flag para enviar e-mail
                        "process_full_pipeline": True
                    }
                )
                response.pipeline_completed = memory_response.get("pipeline_completed", False)
                logger.info(f"Pipeline continuado para Conversation Memory: {request.message_id}")
            except Exception as e:
                logger.error(f"Erro ao chamar Conversation Memory: {e}")

        return response

    except Exception as e:
        logger.error(f"Erro na geração: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/clarification")
async def generate_clarification(
    question: str,
    sender_name: Optional[str] = None
):
    """
    Gera resposta pedindo esclarecimentos.
    Usado quando confiança é muito baixa.
    """
    try:
        result = await response_generator.generate_clarification(
            question=question,
            sender_name=sender_name
        )

        return {
            "response_html": result["response_html"],
            "response_text": result["response_text"],
            "asked_for_info": True
        }

    except Exception as e:
        logger.error(f"Erro ao gerar clarificação: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.service_port,
        reload=settings.environment == "development"
    )
