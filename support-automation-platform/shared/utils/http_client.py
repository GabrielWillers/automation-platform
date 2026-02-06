"""
Cliente HTTP reutilizável para comunicação entre microserviços.
Inclui retry, timeout e logging.
"""

import httpx
from typing import Any, Dict, Optional
from tenacity import retry, stop_after_attempt, wait_exponential
import logging

logger = logging.getLogger(__name__)


class ServiceClient:
    """Cliente HTTP para comunicação entre serviços."""

    def __init__(
        self,
        base_url: str,
        timeout: float = 30.0,
        max_retries: int = 3
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Retorna cliente HTTP (lazy initialization)."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
                headers={"Content-Type": "application/json"}
            )
        return self._client

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def post(
        self,
        endpoint: str,
        data: Dict[str, Any],
        headers: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Faz requisição POST com retry automático.

        Args:
            endpoint: Caminho do endpoint
            data: Dados a enviar
            headers: Headers adicionais

        Returns:
            Resposta JSON do serviço
        """
        client = await self._get_client()
        url = f"{endpoint}"

        logger.debug(f"POST {self.base_url}{url}")

        response = await client.post(
            url,
            json=data,
            headers=headers
        )
        response.raise_for_status()

        return response.json()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def get(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Faz requisição GET com retry automático.

        Args:
            endpoint: Caminho do endpoint
            params: Query parameters
            headers: Headers adicionais

        Returns:
            Resposta JSON do serviço
        """
        client = await self._get_client()

        logger.debug(f"GET {self.base_url}{endpoint}")

        response = await client.get(
            endpoint,
            params=params,
            headers=headers
        )
        response.raise_for_status()

        return response.json()

    async def close(self):
        """Fecha o cliente HTTP."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def health_check(self) -> bool:
        """Verifica se o serviço está saudável."""
        try:
            await self.get("/health")
            return True
        except Exception:
            return False


# Clientes pré-configurados para cada serviço
class ServiceClients:
    """Factory para clientes dos serviços."""

    def __init__(self, config: Dict[str, str]):
        self.preprocessing = ServiceClient(config.get("PREPROCESSING_SERVICE_URL", "http://preprocessing:8002"))
        self.rag_retrieval = ServiceClient(config.get("RAG_SERVICE_URL", "http://rag-retrieval:8003"))
        self.knowledge_filter = ServiceClient(config.get("KNOWLEDGE_FILTER_URL", "http://knowledge-filter:8004"))
        self.ai_response = ServiceClient(config.get("AI_RESPONSE_URL", "http://ai-response:8005"))
        self.conversation_memory = ServiceClient(config.get("CONVERSATION_MEMORY_URL", "http://conversation-memory:8006"))
        self.email_response = ServiceClient(config.get("EMAIL_RESPONSE_URL", "http://email-response:8007"))

    async def close_all(self):
        """Fecha todos os clientes."""
        await self.preprocessing.close()
        await self.rag_retrieval.close()
        await self.knowledge_filter.close()
        await self.ai_response.close()
        await self.conversation_memory.close()
        await self.email_response.close()
