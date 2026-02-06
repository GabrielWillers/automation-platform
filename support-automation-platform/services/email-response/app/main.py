"""
Email Response Service - Ponto de entrada principal.
Envia respostas via Gmail API.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))

from shared.utils.logging_config import setup_logging

from .config import get_settings
from .gmail_sender import GmailSender

# Configuração
settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level)

# Gmail sender
gmail_sender = GmailSender(
    client_id=settings.gmail_client_id,
    client_secret=settings.gmail_client_secret,
    refresh_token=settings.gmail_refresh_token,
    user_email=settings.gmail_user_email,
    from_name=settings.from_name
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia ciclo de vida da aplicação."""
    logger.info(f"Iniciando {settings.service_name} na porta {settings.service_port}")
    yield
    logger.info(f"Encerrando {settings.service_name}")


app = FastAPI(
    title="Email Response Service",
    description="Serviço de envio de respostas via Gmail",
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

class SendRequest(BaseModel):
    """Request para envio de e-mail."""
    message_id: str = Field(..., description="ID da mensagem original")
    thread_id: str = Field(..., description="ID da thread")
    to: str = Field(..., description="Destinatário")
    subject: str = Field(..., description="Assunto")
    body_html: str = Field(..., description="Corpo em HTML")
    mark_original_read: bool = Field(default=True)
    remove_label: bool = Field(default=True)


class SendResponse(BaseModel):
    """Response do envio."""
    success: bool
    sent_message_id: Optional[str] = None
    thread_id: Optional[str] = None
    original_marked_read: bool = False
    label_removed: bool = False
    error: Optional[str] = None


class SimpleSendRequest(BaseModel):
    """Request simples para envio."""
    to: str
    subject: str
    body_html: str
    thread_id: Optional[str] = None


# ========== Endpoints ==========

@app.get("/health")
async def health_check():
    """Verifica saúde do serviço."""
    return {
        "status": "healthy",
        "service": settings.service_name,
        "environment": settings.environment,
        "gmail_user": settings.gmail_user_email
    }


@app.post("/send", response_model=SendResponse)
async def send_email(request: SendRequest):
    """
    Envia resposta de e-mail mantendo a thread.
    Opcionalmente marca original como lido e remove label.
    """
    try:
        logger.info(f"Enviando resposta para thread: {request.thread_id}")

        # Busca info para threading
        reply_info = await gmail_sender.get_message_for_reply(request.message_id)
        in_reply_to = reply_info.get("message_id_header") if reply_info else None

        # Envia resposta
        send_result = await gmail_sender.send_reply(
            to=request.to,
            subject=request.subject,
            body_html=request.body_html,
            thread_id=request.thread_id,
            in_reply_to=in_reply_to
        )

        if not send_result.get("success"):
            return SendResponse(
                success=False,
                error=send_result.get("error", "Erro desconhecido no envio")
            )

        response = SendResponse(
            success=True,
            sent_message_id=send_result.get("message_id"),
            thread_id=send_result.get("thread_id")
        )

        # Marca como lido
        if request.mark_original_read:
            response.original_marked_read = await gmail_sender.mark_as_read(
                request.message_id
            )

        # Remove label
        if request.remove_label:
            response.label_removed = await gmail_sender.remove_label(
                request.message_id,
                settings.gmail_label_to_remove
            )

        logger.info(
            f"Resposta enviada: {response.sent_message_id}, "
            f"read={response.original_marked_read}, "
            f"label_removed={response.label_removed}"
        )

        return response

    except Exception as e:
        logger.error(f"Erro ao enviar e-mail: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/send-simple")
async def send_simple_email(request: SimpleSendRequest):
    """
    Envio simples de e-mail.
    Endpoint utilitário para testes.
    """
    try:
        result = await gmail_sender.send_reply(
            to=request.to,
            subject=request.subject,
            body_html=request.body_html,
            thread_id=request.thread_id or ""
        )

        return result

    except Exception as e:
        logger.error(f"Erro no envio simples: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/mark-read/{message_id}")
async def mark_as_read(message_id: str):
    """Marca um e-mail como lido."""
    success = await gmail_sender.mark_as_read(message_id)

    if not success:
        raise HTTPException(status_code=500, detail="Falha ao marcar como lido")

    return {"success": True, "message_id": message_id}


@app.post("/remove-label/{message_id}")
async def remove_label(message_id: str, label: Optional[str] = None):
    """Remove label de um e-mail."""
    label = label or settings.gmail_label_to_remove
    success = await gmail_sender.remove_label(message_id, label)

    if not success:
        raise HTTPException(status_code=500, detail="Falha ao remover label")

    return {"success": True, "message_id": message_id, "label_removed": label}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.service_port,
        reload=settings.environment == "development"
    )
