"""
Cliente Pinecone para busca vetorial.
"""

from typing import List, Dict, Any, Optional
from pinecone import Pinecone
import logging

logger = logging.getLogger(__name__)


class PineconeClient:
    """Cliente para interação com Pinecone."""

    def __init__(
        self,
        api_key: str,
        index_name: str,
        namespace: Optional[str] = None
    ):
        self.pc = Pinecone(api_key=api_key)
        self.index = self.pc.Index(index_name)
        self.namespace = namespace
        self.index_name = index_name

    async def query(
        self,
        vector: List[float],
        top_k: int = 5,
        filter: Optional[Dict[str, Any]] = None,
        include_metadata: bool = True,
        namespace: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Consulta vetores similares no Pinecone.

        Args:
            vector: Vetor de query (embedding)
            top_k: Número máximo de resultados
            filter: Filtros de metadata
            include_metadata: Se deve incluir metadata
            namespace: Namespace específico (opcional)

        Returns:
            Lista de matches com id, score e metadata
        """
        try:
            ns = namespace or self.namespace

            results = self.index.query(
                vector=vector,
                top_k=top_k,
                filter=filter,
                include_metadata=include_metadata,
                namespace=ns
            )

            matches = []
            for match in results.get("matches", []):
                matches.append({
                    "doc_id": match["id"],
                    "score": match["score"],
                    "metadata": match.get("metadata", {}),
                    "content": match.get("metadata", {}).get("content", ""),
                    "source": match.get("metadata", {}).get("source", "")
                })

            logger.info(f"Query retornou {len(matches)} matches")
            return matches

        except Exception as e:
            logger.error(f"Erro na query Pinecone: {e}")
            raise

    async def upsert(
        self,
        vectors: List[Dict[str, Any]],
        namespace: Optional[str] = None
    ) -> int:
        """
        Insere ou atualiza vetores no Pinecone.

        Args:
            vectors: Lista de dicts com id, values (vetor) e metadata
            namespace: Namespace específico

        Returns:
            Número de vetores inseridos
        """
        try:
            ns = namespace or self.namespace

            # Formato: [(id, vector, metadata), ...]
            records = [
                (v["id"], v["values"], v.get("metadata", {}))
                for v in vectors
            ]

            self.index.upsert(vectors=records, namespace=ns)

            logger.info(f"Upsert de {len(records)} vetores realizado")
            return len(records)

        except Exception as e:
            logger.error(f"Erro no upsert Pinecone: {e}")
            raise

    async def delete(
        self,
        ids: List[str],
        namespace: Optional[str] = None
    ) -> bool:
        """
        Remove vetores do Pinecone.

        Args:
            ids: Lista de IDs para remover
            namespace: Namespace específico

        Returns:
            True se sucesso
        """
        try:
            ns = namespace or self.namespace
            self.index.delete(ids=ids, namespace=ns)
            logger.info(f"Deletados {len(ids)} vetores")
            return True
        except Exception as e:
            logger.error(f"Erro ao deletar vetores: {e}")
            return False

    async def describe_index(self) -> Dict[str, Any]:
        """Retorna estatísticas do índice."""
        try:
            stats = self.index.describe_index_stats()
            return {
                "dimension": stats.get("dimension"),
                "total_vector_count": stats.get("total_vector_count"),
                "namespaces": stats.get("namespaces", {})
            }
        except Exception as e:
            logger.error(f"Erro ao descrever índice: {e}")
            raise
