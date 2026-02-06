"""
Serviço de geração de embeddings usando OpenAI.
"""

from typing import List
from openai import OpenAI
import logging

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Serviço para geração de embeddings vetoriais."""

    def __init__(self, api_key: str, model: str = "text-embedding-ada-002"):
        self.client = OpenAI(api_key=api_key)
        self.model = model

    async def generate_embedding(self, text: str) -> List[float]:
        """
        Gera embedding para um texto.

        Args:
            text: Texto para gerar embedding

        Returns:
            Lista de floats representando o vetor
        """
        try:
            # Remove quebras de linha e trunca se necessário
            clean_text = text.replace("\n", " ").strip()

            # OpenAI tem limite de tokens, truncamos para ~8000 chars como segurança
            if len(clean_text) > 8000:
                clean_text = clean_text[:8000]

            response = self.client.embeddings.create(
                input=clean_text,
                model=self.model
            )

            embedding = response.data[0].embedding
            logger.debug(f"Embedding gerado com {len(embedding)} dimensões")

            return embedding

        except Exception as e:
            logger.error(f"Erro ao gerar embedding: {e}")
            raise

    async def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Gera embeddings para múltiplos textos em batch.

        Args:
            texts: Lista de textos

        Returns:
            Lista de embeddings
        """
        try:
            clean_texts = [t.replace("\n", " ").strip()[:8000] for t in texts]

            response = self.client.embeddings.create(
                input=clean_texts,
                model=self.model
            )

            embeddings = [item.embedding for item in response.data]
            logger.debug(f"Batch de {len(embeddings)} embeddings gerados")

            return embeddings

        except Exception as e:
            logger.error(f"Erro ao gerar batch de embeddings: {e}")
            raise
