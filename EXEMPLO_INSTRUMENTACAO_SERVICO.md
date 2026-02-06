# 🔧 Exemplo Prático: Instrumentando um Serviço

Guia passo a passo mostrando como instrumentar o serviço **preprocessing** com RabbitMQ e Prometheus.

Este exemplo serve como template para instrumentar os outros 6 serviços.

---

## 📋 Índice

1. [Visão Geral](#visão-geral)
2. [Arquivos a Modificar](#arquivos-a-modificar)
3. [Passo 1: Atualizar Config](#passo-1-atualizar-config)
4. [Passo 2: Atualizar Main](#passo-2-atualizar-main)
5. [Passo 3: Atualizar Requirements](#passo-3-atualizar-requirements)
6. [Passo 4: Testar](#passo-4-testar)
7. [Aplicar aos Outros Serviços](#aplicar-aos-outros-serviços)

---

## 🎯 Visão Geral

### Serviço: Preprocessing

**Função**: Normaliza e expande texto de emails para busca RAG

**Posição no Pipeline**:
```
Email Ingest → [PREPROCESSING] → RAG Retrieval
```

**Filas**:
- **Consome**: `preprocessing.email_received` (de email-ingest)
- **Publica**: `rag-retrieval.text_processed` (para rag-retrieval)

**Métricas a Implementar**:
- HTTP requests (endpoint `/preprocess`)
- Queue messages (consumed/published)
- Processing duration
- Text validation errors

---

## 📁 Arquivos a Modificar

```
services/preprocessing/
├── app/
│   ├── config.py       ← Adicionar vars RabbitMQ/metrics
│   └── main.py         ← Adicionar broker/metrics + consumer
└── requirements.txt    ← Adicionar dependências
```

---

## Passo 1: Atualizar Config

### Arquivo: `services/preprocessing/app/config.py`

**Antes:**
```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    service_name: str = "preprocessing"
    service_port: int = 8002
    log_level: str = "INFO"

    max_query_length: int = 2000
    min_query_length: int = 10

    rag_service_url: str = "http://rag-retrieval:8003"
    environment: str = "development"

    class Config:
        env_file = ".env"

def get_settings():
    return Settings()
```

**Depois:**
```python
from pydantic_settings import BaseSettings
from typing import Literal

class Settings(BaseSettings):
    # Serviço
    service_name: str = "preprocessing"
    service_port: int = 8002
    log_level: str = "INFO"
    environment: str = "development"

    # Processamento
    max_query_length: int = 2000
    min_query_length: int = 10

    # HTTP Services
    rag_service_url: str = "http://rag-retrieval:8003"

    # ============================================
    # RabbitMQ Configuration
    # ============================================
    rabbitmq_url: str = "amqp://support:support_queue_2026@rabbitmq:5672/%2Fsupport"
    rabbitmq_exchange: str = "support.events"
    rabbitmq_dlq_exchange: str = "support.dlq"
    rabbitmq_retry_exchange: str = "support.retry"
    queue_mode: Literal["http", "queue", "dual"] = "dual"
    rabbitmq_prefetch_count: int = 1

    # ============================================
    # Monitoring Configuration
    # ============================================
    enable_metrics: bool = True
    metrics_port: int = 9000

    class Config:
        env_file = ".env"

def get_settings():
    return Settings()
```

**O que mudou:**
- ✅ Adicionadas variáveis `rabbitmq_*`
- ✅ Adicionado `queue_mode` com type hint `Literal`
- ✅ Adicionadas variáveis `enable_metrics` e `metrics_port`

---

## Passo 2: Atualizar Main

### Arquivo: `services/preprocessing/app/main.py`

#### 2.1: Adicionar Imports

**No início do arquivo, após os imports existentes:**

```python
# Imports existentes
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List
import sys
import os

# ... adicionar path manipulation existente ...

from shared.utils.logging_config import setup_logging
from shared.utils.http_client import ServiceClient

from .config import get_settings
from .text_processor import TextProcessor

# ============================================
# NOVOS IMPORTS
# ============================================
from prometheus_client import make_asgi_app
import asyncio
import time
from datetime import datetime

from shared.utils.message_broker import MessageBrokerClient
from shared.utils.prometheus_metrics import ServiceMetrics
from shared.models.messages import (
    EmailIngestMessage,
    PreprocessingMessage,
    create_message_from_payload
)
```

#### 2.2: Inicializar Broker e Metrics

**Após a linha que inicializa `rag_client`:**

```python
# Código existente
settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level)

text_processor = TextProcessor(
    max_length=settings.max_query_length,
    min_length=settings.min_query_length
)
rag_client = ServiceClient(settings.rag_service_url)

# ============================================
# NOVO: Inicializar Metrics e Broker
# ============================================
metrics = None
if settings.enable_metrics:
    metrics = ServiceMetrics(
        service_name=settings.service_name,
        environment=settings.environment
    )
    logger.info("Métricas Prometheus habilitadas")

broker = None
if settings.queue_mode in ['queue', 'dual']:
    broker = MessageBrokerClient(
        amqp_url=settings.rabbitmq_url,
        exchange_name=settings.rabbitmq_exchange,
        logger=logger
    )
    logger.info(f"Message broker inicializado (mode: {settings.queue_mode})")
```

#### 2.3: Atualizar Lifespan

**Substituir a função `lifespan` existente:**

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia ciclo de vida da aplicação."""
    logger.info(f"Iniciando {settings.service_name} na porta {settings.service_port}")

    # ============================================
    # NOVO: Conectar ao RabbitMQ
    # ============================================
    if broker:
        await broker.connect()

        # Declarar filas que este serviço usa
        await broker.declare_queue(
            queue_name="preprocessing.email_received",
            durable=True,
            dlq=True
        )
        await broker.declare_queue(
            queue_name="rag-retrieval.text_processed",
            durable=True,
            dlq=True
        )

        logger.info("Filas RabbitMQ declaradas")

        # Iniciar consumidor em background
        if settings.queue_mode in ['queue', 'dual']:
            asyncio.create_task(start_queue_consumer())
            logger.info("Consumidor de fila iniciado")

    yield

    logger.info(f"Encerrando {settings.service_name}")
    await rag_client.close()

    # ============================================
    # NOVO: Desconectar do RabbitMQ
    # ============================================
    if broker:
        await broker.disconnect()
        logger.info("Desconectado do RabbitMQ")
```

#### 2.4: Montar Endpoint de Métricas

**Após a criação do app FastAPI:**

```python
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

# ============================================
# NOVO: Montar endpoint de métricas
# ============================================
if metrics:
    metrics_app = make_asgi_app(registry=metrics.registry)
    app.mount("/metrics", metrics_app)
    logger.info("Endpoint /metrics montado")
```

#### 2.5: Adicionar Queue Consumer

**Adicionar ANTES dos endpoints HTTP:**

```python
# ============================================
# Queue Consumer
# ============================================

async def start_queue_consumer():
    """Inicia consumidor de mensagens da fila."""
    try:
        logger.info("Iniciando consumidor para fila: preprocessing.email_received")

        await broker.consume(
            queue_name="preprocessing.email_received",
            callback=process_queue_message,
            prefetch_count=settings.rabbitmq_prefetch_count
        )
    except Exception as e:
        logger.error(f"Erro no consumidor de fila: {e}")
        # Implementar reconnection logic se necessário


async def process_queue_message(message_dict: dict):
    """
    Processa mensagem da fila.
    Recebe EmailIngestMessage, processa, publica PreprocessingMessage.
    """
    start_time = time.time()
    message_id = message_dict.get('message_id', 'unknown')

    try:
        # Parse para modelo Pydantic
        message = EmailIngestMessage(**message_dict)

        logger.info(f"Processando mensagem da fila: {message.message_id}")

        # Extrair dados
        payload = message.payload
        subject = payload.get('subject', '')
        body = payload.get('body', '')

        # Processar (mesma lógica do endpoint HTTP)
        full_text = f"{subject}\n\n{body}"
        result = text_processor.process(full_text)

        # Métrica: mensagem consumida
        if metrics:
            metrics.queue_messages_consumed_total.labels(
                service=settings.service_name,
                queue="preprocessing.email_received"
            ).inc()

        # Se válido, publicar na próxima fila
        if result["is_valid"]:
            next_message = PreprocessingMessage(
                message_id=message.message_id,
                correlation_id=message.correlation_id,
                timestamp=datetime.utcnow(),
                source_service=settings.service_name,
                retry_count=message.retry_count,
                priority=message.priority,
                payload={
                    "thread_id": payload.get("thread_id"),
                    "sender": payload.get("sender"),
                    "sender_name": payload.get("sender_name"),
                    "subject": subject,
                    "original_body": body,
                    "query": result["normalized_query"],
                    "expanded_query": result["expanded_query"],
                    "expanded_terms": result["expanded_terms"],
                    "language": result["language"]
                }
            )

            await broker.publish(
                queue_name="rag-retrieval.text_processed",
                message=next_message,
                priority=message.priority
            )

            # Métrica: mensagem publicada
            if metrics:
                metrics.queue_messages_published_total.labels(
                    service=settings.service_name,
                    queue="rag-retrieval.text_processed",
                    routing_key="rag-retrieval.text_processed.normal"
                ).inc()

            logger.info(f"Mensagem publicada para RAG Retrieval: {message.message_id}")
        else:
            logger.warning(f"Mensagem inválida, não publicada: {message.message_id}")

        # Métrica: duração de processamento
        duration = time.time() - start_time
        if metrics:
            metrics.queue_processing_duration_seconds.labels(
                service=settings.service_name,
                queue="preprocessing.email_received"
            ).observe(duration)

        logger.info(f"Mensagem processada em {duration:.2f}s: {message.message_id}")

    except Exception as e:
        logger.error(f"Erro ao processar mensagem {message_id}: {e}")

        # Métrica: falha
        if metrics:
            metrics.queue_messages_failed_total.labels(
                service=settings.service_name,
                queue="preprocessing.email_received",
                error_type=type(e).__name__
            ).inc()

        # Re-raise para trigger nack → DLQ
        raise
```

#### 2.6: Instrumentar Endpoint HTTP

**Substituir o endpoint `/preprocess` existente:**

```python
@app.post("/preprocess", response_model=PreprocessResponse)
async def preprocess_email(request: PreprocessRequest):
    """
    Preprocessa e-mail para pipeline de suporte.
    Opcionalmente continua para o RAG Service (HTTP ou Queue).
    """
    start_time = time.time()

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
            validation_error=result.get("error"),
            pipeline_completed=False
        )

        # ============================================
        # NOVO: Métricas HTTP
        # ============================================
        if metrics:
            metrics.http_requests_total.labels(
                service=settings.service_name,
                endpoint="/preprocess",
                method="POST",
                status="200"
            ).inc()

            metrics.emails_processed_total.labels(
                service=settings.service_name,
                status="success" if result["is_valid"] else "invalid"
            ).inc()

        # Continuar pipeline se solicitado e válido
        if request.process_full_pipeline and result["is_valid"]:

            # ============================================
            # NOVO: Escolher HTTP ou Queue baseado em QUEUE_MODE
            # ============================================
            if settings.queue_mode == 'queue':
                # Modo Queue: publicar na fila
                logger.info("Modo QUEUE: publicando mensagem na fila")

                queue_message = PreprocessingMessage(
                    message_id=request.message_id,
                    correlation_id=request.message_id,  # ou gerar novo UUID
                    timestamp=datetime.utcnow(),
                    source_service=settings.service_name,
                    payload={
                        "thread_id": request.thread_id,
                        "sender": request.sender,
                        "sender_name": request.sender_name,
                        "subject": request.subject,
                        "original_body": request.body,
                        "query": result["normalized_query"],
                        "expanded_query": result["expanded_query"],
                        "expanded_terms": result["expanded_terms"],
                        "language": result["language"]
                    }
                )

                await broker.publish(
                    queue_name="rag-retrieval.text_processed",
                    message=queue_message
                )

                response.pipeline_completed = True

            else:
                # Modo HTTP (default ou dual)
                logger.info("Modo HTTP: chamando RAG service via HTTP")

                rag_response = await rag_client.post(
                    "/query",
                    data={
                        "message_id": request.message_id,
                        "thread_id": request.thread_id,
                        "sender": request.sender,
                        "query": result["expanded_query"],
                        "language": result["language"],
                        "top_k": 5,
                        "process_full_pipeline": True
                    }
                )

                response.pipeline_completed = rag_response.get("pipeline_completed", False)

        return response

    except HTTPException:
        # Re-raise HTTP exceptions
        raise

    except Exception as e:
        logger.error(f"Erro no preprocessamento: {e}")

        # ============================================
        # NOVO: Métrica de erro HTTP
        # ============================================
        if metrics:
            metrics.http_requests_total.labels(
                service=settings.service_name,
                endpoint="/preprocess",
                method="POST",
                status="500"
            ).inc()

        raise HTTPException(status_code=500, detail=str(e))

    finally:
        # ============================================
        # NOVO: Métrica de duração HTTP
        # ============================================
        duration = time.time() - start_time
        if metrics:
            metrics.http_request_duration_seconds.labels(
                service=settings.service_name,
                endpoint="/preprocess",
                method="POST"
            ).observe(duration)
```

---

## Passo 3: Atualizar Requirements

### Arquivo: `services/preprocessing/requirements.txt`

**Adicionar ao final:**

```txt
# Message Queue
aio-pika==9.4.0
aiormq==6.8.0

# Prometheus Metrics
prometheus-client==0.20.0
prometheus-fastapi-instrumentator==7.0.0
```

---

## Passo 4: Testar

### 4.1: Build e Start

```bash
cd support-automation-platform

# Build apenas preprocessing
docker-compose build preprocessing

# Start preprocessing (e dependências)
docker-compose up -d rabbitmq postgres rag-retrieval
docker-compose up -d preprocessing

# Ver logs
docker-compose logs -f preprocessing
```

**Logs esperados:**
```
preprocessing  | {"timestamp": "2026-02-05T...", "level": "INFO", "service": "preprocessing", "message": "Iniciando preprocessing na porta 8002"}
preprocessing  | {"level": "INFO", "message": "Métricas Prometheus habilitadas"}
preprocessing  | {"level": "INFO", "message": "Message broker inicializado (mode: dual)"}
preprocessing  | {"level": "INFO", "message": "Filas RabbitMQ declaradas"}
preprocessing  | {"level": "INFO", "message": "Consumidor de fila iniciado"}
preprocessing  | {"level": "INFO", "message": "Endpoint /metrics montado"}
```

### 4.2: Verificar Health

```bash
curl http://localhost:8002/health
```

**Resposta esperada:**
```json
{
  "status": "healthy",
  "service": "preprocessing",
  "environment": "development"
}
```

### 4.3: Verificar Métricas

```bash
curl http://localhost:9002/metrics
```

**Resposta esperada (exemplos):**
```
# HELP http_requests_total Total de requisições HTTP recebidas
# TYPE http_requests_total counter
http_requests_total{endpoint="/health",method="GET",service="preprocessing",status="200"} 1.0

# HELP service_info Informações do serviço
# TYPE service_info gauge
service_info{environment="development",service="preprocessing",version="1.0.0"} 1.0
```

### 4.4: Verificar RabbitMQ

**Via Management UI:**
1. Abrir: http://localhost:15672
2. Login: `support` / `support_queue_2026`
3. Aba "Queues"
4. Verificar:
   - `preprocessing.email_received` existe
   - `rag-retrieval.text_processed` existe
   - Ambas têm 1 consumidor (se dual/queue mode)

**Via CLI:**
```bash
docker exec support-rabbitmq rabbitmqctl list_queues name consumers
```

### 4.5: Testar Endpoint HTTP

```bash
curl -X POST http://localhost:8002/preprocess \
  -H "Content-Type: application/json" \
  -d '{
    "message_id": "test123",
    "thread_id": "thread456",
    "sender": "test@example.com",
    "subject": "Problema VPN",
    "body": "Não consigo conectar à VPN",
    "process_full_pipeline": false
  }'
```

**Verificar:**
- Resposta JSON com texto normalizado
- Logs mostram processamento
- Métricas incrementadas: `curl http://localhost:9002/metrics | grep http_requests_total`

### 4.6: Testar Queue (via RabbitMQ UI)

1. Abrir: http://localhost:15672
2. Aba "Queues" → `preprocessing.email_received`
3. Seção "Publish message"
4. Payload:
```json
{
  "message_id": "queue_test_001",
  "correlation_id": "corr_test_001",
  "timestamp": "2026-02-05T10:00:00Z",
  "source_service": "email-ingest",
  "retry_count": 0,
  "priority": 0,
  "payload": {
    "thread_id": "thread_test",
    "sender": "queue@test.com",
    "subject": "Queue Test",
    "body": "Testing queue processing"
  }
}
```
5. Clique em "Publish message"

**Verificar:**
- Logs do preprocessing mostram: `"Processando mensagem da fila: queue_test_001"`
- Mensagem aparece em `rag-retrieval.text_processed`
- Métricas: `curl http://localhost:9002/metrics | grep queue_messages`

### 4.7: Verificar Prometheus

1. Abrir: http://localhost:9090
2. Menu "Status" → "Targets"
3. Verificar: `preprocessing` target está UP
4. Query de teste:
```promql
up{job="preprocessing"}
```
Deve retornar: `1`

---

## Aplicar aos Outros Serviços

Use este exemplo como template para instrumentar os outros 6 serviços.

### Mapeamento de Filas

| Serviço | Consome | Publica | Modelo In | Modelo Out |
|---------|---------|---------|-----------|------------|
| email-ingest | - | preprocessing.email_received | - | EmailIngestMessage |
| **preprocessing** | **preprocessing.email_received** | **rag-retrieval.text_processed** | **EmailIngestMessage** | **PreprocessingMessage** |
| rag-retrieval | rag-retrieval.text_processed | knowledge-filter.knowledge_retrieved | PreprocessingMessage | RAGRetrievalMessage |
| knowledge-filter | knowledge-filter.knowledge_retrieved | ai-response.knowledge_filtered | RAGRetrievalMessage | KnowledgeFilterMessage |
| ai-response | ai-response.knowledge_filtered | conversation-memory.response_generated | KnowledgeFilterMessage | AIResponseMessage |
| conversation-memory | conversation-memory.response_generated | email-response.conversation_stored | AIResponseMessage | ConversationMemoryMessage |
| email-response | email-response.conversation_stored | - | ConversationMemoryMessage | - |

### Diferenças por Serviço

**email-ingest** (entry point):
- Não consome fila (inicia o pipeline)
- Publica para `preprocessing.email_received`
- Métricas adicionais: `gmail_api_calls_total`

**rag-retrieval**:
- Métricas adicionais:
  - `openai_api_calls_total` (embeddings)
  - `pinecone_query_duration_seconds`
  - `rag_query_scores` (histogram)

**ai-response**:
- Métricas adicionais:
  - `openai_api_calls_total` (chat)
  - `ai_tokens_used_total`

**conversation-memory**:
- Métricas adicionais:
  - `database_queries_total`
  - `database_queries_duration_seconds`
  - `database_connections_active` (gauge)

**email-response** (terminal):
- Não publica para outra fila (fim do pipeline)
- Métricas adicionais: `gmail_api_calls_total` (send)

### Ordem de Implementação Recomendada

1. ✅ **preprocessing** (exemplo acima)
2. **email-response** (terminal, sem publisher)
3. **rag-retrieval** (tem métricas OpenAI/Pinecone)
4. **knowledge-filter** (lógica de decisão)
5. **ai-response** (tem métricas OpenAI)
6. **conversation-memory** (tem métricas DB)
7. **email-ingest** (entry point, por último)

---

## 📊 Verificação Final

Após instrumentar todos os serviços:

```bash
# 1. Verificar todos os health checks
for port in 8001 8002 8003 8004 8005 8006 8007; do
  echo "Port $port:"
  curl -s http://localhost:$port/health | jq '.status'
done

# 2. Verificar todas as métricas
for port in 9001 9002 9003 9004 9005 9006 9007; do
  echo "=== Metrics $port ==="
  curl -s http://localhost:$port/metrics | head -10
done

# 3. Verificar filas no RabbitMQ
docker exec support-rabbitmq rabbitmqctl list_queues name messages consumers

# 4. Verificar targets no Prometheus
open http://localhost:9090/targets

# 5. Criar dashboard no Grafana
open http://localhost:3000
```

---

## 🎯 Próximos Passos

1. **Instrumentar os outros 6 serviços** usando este template
2. **Testar fluxo end-to-end** enviando email real
3. **Criar dashboards Grafana** com as métricas coletadas
4. **Configurar alertas** para produção
5. **Migrar para `QUEUE_MODE=queue`** quando estável

---

**Documentação relacionada:**
- [GUIA_COMPLETO_SETUP.md](GUIA_COMPLETO_SETUP.md) - Setup inicial completo
- [IMPLEMENTACAO_STATUS.md](support-automation-platform/IMPLEMENTACAO_STATUS.md) - Status da implementação

**Última atualização:** 2026-02-05
