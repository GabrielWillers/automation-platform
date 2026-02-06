"""
Utilitário de métricas Prometheus para todos os microserviços.
Fornece collectors pré-configurados para HTTP, Queue, Business e External APIs.
"""

from typing import Callable
from prometheus_client import Counter, Histogram, Gauge, Info, CollectorRegistry, REGISTRY
import logging

logger = logging.getLogger(__name__)


class ServiceMetrics:
    """
    Classe centralizada de métricas Prometheus para um serviço.

    Fornece collectors para:
    - HTTP requests (count, duration, size)
    - Queue operations (published, consumed, failed, duration)
    - Business metrics (emails processed, scores, tokens)
    - External API calls (OpenAI, Pinecone, Gmail)
    - System info (service, version, environment)
    """

    def __init__(
        self,
        service_name: str,
        environment: str = "production",
        version: str = "1.0.0",
        registry: CollectorRegistry = REGISTRY
    ):
        """
        Inicializa métricas para um serviço.

        Args:
            service_name: Nome do serviço (ex: 'email-ingest')
            environment: Ambiente (dev, staging, production)
            version: Versão do serviço
            registry: Registry do Prometheus (default: REGISTRY global)
        """
        self.service_name = service_name
        self.environment = environment
        self.version = version
        self.registry = registry

        # Inicializar todos os collectors
        self._init_http_metrics()
        self._init_queue_metrics()
        self._init_business_metrics()
        self._init_external_api_metrics()
        self._init_database_metrics()
        self._init_system_metrics()

        logger.info(f"Métricas Prometheus inicializadas para {service_name}")

    def _init_http_metrics(self):
        """Métricas relacionadas a requisições HTTP."""

        # Total de requisições HTTP
        self.http_requests_total = Counter(
            'http_requests_total',
            'Total de requisições HTTP recebidas',
            ['service', 'endpoint', 'method', 'status'],
            registry=self.registry
        )

        # Duração de requisições HTTP
        self.http_request_duration_seconds = Histogram(
            'http_request_duration_seconds',
            'Duração de requisições HTTP em segundos',
            ['service', 'endpoint', 'method'],
            buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
            registry=self.registry
        )

        # Tamanho de requisições HTTP
        self.http_request_size_bytes = Histogram(
            'http_request_size_bytes',
            'Tamanho de requisições HTTP em bytes',
            ['service', 'endpoint'],
            buckets=(100, 1000, 10000, 100000, 1000000),
            registry=self.registry
        )

        # Tamanho de respostas HTTP
        self.http_response_size_bytes = Histogram(
            'http_response_size_bytes',
            'Tamanho de respostas HTTP em bytes',
            ['service', 'endpoint'],
            buckets=(100, 1000, 10000, 100000, 1000000),
            registry=self.registry
        )

    def _init_queue_metrics(self):
        """Métricas relacionadas a filas RabbitMQ."""

        # Mensagens publicadas
        self.queue_messages_published_total = Counter(
            'queue_messages_published_total',
            'Total de mensagens publicadas em filas',
            ['service', 'queue', 'routing_key'],
            registry=self.registry
        )

        # Mensagens consumidas
        self.queue_messages_consumed_total = Counter(
            'queue_messages_consumed_total',
            'Total de mensagens consumidas de filas',
            ['service', 'queue'],
            registry=self.registry
        )

        # Mensagens falhadas
        self.queue_messages_failed_total = Counter(
            'queue_messages_failed_total',
            'Total de mensagens falhadas',
            ['service', 'queue', 'error_type'],
            registry=self.registry
        )

        # Duração de processamento de mensagens
        self.queue_processing_duration_seconds = Histogram(
            'queue_processing_duration_seconds',
            'Duração de processamento de mensagens em segundos',
            ['service', 'queue'],
            buckets=(0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0),
            registry=self.registry
        )

        # Idade de mensagens na fila (tempo desde publicação até consumo)
        self.queue_message_age_seconds = Histogram(
            'queue_message_age_seconds',
            'Idade de mensagens na fila em segundos',
            ['service', 'queue'],
            buckets=(1, 5, 10, 30, 60, 300, 600, 1800, 3600),
            registry=self.registry
        )

        # Retry count de mensagens
        self.queue_message_retries_total = Counter(
            'queue_message_retries_total',
            'Total de retries de mensagens',
            ['service', 'queue', 'retry_count'],
            registry=self.registry
        )

    def _init_business_metrics(self):
        """Métricas de negócio específicas da aplicação."""

        # Emails processados
        self.emails_processed_total = Counter(
            'emails_processed_total',
            'Total de emails processados',
            ['service', 'status'],  # status: success, failed, invalid
            registry=self.registry
        )

        # Scores de RAG (distribuição de similaridade)
        self.rag_query_scores = Histogram(
            'rag_query_scores',
            'Distribuição de scores de busca RAG',
            ['service', 'confidence_level'],  # low, medium, high
            buckets=(0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
            registry=self.registry
        )

        # Tokens de IA usados
        self.ai_tokens_used_total = Counter(
            'ai_tokens_used_total',
            'Total de tokens de IA consumidos',
            ['service', 'model', 'token_type'],  # token_type: prompt, completion
            registry=self.registry
        )

        # Respostas geradas
        self.ai_responses_generated_total = Counter(
            'ai_responses_generated_total',
            'Total de respostas de IA geradas',
            ['service', 'response_type'],  # response_type: answer, clarification, error
            registry=self.registry
        )

        # Nível de confiança das respostas
        self.response_confidence_level = Histogram(
            'response_confidence_level',
            'Nível de confiança das respostas geradas',
            ['service'],
            buckets=(0.0, 0.25, 0.5, 0.75, 0.9, 0.95, 1.0),
            registry=self.registry
        )

        # Documentos indexados
        self.documents_indexed_total = Counter(
            'documents_indexed_total',
            'Total de documentos indexados na base de conhecimento',
            ['service', 'source'],
            registry=self.registry
        )

    def _init_external_api_metrics(self):
        """Métricas para chamadas de APIs externas."""

        # Chamadas de API externa
        self.external_api_calls_total = Counter(
            'external_api_calls_total',
            'Total de chamadas para APIs externas',
            ['service', 'api_name', 'operation', 'status'],  # api_name: openai, pinecone, gmail
            registry=self.registry
        )

        # Duração de chamadas de API externa
        self.external_api_duration_seconds = Histogram(
            'external_api_duration_seconds',
            'Duração de chamadas para APIs externas em segundos',
            ['service', 'api_name', 'operation'],
            buckets=(0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0),
            registry=self.registry
        )

        # Rate limit de APIs
        self.external_api_rate_limited_total = Counter(
            'external_api_rate_limited_total',
            'Total de vezes que API retornou rate limit',
            ['service', 'api_name'],
            registry=self.registry
        )

    def _init_database_metrics(self):
        """Métricas para operações de banco de dados."""

        # Queries executadas
        self.database_queries_total = Counter(
            'database_queries_total',
            'Total de queries de banco de dados',
            ['service', 'operation', 'status'],  # operation: select, insert, update, delete
            registry=self.registry
        )

        # Duração de queries
        self.database_queries_duration_seconds = Histogram(
            'database_queries_duration_seconds',
            'Duração de queries de banco de dados em segundos',
            ['service', 'operation'],
            buckets=(0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0),
            registry=self.registry
        )

        # Conexões ativas no pool
        self.database_connections_active = Gauge(
            'database_connections_active',
            'Número de conexões ativas no pool',
            ['service'],
            registry=self.registry
        )

        # Conexões idle no pool
        self.database_connections_idle = Gauge(
            'database_connections_idle',
            'Número de conexões idle no pool',
            ['service'],
            registry=self.registry
        )

    def _init_system_metrics(self):
        """Métricas de informação do sistema."""

        # Informações do serviço
        self.service_info = Info(
            'service_info',
            'Informações do serviço',
            registry=self.registry
        )
        self.service_info.info({
            'service': self.service_name,
            'version': self.version,
            'environment': self.environment
        })

        # Estado de circuit breaker (se implementado)
        self.circuit_breaker_state = Gauge(
            'circuit_breaker_state',
            'Estado do circuit breaker (0=closed, 1=open, 2=half_open)',
            ['service', 'target'],
            registry=self.registry
        )

        # Falhas de circuit breaker
        self.circuit_breaker_failures_total = Counter(
            'circuit_breaker_failures_total',
            'Total de falhas registradas pelo circuit breaker',
            ['service', 'target'],
            registry=self.registry
        )

    def get_metrics_handler(self) -> Callable:
        """
        Retorna handler ASGI para endpoint /metrics do FastAPI.

        Usage:
            from prometheus_client import make_asgi_app
            metrics_app = make_asgi_app(registry=metrics.registry)
            app.mount("/metrics", metrics_app)

        Returns:
            Callable ASGI handler
        """
        from prometheus_client import make_asgi_app
        return make_asgi_app(registry=self.registry)

    def track_http_request(
        self,
        endpoint: str,
        method: str,
        status_code: int,
        duration: float,
        request_size: int = 0,
        response_size: int = 0
    ):
        """
        Helper para registrar métricas de uma requisição HTTP.

        Args:
            endpoint: Endpoint chamado
            method: Método HTTP (GET, POST, etc)
            status_code: Código de status da resposta
            duration: Duração em segundos
            request_size: Tamanho da requisição em bytes
            response_size: Tamanho da resposta em bytes
        """
        self.http_requests_total.labels(
            service=self.service_name,
            endpoint=endpoint,
            method=method,
            status=str(status_code)
        ).inc()

        self.http_request_duration_seconds.labels(
            service=self.service_name,
            endpoint=endpoint,
            method=method
        ).observe(duration)

        if request_size > 0:
            self.http_request_size_bytes.labels(
                service=self.service_name,
                endpoint=endpoint
            ).observe(request_size)

        if response_size > 0:
            self.http_response_size_bytes.labels(
                service=self.service_name,
                endpoint=endpoint
            ).observe(response_size)

    def track_queue_message(
        self,
        queue_name: str,
        operation: str,  # 'published' or 'consumed'
        duration: float = 0,
        error_type: str = None,
        retry_count: int = 0,
        routing_key: str = "normal"
    ):
        """
        Helper para registrar métricas de mensagem de fila.

        Args:
            queue_name: Nome da fila
            operation: 'published' ou 'consumed'
            duration: Duração do processamento em segundos
            error_type: Tipo de erro, se houver
            retry_count: Número de retries da mensagem
            routing_key: Routing key usada
        """
        if operation == 'published':
            self.queue_messages_published_total.labels(
                service=self.service_name,
                queue=queue_name,
                routing_key=routing_key
            ).inc()
        elif operation == 'consumed':
            self.queue_messages_consumed_total.labels(
                service=self.service_name,
                queue=queue_name
            ).inc()

            if duration > 0:
                self.queue_processing_duration_seconds.labels(
                    service=self.service_name,
                    queue=queue_name
                ).observe(duration)

        if error_type:
            self.queue_messages_failed_total.labels(
                service=self.service_name,
                queue=queue_name,
                error_type=error_type
            ).inc()

        if retry_count > 0:
            self.queue_message_retries_total.labels(
                service=self.service_name,
                queue=queue_name,
                retry_count=str(retry_count)
            ).inc()

    def track_external_api_call(
        self,
        api_name: str,
        operation: str,
        duration: float,
        status: str = "success",
        rate_limited: bool = False
    ):
        """
        Helper para registrar métricas de chamada de API externa.

        Args:
            api_name: Nome da API (openai, pinecone, gmail)
            operation: Operação realizada (embeddings, query, send, etc)
            duration: Duração em segundos
            status: Status da chamada (success, error)
            rate_limited: Se foi rate limited
        """
        self.external_api_calls_total.labels(
            service=self.service_name,
            api_name=api_name,
            operation=operation,
            status=status
        ).inc()

        self.external_api_duration_seconds.labels(
            service=self.service_name,
            api_name=api_name,
            operation=operation
        ).observe(duration)

        if rate_limited:
            self.external_api_rate_limited_total.labels(
                service=self.service_name,
                api_name=api_name
            ).inc()

    def track_database_query(
        self,
        operation: str,
        duration: float,
        status: str = "success"
    ):
        """
        Helper para registrar métricas de query de banco.

        Args:
            operation: Tipo de operação (select, insert, update, delete)
            duration: Duração em segundos
            status: Status da query (success, error)
        """
        self.database_queries_total.labels(
            service=self.service_name,
            operation=operation,
            status=status
        ).inc()

        self.database_queries_duration_seconds.labels(
            service=self.service_name,
            operation=operation
        ).observe(duration)
