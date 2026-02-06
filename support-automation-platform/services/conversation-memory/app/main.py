"""
Conversation Memory Service - Ponto de entrada principal.
Gerencia histórico de conversas em PostgreSQL.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))

from shared.utils.logging_config import setup_logging
from shared.utils.http_client import ServiceClient

from .config import get_settings
from .database import Database, ConversationStatus
from .repository import ConversationRepository

# Configuração
settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level)

# Database e cliente
db = Database(
    database_url=settings.database_url,
    pool_size=settings.database_pool_size,
    max_overflow=settings.database_max_overflow
)
email_response_client = ServiceClient(settings.email_response_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia ciclo de vida da aplicação."""
    logger.info(f"Iniciando {settings.service_name} na porta {settings.service_port}")
    await db.create_tables()
    yield
    logger.info(f"Encerrando {settings.service_name}")
    await db.close()
    await email_response_client.close()


app = FastAPI(
    title="Conversation Memory Service",
    description="Serviço de memória e histórico de conversas",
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

class StoreRequest(BaseModel):
    """Request para armazenar conversa."""
    message_id: str
    thread_id: str
    sender: str
    sender_name: Optional[str] = None
    subject: str
    question: str
    response: Optional[str] = None
    response_html: Optional[str] = None
    score: Optional[float] = None
    knowledge_sources: List[str] = []
    send_email: bool = False
    process_full_pipeline: bool = False


class StoreResponse(BaseModel):
    """Response do armazenamento."""
    id: int
    message_id: str
    thread_id: str
    status: str
    pipeline_completed: bool = False


class ConversationResponse(BaseModel):
    """Response de conversa."""
    id: int
    thread_id: str
    message_id: str
    sender: str
    sender_name: Optional[str]
    subject: str
    question: str
    response: Optional[str]
    score: Optional[float]
    status: str
    created_at: str


class ContextResponse(BaseModel):
    """Response de contexto de thread."""
    thread_id: str
    total_messages: int
    last_question: Optional[str]
    last_response: Optional[str]
    summary: Optional[str]
    topics: List[str]


# ========== Dependencies ==========

async def get_repository():
    """Dependency para obter repositório."""
    session = await db.get_session()
    try:
        yield ConversationRepository(session)
    finally:
        await session.close()


# ========== Endpoints ==========

@app.get("/health")
async def health_check():
    """Verifica saúde do serviço."""
    try:
        # Testa conexão com banco
        session = await db.get_session()
        await session.close()
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"

    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "service": settings.service_name,
        "environment": settings.environment,
        "database": db_status
    }


@app.post("/store", response_model=StoreResponse)
async def store_conversation(
    request: StoreRequest,
    repo: ConversationRepository = Depends(get_repository)
):
    """
    Armazena uma conversa no banco.
    Opcionalmente continua para envio de e-mail.
    """
    try:
        logger.info(f"Armazenando conversa: {request.message_id}")

        # Determina status
        status = ConversationStatus.REPLIED if request.response else ConversationStatus.PENDING

        # Cria conversa
        conversation = await repo.create(
            thread_id=request.thread_id,
            message_id=request.message_id,
            sender=request.sender,
            sender_name=request.sender_name,
            subject=request.subject,
            question=request.question,
            response=request.response,
            response_html=request.response_html,
            score=request.score,
            knowledge_sources=request.knowledge_sources,
            status=status
        )

        response = StoreResponse(
            id=conversation.id,
            message_id=conversation.message_id,
            thread_id=conversation.thread_id,
            status=conversation.status.value,
            pipeline_completed=False
        )

        # Continua pipeline se solicitado
        if request.process_full_pipeline and request.send_email and request.response_html:
            try:
                email_response = await email_response_client.post(
                    "/send",
                    data={
                        "message_id": request.message_id,
                        "thread_id": request.thread_id,
                        "to": request.sender,
                        "subject": f"Re: {request.subject}",
                        "body_html": request.response_html,
                        "mark_original_read": True,
                        "remove_label": True
                    }
                )
                response.pipeline_completed = email_response.get("success", False)
                logger.info(f"Pipeline continuado para Email Response: {request.message_id}")
            except Exception as e:
                logger.error(f"Erro ao chamar Email Response: {e}")

        return response

    except Exception as e:
        logger.error(f"Erro ao armazenar conversa: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/conversation/{message_id}", response_model=ConversationResponse)
async def get_conversation(
    message_id: str,
    repo: ConversationRepository = Depends(get_repository)
):
    """Busca conversa por message_id."""
    conversation = await repo.get_by_message_id(message_id)

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversa não encontrada")

    return ConversationResponse(
        id=conversation.id,
        thread_id=conversation.thread_id,
        message_id=conversation.message_id,
        sender=conversation.sender,
        sender_name=conversation.sender_name,
        subject=conversation.subject,
        question=conversation.question,
        response=conversation.response,
        score=conversation.score,
        status=conversation.status.value,
        created_at=conversation.created_at.isoformat()
    )


@app.get("/thread/{thread_id}", response_model=List[ConversationResponse])
async def get_thread_history(
    thread_id: str,
    limit: int = 10,
    repo: ConversationRepository = Depends(get_repository)
):
    """Busca histórico de uma thread."""
    conversations = await repo.get_by_thread_id(thread_id, limit=limit)

    return [
        ConversationResponse(
            id=c.id,
            thread_id=c.thread_id,
            message_id=c.message_id,
            sender=c.sender,
            sender_name=c.sender_name,
            subject=c.subject,
            question=c.question,
            response=c.response,
            score=c.score,
            status=c.status.value,
            created_at=c.created_at.isoformat()
        )
        for c in conversations
    ]


@app.get("/thread/{thread_id}/context", response_model=ContextResponse)
async def get_thread_context(
    thread_id: str,
    repo: ConversationRepository = Depends(get_repository)
):
    """Retorna contexto resumido de uma thread."""
    context = await repo.get_thread_context(
        thread_id,
        max_messages=settings.max_context_messages
    )
    return ContextResponse(**context)


@app.get("/recent")
async def get_recent_conversations(
    sender: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
    repo: ConversationRepository = Depends(get_repository)
):
    """Busca conversas recentes com filtros."""
    status_enum = ConversationStatus(status) if status else None

    conversations = await repo.get_recent(
        sender=sender,
        status=status_enum,
        limit=limit
    )

    return [c.to_dict() for c in conversations]


@app.get("/stats")
async def get_stats(repo: ConversationRepository = Depends(get_repository)):
    """Retorna estatísticas do serviço."""
    return await repo.get_stats()


@app.put("/conversation/{message_id}/status")
async def update_status(
    message_id: str,
    status: str,
    repo: ConversationRepository = Depends(get_repository)
):
    """Atualiza status de uma conversa."""
    try:
        status_enum = ConversationStatus(status)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Status inválido. Valores: {[s.value for s in ConversationStatus]}"
        )

    success = await repo.update_status(message_id, status_enum)

    if not success:
        raise HTTPException(status_code=404, detail="Conversa não encontrada")

    return {"success": True, "message_id": message_id, "new_status": status}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.service_port,
        reload=settings.environment == "development"
    )
