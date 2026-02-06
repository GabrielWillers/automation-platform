"""
Cliente RabbitMQ reutilizável para comunicação assíncrona entre microserviços.
Inclui retry, DLQ, deduplicação e logging estruturado.
"""

import asyncio
import json
import time
import logging
from typing import Any, Callable, Dict, Optional
from datetime import datetime
from dataclasses import asdict

import aio_pika
from aio_pika import Message, DeliveryMode, ExchangeType
from aio_pika.abc import AbstractIncomingMessage
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class MessageBrokerClient:
    """Cliente RabbitMQ para comunicação assíncrona entre serviços."""

    def __init__(
        self,
        amqp_url: str,
        exchange_name: str,
        logger: Optional[logging.Logger] = None,
        retry_exchange: str = "support.retry",
        dlq_exchange: str = "support.dlq"
    ):
        """
        Inicializa cliente RabbitMQ.

        Args:
            amqp_url: URL de conexão AMQP (ex: amqp://user:pass@host:5672/vhost)
            exchange_name: Nome do exchange principal para roteamento
            logger: Logger opcional para logging estruturado
            retry_exchange: Nome do exchange para mensagens com retry
            dlq_exchange: Nome do exchange para dead-letter queue
        """
        self.amqp_url = amqp_url
        self.exchange_name = exchange_name
        self.retry_exchange = retry_exchange
        self.dlq_exchange = dlq_exchange
        self.logger = logger or logging.getLogger(__name__)

        self._connection: Optional[aio_pika.RobustConnection] = None
        self._channel: Optional[aio_pika.Channel] = None
        self._exchange: Optional[aio_pika.Exchange] = None
        self._dlq_exchange: Optional[aio_pika.Exchange] = None
        self._retry_exchange: Optional[aio_pika.Exchange] = None

        # Cache para deduplicação de mensagens (message_id -> timestamp)
        self._processed_messages: Dict[str, float] = {}
        self._cache_ttl = 60  # TTL de 60 segundos para cache

    async def connect(self) -> None:
        """
        Conecta ao RabbitMQ com reconnection automática.
        """
        try:
            self.logger.info(f"Conectando ao RabbitMQ: {self.amqp_url.split('@')[1]}")

            # RobustConnection faz reconnection automática
            self._connection = await aio_pika.connect_robust(
                self.amqp_url,
                timeout=30.0
            )

            self._channel = await self._connection.channel()

            # Habilita publisher confirms para confiabilidade
            await self._channel.set_qos(prefetch_count=1)

            # Declara exchanges
            self._exchange = await self._channel.declare_exchange(
                self.exchange_name,
                ExchangeType.TOPIC,
                durable=True
            )

            self._dlq_exchange = await self._channel.declare_exchange(
                self.dlq_exchange,
                ExchangeType.TOPIC,
                durable=True
            )

            self._retry_exchange = await self._channel.declare_exchange(
                self.retry_exchange,
                ExchangeType.TOPIC,
                durable=True
            )

            self.logger.info("Conectado ao RabbitMQ com sucesso")

        except Exception as e:
            self.logger.error(f"Erro ao conectar ao RabbitMQ: {e}")
            raise

    async def disconnect(self) -> None:
        """Desconecta do RabbitMQ."""
        try:
            if self._connection and not self._connection.is_closed:
                await self._connection.close()
                self.logger.info("Desconectado do RabbitMQ")
        except Exception as e:
            self.logger.error(f"Erro ao desconectar do RabbitMQ: {e}")

    async def declare_queue(
        self,
        queue_name: str,
        durable: bool = True,
        dlq: bool = True,
        ttl_ms: Optional[int] = None,
        max_length: int = 10000
    ) -> aio_pika.Queue:
        """
        Declara uma fila com configurações.

        Args:
            queue_name: Nome da fila
            durable: Se a fila sobrevive a restart do broker
            dlq: Se deve criar dead-letter queue
            ttl_ms: TTL de mensagens em milissegundos
            max_length: Tamanho máximo da fila

        Returns:
            Fila declarada
        """
        if not self._channel:
            raise RuntimeError("Canal não conectado. Chame connect() primeiro.")

        arguments = {}

        # Configurar DLQ
        if dlq:
            arguments["x-dead-letter-exchange"] = self.dlq_exchange
            arguments["x-dead-letter-routing-key"] = f"{queue_name}.failed"

        # TTL de mensagens
        if ttl_ms:
            arguments["x-message-ttl"] = ttl_ms

        # Tamanho máximo
        arguments["x-max-length"] = max_length

        # Suporte a prioridade (0-2)
        arguments["x-max-priority"] = 2

        queue = await self._channel.declare_queue(
            queue_name,
            durable=durable,
            arguments=arguments
        )

        # Bind queue ao exchange
        routing_key = f"{queue_name}.*"
        await queue.bind(self._exchange, routing_key=routing_key)

        self.logger.info(f"Fila declarada: {queue_name} (durable={durable}, dlq={dlq})")

        # Declarar DLQ correspondente
        if dlq:
            dlq_name = f"{queue_name}.dlq"
            dlq_queue = await self._channel.declare_queue(
                dlq_name,
                durable=True
            )
            await dlq_queue.bind(self._dlq_exchange, routing_key=f"{queue_name}.failed")
            self.logger.info(f"DLQ declarada: {dlq_name}")

        return queue

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def publish(
        self,
        queue_name: str,
        message: Any,
        priority: int = 0,
        routing_key_suffix: str = "normal"
    ) -> bool:
        """
        Publica mensagem em uma fila com retry automático.

        Args:
            queue_name: Nome da fila destino
            message: Mensagem a enviar (Pydantic BaseModel ou dict)
            priority: Prioridade da mensagem (0=normal, 1=high, 2=urgent)
            routing_key_suffix: Sufixo da routing key (ex: 'normal', 'urgent')

        Returns:
            True se publicado com sucesso
        """
        if not self._exchange:
            raise RuntimeError("Exchange não conectado. Chame connect() primeiro.")

        try:
            # Serializar mensagem
            if hasattr(message, 'model_dump'):
                # Pydantic v2
                message_dict = message.model_dump()
            elif hasattr(message, 'dict'):
                # Pydantic v1
                message_dict = message.dict()
            elif hasattr(message, '__dataclass_fields__'):
                # Dataclass
                message_dict = asdict(message)
            else:
                # Assumir dict
                message_dict = message

            message_body = json.dumps(message_dict, default=str)

            # Criar mensagem AMQP
            amqp_message = Message(
                body=message_body.encode(),
                delivery_mode=DeliveryMode.PERSISTENT,  # Persistente
                priority=priority,
                content_type="application/json",
                timestamp=datetime.utcnow()
            )

            # Routing key: queue_name.suffix
            routing_key = f"{queue_name}.{routing_key_suffix}"

            # Publicar com publisher confirm
            await self._exchange.publish(
                amqp_message,
                routing_key=routing_key,
                mandatory=True  # Falha se fila não existe
            )

            self.logger.debug(
                f"Mensagem publicada: {queue_name} "
                f"(message_id={message_dict.get('message_id', 'N/A')}, priority={priority})"
            )

            return True

        except Exception as e:
            self.logger.error(f"Erro ao publicar mensagem em {queue_name}: {e}")
            raise

    async def consume(
        self,
        queue_name: str,
        callback: Callable,
        prefetch_count: int = 1,
        auto_ack: bool = False
    ) -> None:
        """
        Inicia consumidor de mensagens.

        Args:
            queue_name: Nome da fila a consumir
            callback: Função async que processa a mensagem
            prefetch_count: Número de mensagens a pré-buscar
            auto_ack: Se deve fazer ack automático (não recomendado)
        """
        if not self._channel:
            raise RuntimeError("Canal não conectado. Chame connect() primeiro.")

        try:
            await self._channel.set_qos(prefetch_count=prefetch_count)

            queue = await self._channel.get_queue(queue_name)

            self.logger.info(f"Iniciando consumidor para fila: {queue_name}")

            async with queue.iterator() as queue_iter:
                async for message in queue_iter:
                    async with message.process(ignore_processed=True):
                        await self._process_message(
                            message,
                            callback,
                            queue_name,
                            auto_ack
                        )

        except Exception as e:
            self.logger.error(f"Erro no consumidor de {queue_name}: {e}")
            raise

    async def _process_message(
        self,
        message: AbstractIncomingMessage,
        callback: Callable,
        queue_name: str,
        auto_ack: bool
    ) -> None:
        """
        Processa uma mensagem individual com deduplicação e tratamento de erro.

        Args:
            message: Mensagem AMQP recebida
            callback: Função de processamento
            queue_name: Nome da fila
            auto_ack: Se deve fazer ack automático
        """
        try:
            # Parse JSON
            message_dict = json.loads(message.body.decode())
            message_id = message_dict.get('message_id')

            # Deduplicação
            if message_id and self._is_duplicate(message_id):
                self.logger.warning(f"Mensagem duplicada ignorada: {message_id}")
                if not auto_ack:
                    await message.ack()
                return

            # Adicionar ao cache de processados
            if message_id:
                self._processed_messages[message_id] = time.time()

            # Limpar cache antigo
            self._cleanup_cache()

            # Processar mensagem
            self.logger.debug(f"Processando mensagem de {queue_name}: {message_id}")

            # Chamar callback
            await callback(message_dict)

            # ACK manual
            if not auto_ack:
                await message.ack()

            self.logger.debug(f"Mensagem processada com sucesso: {message_id}")

        except json.JSONDecodeError as e:
            self.logger.error(f"Erro ao decodificar mensagem: {e}")
            # Poison message - enviar para DLQ sem retry
            if not auto_ack:
                await message.reject(requeue=False)

        except Exception as e:
            self.logger.error(f"Erro ao processar mensagem de {queue_name}: {e}")

            # Verificar retry count
            retry_count = message_dict.get('retry_count', 0)
            max_retries = 3

            if retry_count < max_retries:
                # Incrementar retry count e reenviar
                self.logger.warning(
                    f"Reenviando mensagem para retry "
                    f"(tentativa {retry_count + 1}/{max_retries})"
                )

                message_dict['retry_count'] = retry_count + 1

                # Delay exponencial: 2^retry_count segundos
                delay_ms = (2 ** retry_count) * 1000

                # Publicar para fila de retry
                await self._publish_to_retry(
                    queue_name,
                    message_dict,
                    delay_ms
                )

                # ACK mensagem original
                if not auto_ack:
                    await message.ack()
            else:
                # Max retries excedido - enviar para DLQ
                self.logger.error(
                    f"Max retries excedido para mensagem {message_id}. "
                    f"Enviando para DLQ."
                )
                if not auto_ack:
                    await message.reject(requeue=False)

    async def _publish_to_retry(
        self,
        original_queue: str,
        message_dict: Dict[str, Any],
        delay_ms: int
    ) -> None:
        """
        Publica mensagem para fila de retry com delay.

        Args:
            original_queue: Nome da fila original
            message_dict: Dados da mensagem
            delay_ms: Delay em milissegundos antes de reprocessar
        """
        try:
            retry_queue_name = f"{original_queue}.retry"

            # Declarar fila de retry com TTL
            retry_queue = await self._channel.declare_queue(
                retry_queue_name,
                durable=True,
                arguments={
                    "x-message-ttl": delay_ms,
                    "x-dead-letter-exchange": self.exchange_name,
                    "x-dead-letter-routing-key": f"{original_queue}.normal"
                }
            )

            await retry_queue.bind(self._retry_exchange, routing_key=retry_queue_name)

            # Publicar
            message_body = json.dumps(message_dict, default=str)
            amqp_message = Message(
                body=message_body.encode(),
                delivery_mode=DeliveryMode.PERSISTENT,
                content_type="application/json"
            )

            await self._retry_exchange.publish(
                amqp_message,
                routing_key=retry_queue_name
            )

            self.logger.debug(
                f"Mensagem publicada para retry queue: {retry_queue_name} "
                f"(delay={delay_ms}ms)"
            )

        except Exception as e:
            self.logger.error(f"Erro ao publicar para retry queue: {e}")
            # Não re-raise para não bloquear consumidor

    def _is_duplicate(self, message_id: str) -> bool:
        """
        Verifica se mensagem já foi processada recentemente.

        Args:
            message_id: ID da mensagem

        Returns:
            True se duplicada
        """
        if message_id not in self._processed_messages:
            return False

        # Verificar se ainda está dentro do TTL
        timestamp = self._processed_messages[message_id]
        age = time.time() - timestamp

        return age < self._cache_ttl

    def _cleanup_cache(self) -> None:
        """Remove entradas antigas do cache de deduplicação."""
        now = time.time()
        expired = [
            msg_id for msg_id, timestamp in self._processed_messages.items()
            if now - timestamp > self._cache_ttl
        ]

        for msg_id in expired:
            del self._processed_messages[msg_id]

        if expired:
            self.logger.debug(f"Cache limpo: {len(expired)} entradas removidas")

    async def health_check(self) -> bool:
        """
        Verifica se o broker está saudável.

        Returns:
            True se conectado e funcionando
        """
        try:
            return (
                self._connection is not None and
                not self._connection.is_closed and
                self._channel is not None and
                not self._channel.is_closed
            )
        except Exception:
            return False
