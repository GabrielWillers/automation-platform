"""
Email Ingest Service - Ponto de entrada principal.
Monitora Gmail e inicia o pipeline de processamento.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import asyncio

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))

from shared.models.email import EmailMessage
from shared.utils.logging_config import setup_logging
from shared.utils.http_client import ServiceClient

from .config import get_settings
from .gmail_client import GmailClient

# Configuração
settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level)

# Clientes
gmail_client = GmailClient(settings)
preprocessing_client = ServiceClient(settings.preprocessing_service_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia ciclo de vida da aplicação."""
    logger.info(f"Iniciando {settings.service_name} na porta {settings.service_port}")
    yield
    logger.info(f"Encerrando {settings.service_name}")
    await preprocessing_client.close()


app = FastAPI(
    title="Email Ingest Service",
    description="Serviço de ingestão de e-mails do Gmail para processamento automatizado",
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

class FetchEmailsRequest(BaseModel):
    """Request para buscar e-mails."""
    label: Optional[str] = None
    max_results: Optional[int] = None


class FetchEmailsResponse(BaseModel):
    """Response com e-mails buscados."""
    success: bool
    count: int
    emails: List[EmailMessage]


class ProcessingResult(BaseModel):
    """Resultado do processamento de um e-mail."""
    message_id: str
    thread_id: str
    status: str
    response_sent: bool
    error: Optional[str] = None


# ========== Endpoints ==========

@app.get("/health")
async def health_check():
    """Verifica saúde do serviço."""
    return {
        "status": "healthy",
        "service": settings.service_name,
        "environment": settings.environment
    }


@app.post("/fetch", response_model=FetchEmailsResponse)
async def fetch_emails(request: FetchEmailsRequest = None):
    """
    Busca e-mails não lidos com label específico.
    Não processa, apenas retorna os e-mails encontrados.
    """
    request = request or FetchEmailsRequest()

    try:
        emails = await gmail_client.fetch_unread_emails(
            label_name=request.label,
            max_results=request.max_results
        )

        return FetchEmailsResponse(
            success=True,
            count=len(emails),
            emails=emails
        )

    except Exception as e:
        logger.error(f"Erro ao buscar e-mails: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/process")
async def process_emails(
    background_tasks: BackgroundTasks,
    request: FetchEmailsRequest = None
):
    """
    Busca e processa e-mails através do pipeline completo.
    Executa em background para não bloquear.
    """
    request = request or FetchEmailsRequest()

    try:
        emails = await gmail_client.fetch_unread_emails(
            label_name=request.label,
            max_results=request.max_results
        )

        if not emails:
            return {
                "success": True,
                "message": "Nenhum e-mail para processar",
                "count": 0
            }

        # Processa em background
        background_tasks.add_task(process_email_pipeline, emails)

        return {
            "success": True,
            "message": f"Processamento iniciado para {len(emails)} e-mails",
            "count": len(emails)
        }

    except Exception as e:
        logger.error(f"Erro ao iniciar processamento: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def process_email_pipeline(emails: List[EmailMessage]):
    """
    Pipeline de processamento de e-mails.
    Orquestra chamadas para outros serviços.
    """
    for email in emails:
        try:
            logger.info(f"Processando e-mail: {email.message_id}")

            # 1. Envia para preprocessing
            preprocessing_response = await preprocessing_client.post(
                "/preprocess",
                data={
                    "message_id": email.message_id,
                    "thread_id": email.thread_id,
                    "sender": email.sender,
                    "sender_name": email.sender_name,
                    "subject": email.subject,
                    "body": email.body,
                    "process_full_pipeline": True  # Flag para continuar pipeline
                }
            )

            logger.info(f"E-mail {email.message_id} enviado para preprocessing")

            # Se pipeline completo foi executado, marca e-mail como processado
            if preprocessing_response.get("pipeline_completed"):
                await gmail_client.mark_as_read(email.message_id)
                await gmail_client.remove_label(
                    email.message_id,
                    settings.gmail_label_to_process
                )
                logger.info(f"E-mail {email.message_id} processado com sucesso")

        except Exception as e:
            logger.error(f"Erro ao processar e-mail {email.message_id}: {e}")


@app.post("/mark-read/{message_id}")
async def mark_as_read(message_id: str):
    """Marca um e-mail específico como lido."""
    success = await gmail_client.mark_as_read(message_id)
    if not success:
        raise HTTPException(status_code=500, detail="Falha ao marcar como lido")
    return {"success": True, "message_id": message_id}


@app.post("/remove-label/{message_id}")
async def remove_label(message_id: str, label: str = None):
    """Remove label de um e-mail."""
    label = label or settings.gmail_label_to_process
    success = await gmail_client.remove_label(message_id, label)
    if not success:
        raise HTTPException(status_code=500, detail="Falha ao remover label")
    return {"success": True, "message_id": message_id, "label_removed": label}


# ========== Scheduler (opcional) ==========

async def scheduled_email_check():
    """Task agendada para verificar e-mails periodicamente."""
    while True:
        try:
            logger.info("Verificação agendada de e-mails")
            emails = await gmail_client.fetch_unread_emails()
            if emails:
                await process_email_pipeline(emails)
        except Exception as e:
            logger.error(f"Erro na verificação agendada: {e}")

        # Aguarda 60 segundos
        await asyncio.sleep(60)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.service_port,
        reload=settings.environment == "development"
    )
