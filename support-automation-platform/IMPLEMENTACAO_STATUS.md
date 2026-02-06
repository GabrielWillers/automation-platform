# Status da Implementação - RabbitMQ + Prometheus

## ✅ Completado (Fase 1 - Infraestrutura Base)

### 1. Utilitários Compartilhados
- ✅ **[shared/utils/message_broker.py](shared/utils/message_broker.py)** - Cliente RabbitMQ completo
  - Async/await com aio-pika
  - Publisher confirms
  - Manual ack/nack
  - Deduplicação de mensagens (TTL 60s)
  - Dead-letter queue support
  - Retry exponencial
  - Health check

- ✅ **[shared/utils/prometheus_metrics.py](shared/utils/prometheus_metrics.py)** - Métricas centralizadas
  - HTTP metrics (requests, duration, size)
  - Queue metrics (published, consumed, failed, duration)
  - Business metrics (emails, scores, tokens)
  - External API metrics (OpenAI, Pinecone, Gmail)
  - Database metrics (queries, connections)
  - Helper methods para tracking

- ✅ **[shared/models/messages.py](shared/models/messages.py)** - Modelos Pydantic
  - QueueMessage (base)
  - EmailIngestMessage
  - PreprocessingMessage
  - RAGRetrievalMessage
  - KnowledgeFilterMessage
  - AIResponseMessage
  - ConversationMemoryMessage
  - Factory function

### 2. Infraestrutura Docker

- ✅ **[docker-compose.yml](docker-compose.yml)** - Atualizado com:
  - RabbitMQ 3.13 Management
  - RabbitMQ Exporter para Prometheus
  - Prometheus 3.2.0
  - Grafana 11.5.0
  - Todos os 7 serviços com:
    - Porta de métricas (9001-9007)
    - Variáveis RabbitMQ
    - depends_on rabbitmq
    - Network monitoring-network

- ✅ **[infrastructure/rabbitmq/definitions.json](infrastructure/rabbitmq/definitions.json)** - Topologia completa
  - 6 filas principais (preprocessing.email_received, rag-retrieval.text_processed, etc.)
  - 6 DLQs (.dlq para cada fila)
  - 3 exchanges (support.events, support.dlq, support.retry)
  - Bindings configurados
  - TTL 24h, max length 10k, priority support

### 3. Monitoring

- ✅ **[prometheus/prometheus.yml](prometheus/prometheus.yml)** - Scrape configs
  - Todos os 7 serviços na porta 9000
  - RabbitMQ exporter na porta 9419
  - Interval 15s

- ✅ **[prometheus/alerts.yml](prometheus/alerts.yml)** - 30+ regras de alerta
  - Service health (down, restart loop)
  - Queue health (depth, DLQ, no consumers)
  - Performance (latency, processing time)
  - Error rates (HTTP, queue)
  - External APIs (OpenAI, Pinecone, Gmail)
  - Database (latency, connections, errors)
  - Business metrics (processing rate, confidence)
  - RabbitMQ broker (down, memory, disk)

- ✅ **[grafana/provisioning/](grafana/provisioning/)** - Auto-provisioning
  - Datasource Prometheus configurado
  - Dashboard provisioning setup
  - README com queries e instruções

- ✅ **[.env.example](.env.example)** - Variáveis atualizadas
  - RABBITMQ_USER, RABBITMQ_PASS, RABBITMQ_VHOST
  - RABBITMQ_EXCHANGE, QUEUE_MODE
  - ENABLE_METRICS, METRICS_PORT
  - GRAFANA_PASSWORD

## 📋 Pendente (Fase 2 - Instrumentação dos Serviços)

### Para CADA um dos 7 serviços

Cada serviço precisa ser atualizado com o seguinte padrão:

#### 1. Atualizar `services/{service}/app/config.py`

Adicionar ao Settings:
```python
# RabbitMQ
rabbitmq_url: str = "amqp://support:support_queue_2026@rabbitmq:5672/%2Fsupport"
rabbitmq_exchange: str = "support.events"
queue_mode: str = "dual"  # http, queue, dual
rabbitmq_prefetch_count: int = 1

# Monitoring
enable_metrics: bool = True
metrics_port: int = 9000
```

#### 2. Atualizar `services/{service}/app/main.py`

**Imports:**
```python
from prometheus_client import make_asgi_app
import asyncio
import time
from datetime import datetime

from shared.utils.message_broker import MessageBrokerClient
from shared.utils.prometheus_metrics import ServiceMetrics
from shared.models.messages import EmailIngestMessage, PreprocessingMessage  # tipos apropriados
```

**Inicialização:**
```python
# Após settings e logger
metrics = ServiceMetrics(
    service_name=settings.service_name,
    environment=settings.environment
) if settings.enable_metrics else None

broker = MessageBrokerClient(
    amqp_url=settings.rabbitmq_url,
    exchange_name=settings.rabbitmq_exchange,
    logger=logger
) if settings.queue_mode in ['queue', 'dual'] else None
```

**Lifespan:**
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Iniciando {settings.service_name}")

    if broker:
        await broker.connect()
        # Declarar filas que este serviço consome e produz
        await broker.declare_queue("my-queue-in", durable=True, dlq=True)
        await broker.declare_queue("next-queue-out", durable=True, dlq=True)

        if settings.queue_mode in ['queue', 'dual']:
            asyncio.create_task(start_queue_consumer())

    yield

    logger.info(f"Encerrando {settings.service_name}")
    # Fechar clientes existentes
    if broker:
        await broker.disconnect()
```

**Montar métricas:**
```python
if metrics:
    metrics_app = make_asgi_app(registry=metrics.registry)
    app.mount("/metrics", metrics_app)
```

**Queue consumer:**
```python
async def start_queue_consumer():
    """Inicia consumidor de mensagens."""
    try:
        await broker.consume(
            queue_name="my-queue-in",
            callback=process_queue_message,
            prefetch_count=settings.rabbitmq_prefetch_count
        )
    except Exception as e:
        logger.error(f"Queue consumer error: {e}")

async def process_queue_message(message_dict: dict):
    """Processa mensagem da fila."""
    start_time = time.time()

    try:
        # Parse para modelo Pydantic
        message = EmailIngestMessage(**message_dict)  # tipo apropriado

        logger.info(f"Processing queued message: {message.message_id}")

        # PROCESSAR (mesma lógica do endpoint HTTP)
        result = your_processing_logic(message.payload)

        # Métrica de consumo
        if metrics:
            metrics.queue_consumed_total.labels(
                service=settings.service_name,
                queue="my-queue-in"
            ).inc()

        # Publicar na próxima fila se necessário
        if should_continue_pipeline:
            next_message = NextMessage(
                message_id=message.message_id,
                correlation_id=message.correlation_id,
                timestamp=datetime.utcnow(),
                source_service=settings.service_name,
                priority=message.priority,
                payload={...}
            )

            await broker.publish(
                queue_name="next-queue-out",
                message=next_message
            )

            if metrics:
                metrics.queue_published_total.labels(
                    service=settings.service_name,
                    queue="next-queue-out",
                    routing_key="next-queue-out.normal"
                ).inc()

        # Métrica de duração
        duration = time.time() - start_time
        if metrics:
            metrics.queue_processing_duration_seconds.labels(
                service=settings.service_name,
                queue="my-queue-in"
            ).observe(duration)

        logger.info(f"Message processed in {duration:.2f}s")

    except Exception as e:
        logger.error(f"Error processing message: {e}")

        if metrics:
            metrics.queue_messages_failed_total.labels(
                service=settings.service_name,
                queue="my-queue-in",
                error_type=type(e).__name__
            ).inc()

        raise  # Trigger nack → DLQ
```

**Instrumentar endpoints HTTP:**
```python
@app.post("/my-endpoint")
async def my_endpoint(request: MyRequest):
    start_time = time.time()

    try:
        # Lógica existente

        # Métrica HTTP success
        if metrics:
            metrics.http_requests_total.labels(
                service=settings.service_name,
                endpoint="/my-endpoint",
                method="POST",
                status="200"
            ).inc()

        # Escolher HTTP ou Queue baseado em QUEUE_MODE
        if request.process_full_pipeline:
            if settings.queue_mode == 'queue':
                # Publicar na fila
                await broker.publish(...)
            else:
                # HTTP (código existente)
                await http_client.post(...)

        return response

    except Exception as e:
        # Métrica HTTP error
        if metrics:
            metrics.http_requests_total.labels(
                service=settings.service_name,
                endpoint="/my-endpoint",
                method="POST",
                status="500"
            ).inc()

        raise HTTPException(status_code=500, detail=str(e))

    finally:
        # Métrica de duração
        duration = time.time() - start_time
        if metrics:
            metrics.http_request_duration_seconds.labels(
                service=settings.service_name,
                endpoint="/my-endpoint",
                method="POST"
            ).observe(duration)
```

#### 3. Atualizar `requirements.txt` de cada serviço

Adicionar:
```txt
aio-pika==9.4.0
prometheus-client==0.20.0
prometheus-fastapi-instrumentator==7.0.0
```

### Mapeamento de Filas por Serviço

| Serviço | Consome De | Publica Para |
|---------|------------|--------------|
| email-ingest | - | preprocessing.email_received |
| preprocessing | preprocessing.email_received | rag-retrieval.text_processed |
| rag-retrieval | rag-retrieval.text_processed | knowledge-filter.knowledge_retrieved |
| knowledge-filter | knowledge-filter.knowledge_retrieved | ai-response.knowledge_filtered |
| ai-response | ai-response.knowledge_filtered | conversation-memory.response_generated |
| conversation-memory | conversation-memory.response_generated | email-response.conversation_stored |
| email-response | email-response.conversation_stored | - |

## 🧪 Como Testar

### 1. Iniciar Infraestrutura (sem serviços ainda)

```bash
cd support-automation-platform

# Criar .env a partir do exemplo
cp .env.example .env
# Editar .env com suas credenciais

# Iniciar apenas RabbitMQ e Monitoring
docker-compose up -d rabbitmq prometheus grafana rabbitmq-exporter
```

### 2. Verificar Infraestrutura

```bash
# RabbitMQ Management UI
open http://localhost:15672
# Login: support / support_queue_2026
# Verificar: Exchanges, Queues, Bindings

# Prometheus
open http://localhost:9090/targets
# Verificar: rabbitmq target UP

# Grafana
open http://localhost:3000
# Login: admin / admin_grafana_2026
# Verificar: Datasource Prometheus conectado
```

### 3. Após Instrumentar os Serviços

```bash
# Build e start de todos os serviços
docker-compose up -d --build

# Verificar logs
docker-compose logs -f email-ingest preprocessing

# Verificar health de todos
for port in 8001 8002 8003 8004 8005 8006 8007; do
  curl http://localhost:$port/health
done

# Verificar métricas de todos
for port in 9001 9002 9003 9004 9005 9006 9007; do
  curl http://localhost:$port/metrics | head -20
done
```

### 4. Testar Fluxo Completo

```bash
# Modo HTTP (atual)
export QUEUE_MODE=http
docker-compose restart

# Modo Queue
export QUEUE_MODE=queue
docker-compose restart

# Modo Dual (recomendado)
export QUEUE_MODE=dual
docker-compose restart
```

### 5. Monitorar no Prometheus

```promql
# Services UP
up{job=~"email-ingest|preprocessing|.*"}

# Request rate
rate(http_requests_total[5m])

# Queue depth
rabbitmq_queue_messages

# DLQ messages (deve ser 0)
rabbitmq_queue_messages{queue=~".*dlq.*"}
```

## 📚 Documentação Adicional

- **Plano Completo**: [.claude/plans/wobbly-swinging-mitten.md](.claude/plans/wobbly-swinging-mitten.md)
- **Grafana Dashboards**: [grafana/dashboards/README.md](grafana/dashboards/README.md)
- **Deployment**: Seguir ordem reversa (email-response → ... → email-ingest)

## 🎯 Próximos Passos

1. **Instrumentar primeiro serviço** (email-response - sem consumers, mais simples)
2. **Testar isoladamente** com curl ou RabbitMQ UI
3. **Instrumentar os demais** seguindo o mesmo padrão
4. **Deployment gradual** com `QUEUE_MODE=dual`
5. **Monitorar** via Grafana dashboards
6. **Migrar para queue** quando estável

## 💡 Dicas

- **Começar com dual mode** permite rollback instantâneo
- **Testar cada serviço** individualmente antes do próximo
- **Monitorar DLQs** - mensagens lá indicam problemas
- **Usar correlation_id** para rastrear mensagens end-to-end
- **Logs estruturados** facilitam debugging

---

**Implementado por:** Claude Code
**Data:** 2026-02-05
**Status:** Fase 1 Completa (Infraestrutura), Fase 2 Pendente (Instrumentação)
