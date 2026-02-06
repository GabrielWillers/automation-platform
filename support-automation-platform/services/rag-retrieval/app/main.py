"""
RAG Retrieval Service - Ponto de entrada principal.
Realiza busca vetorial usando embeddings e Pinecone.
"""

import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))

from shared.models.knowledge import KnowledgeMatch, RAGQuery, RAGResponse
from shared.utils.logging_config import setup_logging
from shared.utils.http_client import ServiceClient

from .config import get_settings
from .embedding_service import EmbeddingService
from .pinecone_client import PineconeClient

# Configuração
settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level)

# Serviços
embedding_service = EmbeddingService(
    api_key=settings.openai_api_key,
    model=settings.embedding_model
)
pinecone_client = PineconeClient(
    api_key=settings.pinecone_api_key,
    index_name=settings.pinecone_index_name,
    namespace=settings.pinecone_namespace
)
knowledge_filter_client = ServiceClient(settings.knowledge_filter_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia ciclo de vida da aplicação."""
    logger.info(f"Iniciando {settings.service_name} na porta {settings.service_port}")
    yield
    logger.info(f"Encerrando {settings.service_name}")
    await knowledge_filter_client.close()


app = FastAPI(
    title="RAG Retrieval Service",
    description="Serviço de busca vetorial com embeddings e Pinecone",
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

class QueryRequest(BaseModel):
    """Request para query com contexto de e-mail."""
    message_id: str
    thread_id: str
    sender: str
    sender_name: Optional[str] = None
    subject: str
    original_body: str
    query: str = Field(..., description="Query já preprocessada")
    language: str = "pt-br"
    top_k: int = Field(default=5, ge=1, le=20)
    namespace: Optional[str] = None
    process_full_pipeline: bool = False


class QueryResponse(BaseModel):
    """Response da query."""
    message_id: str
    thread_id: str
    query: str
    matches: List[KnowledgeMatch]
    total_matches: int
    processing_time_ms: float
    pipeline_completed: bool = False


class SimpleQueryRequest(BaseModel):
    """Request simples para query RAG."""
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    namespace: Optional[str] = None
    filter: Optional[Dict[str, Any]] = None


class UpsertRequest(BaseModel):
    """Request para inserir documentos."""
    documents: List[Dict[str, Any]] = Field(
        ...,
        description="Lista de docs com id, content e metadata"
    )
    namespace: Optional[str] = None


# ========== Endpoints ==========

@app.get("/health")
async def health_check():
    """Verifica saúde do serviço."""
    try:
        stats = await pinecone_client.describe_index()
        return {
            "status": "healthy",
            "service": settings.service_name,
            "environment": settings.environment,
            "pinecone": {
                "index": settings.pinecone_index_name,
                "vectors": stats.get("total_vector_count", 0)
            }
        }
    except Exception as e:
        logger.error(f"Health check falhou: {e}")
        return {
            "status": "degraded",
            "service": settings.service_name,
            "error": str(e)
        }


@app.post("/search", response_model=RAGResponse)
async def simple_search(request: SimpleQueryRequest):
    """
    Busca simples no RAG.
    Endpoint utilitário para testes.
    """
    start_time = time.time()

    try:
        # Gera embedding
        embedding = await embedding_service.generate_embedding(request.query)

        # Consulta Pinecone
        results = await pinecone_client.query(
            vector=embedding,
            top_k=request.top_k,
            filter=request.filter,
            namespace=request.namespace
        )

        # Converte para model
        matches = [
            KnowledgeMatch(
                doc_id=r["doc_id"],
                content=r.get("content", ""),
                score=r["score"],
                metadata=r.get("metadata", {}),
                source=r.get("source")
            )
            for r in results
        ]

        processing_time = (time.time() - start_time) * 1000

        return RAGResponse(
            query=request.query,
            matches=matches,
            total_matches=len(matches),
            processing_time_ms=processing_time
        )

    except Exception as e:
        logger.error(f"Erro na busca: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query", response_model=QueryResponse)
async def query_with_context(request: QueryRequest):
    """
    Query RAG com contexto de e-mail.
    Usado no pipeline de suporte.
    """
    start_time = time.time()

    try:
        logger.info(f"Query RAG para e-mail: {request.message_id}")

        # Gera embedding
        embedding = await embedding_service.generate_embedding(request.query)

        # Consulta Pinecone
        results = await pinecone_client.query(
            vector=embedding,
            top_k=request.top_k,
            namespace=request.namespace
        )

        # Converte para model
        matches = [
            KnowledgeMatch(
                doc_id=r["doc_id"],
                content=r.get("content", ""),
                score=r["score"],
                metadata=r.get("metadata", {}),
                source=r.get("source")
            )
            for r in results
        ]

        processing_time = (time.time() - start_time) * 1000

        response = QueryResponse(
            message_id=request.message_id,
            thread_id=request.thread_id,
            query=request.query,
            matches=matches,
            total_matches=len(matches),
            processing_time_ms=processing_time,
            pipeline_completed=False
        )

        # Continua pipeline se solicitado
        if request.process_full_pipeline:
            try:
                filter_response = await knowledge_filter_client.post(
                    "/filter",
                    data={
                        "message_id": request.message_id,
                        "thread_id": request.thread_id,
                        "sender": request.sender,
                        "sender_name": request.sender_name,
                        "subject": request.subject,
                        "original_body": request.original_body,
                        "query": request.query,
                        "language": request.language,
                        "matches": [m.model_dump() for m in matches],
                        "process_full_pipeline": True
                    }
                )
                response.pipeline_completed = filter_response.get("pipeline_completed", False)
                logger.info(f"Pipeline continuado para Knowledge Filter: {request.message_id}")
            except Exception as e:
                logger.error(f"Erro ao chamar Knowledge Filter: {e}")

        return response

    except Exception as e:
        logger.error(f"Erro na query: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/upsert")
async def upsert_documents(request: UpsertRequest):
    """
    Insere documentos na base de conhecimento.
    Gera embeddings e insere no Pinecone.
    """
    try:
        # Prepara vetores
        vectors = []
        for doc in request.documents:
            content = doc.get("content", "")
            embedding = await embedding_service.generate_embedding(content)

            vectors.append({
                "id": doc["id"],
                "values": embedding,
                "metadata": {
                    "content": content[:1000],  # Limita metadata
                    "source": doc.get("source", ""),
                    **doc.get("metadata", {})
                }
            })

        # Upsert no Pinecone
        count = await pinecone_client.upsert(vectors, namespace=request.namespace)

        return {
            "success": True,
            "documents_inserted": count,
            "namespace": request.namespace
        }

    except Exception as e:
        logger.error(f"Erro no upsert: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats")
async def get_index_stats():
    """Retorna estatísticas do índice Pinecone."""
    try:
        stats = await pinecone_client.describe_index()
        return stats
    except Exception as e:
        logger.error(f"Erro ao obter stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.service_port,
        reload=settings.environment == "development"
    )
