"""
Preprocessing Service - Ponto de entrada principal.
Normaliza e prepara texto para busca RAG.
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
from .text_processor import TextProcessor

# Configuração
settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level)

# Processador e cliente
text_processor = TextProcessor(
    max_length=settings.max_query_length,
    min_length=settings.min_query_length
)
rag_client = ServiceClient(settings.rag_service_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia ciclo de vida da aplicação."""
    logger.info(f"Iniciando {settings.service_name} na porta {settings.service_port}")
    yield
    logger.info(f"Encerrando {settings.service_name}")
    await rag_client.close()


app = FastAPI(
    title="Preprocessing Service",
    description="Serviço de normalização e preparação de texto para RAG",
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

class PreprocessRequest(BaseModel):
    """Request para preprocessamento."""
    message_id: str = Field(..., description="ID da mensagem")
    thread_id: str = Field(..., description="ID da thread")
    sender: str = Field(..., description="E-mail do remetente")
    sender_name: Optional[str] = Field(None, description="Nome do remetente")
    subject: str = Field(..., description="Assunto do e-mail")
    body: str = Field(..., description="Corpo do e-mail")
    process_full_pipeline: bool = Field(default=False, description="Se deve continuar pipeline")


class PreprocessResponse(BaseModel):
    """Response do preprocessamento."""
    message_id: str
    thread_id: str
    sender: str
    sender_name: Optional[str]
    subject: str
    original_body: str
    normalized_query: str
    expanded_query: str
    expanded_terms: List[str]
    language: str
    is_valid: bool
    validation_error: Optional[str]
    pipeline_completed: bool = False


class NormalizeRequest(BaseModel):
    """Request simples para normalização."""
    text: str = Field(..., min_length=1)


class NormalizeResponse(BaseModel):
    """Response da normalização."""
    normalized_query: str
    expanded_query: str
    expanded_terms: List[str]
    language: str
    original_length: int
    processed_length: int
    is_valid: bool


# ========== Endpoints ==========

@app.get("/health")
async def health_check():
    """Verifica saúde do serviço."""
    return {
        "status": "healthy",
        "service": settings.service_name,
        "environment": settings.environment
    }


@app.post("/normalize", response_model=NormalizeResponse)
async def normalize_text(request: NormalizeRequest):
    """
    Normaliza texto simples.
    Endpoint utilitário para testes.
    """
    try:
        result = text_processor.process(request.text)
        return NormalizeResponse(**result)
    except Exception as e:
        logger.error(f"Erro na normalização: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/preprocess", response_model=PreprocessResponse)
async def preprocess_email(request: PreprocessRequest):
    """
    Preprocessa e-mail para pipeline de suporte.
    Opcionalmente continua para o RAG Service.
    """
    try:
        logger.info(f"Preprocessando e-mail: {request.message_id}")

        # Combina subject + body para melhor contexto
        full_text = f"{request.subject}\n\n{request.body}"

        # Processa texto
        result = text_processor.process(full_text)

        response = PreprocessResponse(
            message_id=request.message_id,
            thread_id=request.thread_id,
            sender=request.sender,
            sender_name=request.sender_name,
            subject=request.subject,
            original_body=request.body,
            normalized_query=result["normalized_query"],
            expanded_query=result["expanded_query"],
            expanded_terms=result["expanded_terms"],
            language=result["language"],
            is_valid=result["is_valid"],
            validation_error=result.get("validation_error"),
            pipeline_completed=False
        )

        # Se deve continuar pipeline e é válido
        if request.process_full_pipeline and result["is_valid"]:
            try:
                rag_response = await rag_client.post(
                    "/query",
                    data={
                        "message_id": request.message_id,
                        "thread_id": request.thread_id,
                        "sender": request.sender,
                        "sender_name": request.sender_name,
                        "subject": request.subject,
                        "original_body": request.body,
                        "query": result["expanded_query"],
                        "language": result["language"],
                        "process_full_pipeline": True
                    }
                )
                response.pipeline_completed = rag_response.get("pipeline_completed", False)
                logger.info(f"Pipeline continuado para RAG: {request.message_id}")
            except Exception as e:
                logger.error(f"Erro ao chamar RAG service: {e}")
                # Não falha, apenas marca como não completado

        return response

    except Exception as e:
        logger.error(f"Erro no preprocessamento: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/expand-terms")
async def expand_terms(text: str):
    """
    Expande termos técnicos em um texto.
    Endpoint utilitário.
    """
    expanded, terms = text_processor.expand_terms(text.lower())
    return {
        "original": text,
        "expanded": expanded,
        "terms_found": terms
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.service_port,
        reload=settings.environment == "development"
    )
