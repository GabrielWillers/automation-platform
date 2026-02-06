"""
Engine de filtro e consolidação de conhecimento.
Aplica regras de qualidade e decide se deve responder.
"""

from typing import List, Dict, Any, Tuple
from difflib import SequenceMatcher
import logging

logger = logging.getLogger(__name__)


class KnowledgeFilterEngine:
    """Engine para filtrar e consolidar conhecimento do RAG."""

    def __init__(
        self,
        min_score: float = 0.50,
        high_confidence: float = 0.75,
        max_length: int = 3000,
        max_sources: int = 3,
        similarity_threshold: float = 0.85
    ):
        self.min_score = min_score
        self.high_confidence = high_confidence
        self.max_length = max_length
        self.max_sources = max_sources
        self.similarity_threshold = similarity_threshold

    def filter_by_score(self, matches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filtra matches pelo score mínimo.

        Args:
            matches: Lista de matches do RAG

        Returns:
            Matches filtrados
        """
        filtered = [m for m in matches if m.get("score", 0) >= self.min_score]
        logger.debug(f"Filtro por score: {len(matches)} -> {len(filtered)} matches")
        return filtered

    def _content_similarity(self, text1: str, text2: str) -> float:
        """Calcula similaridade entre dois textos."""
        return SequenceMatcher(None, text1.lower(), text2.lower()).ratio()

    def deduplicate_by_id(self, matches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Remove duplicatas por doc_id.

        Args:
            matches: Lista de matches

        Returns:
            Matches sem duplicatas de ID
        """
        seen_ids = set()
        unique = []

        for match in matches:
            doc_id = match.get("doc_id", "")
            if doc_id not in seen_ids:
                seen_ids.add(doc_id)
                unique.append(match)

        logger.debug(f"Dedup por ID: {len(matches)} -> {len(unique)} matches")
        return unique

    def deduplicate_by_content(self, matches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Remove duplicatas por conteúdo similar.

        Args:
            matches: Lista de matches

        Returns:
            Matches sem duplicatas de conteúdo
        """
        unique = []

        for match in matches:
            content = match.get("content", "")
            is_duplicate = False

            for existing in unique:
                existing_content = existing.get("content", "")
                similarity = self._content_similarity(content, existing_content)

                if similarity >= self.similarity_threshold:
                    is_duplicate = True
                    # Mantém o de maior score
                    if match.get("score", 0) > existing.get("score", 0):
                        unique.remove(existing)
                        unique.append(match)
                    break

            if not is_duplicate:
                unique.append(match)

        logger.debug(f"Dedup por conteúdo: {len(matches)} -> {len(unique)} matches")
        return unique

    def sort_by_score(self, matches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Ordena matches por score decrescente."""
        return sorted(matches, key=lambda x: x.get("score", 0), reverse=True)

    def truncate_content(self, matches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Trunca conteúdo de cada match para tamanho máximo.

        Args:
            matches: Lista de matches

        Returns:
            Matches com conteúdo truncado
        """
        truncated = []
        max_per_match = self.max_length // max(len(matches), 1)

        for match in matches:
            content = match.get("content", "")
            if len(content) > max_per_match:
                # Trunca em limite de sentença
                truncated_content = content[:max_per_match]
                last_period = truncated_content.rfind(".")
                if last_period > max_per_match * 0.7:
                    truncated_content = truncated_content[:last_period + 1]
                match = {**match, "content": truncated_content.strip()}
            truncated.append(match)

        return truncated

    def consolidate_knowledge(self, matches: List[Dict[str, Any]]) -> str:
        """
        Consolida conhecimento de múltiplos matches em texto único.

        Args:
            matches: Lista de matches filtrados

        Returns:
            Texto consolidado
        """
        if not matches:
            return ""

        # Limita número de fontes
        top_matches = matches[:self.max_sources]

        # Consolida
        parts = []
        for i, match in enumerate(top_matches, 1):
            content = match.get("content", "").strip()
            source = match.get("source", "")
            score = match.get("score", 0)

            if content:
                header = f"[Fonte {i}] (Relevância: {score:.0%})"
                if source:
                    header += f" - {source}"
                parts.append(f"{header}\n{content}")

        consolidated = "\n\n".join(parts)

        # Trunca total se necessário
        if len(consolidated) > self.max_length:
            consolidated = consolidated[:self.max_length]
            last_period = consolidated.rfind(".")
            if last_period > self.max_length * 0.8:
                consolidated = consolidated[:last_period + 1]

        return consolidated.strip()

    def determine_confidence_level(self, best_score: float) -> str:
        """
        Determina nível de confiança baseado no score.

        Args:
            best_score: Melhor score encontrado

        Returns:
            Nível: low, medium, high
        """
        if best_score >= self.high_confidence:
            return "high"
        elif best_score >= self.min_score:
            return "medium"
        else:
            return "low"

    def should_auto_reply(
        self,
        matches: List[Dict[str, Any]],
        best_score: float
    ) -> Tuple[bool, str]:
        """
        Decide se deve responder automaticamente.

        Args:
            matches: Matches filtrados
            best_score: Melhor score

        Returns:
            Tupla (deve_responder, razão)
        """
        if not matches:
            return False, "Nenhum conhecimento relevante encontrado"

        if best_score < self.min_score:
            return False, f"Score abaixo do mínimo ({best_score:.2f} < {self.min_score})"

        # Verificações adicionais podem ser adicionadas aqui
        # Ex: detectar perguntas complexas, tópicos sensíveis, etc.

        if best_score >= self.high_confidence:
            return True, "Alta confiança no conhecimento encontrado"

        if best_score >= self.min_score:
            return True, "Confiança média - resposta pode precisar de revisão"

        return False, "Confiança insuficiente para resposta automática"

    def process(self, matches: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Pipeline completo de filtro e consolidação.

        Args:
            matches: Matches brutos do RAG

        Returns:
            Resultado do filtro com decisão e conhecimento
        """
        logger.info(f"Processando {len(matches)} matches")

        # Pipeline de filtro
        filtered = self.filter_by_score(matches)
        filtered = self.deduplicate_by_id(filtered)
        filtered = self.deduplicate_by_content(filtered)
        filtered = self.sort_by_score(filtered)
        filtered = self.truncate_content(filtered)

        # Melhor score
        best_score = filtered[0].get("score", 0) if filtered else 0

        # Consolida conhecimento
        consolidated = self.consolidate_knowledge(filtered)

        # Extrai fontes
        sources = list(set(
            m.get("source", "") for m in filtered[:self.max_sources]
            if m.get("source")
        ))

        # Decide
        should_reply, reason = self.should_auto_reply(filtered, best_score)
        confidence = self.determine_confidence_level(best_score)

        result = {
            "should_reply": should_reply,
            "best_score": best_score,
            "consolidated_knowledge": consolidated,
            "sources": sources,
            "confidence_level": confidence,
            "reason": reason if not should_reply else None,
            "filtered_count": len(filtered),
            "original_count": len(matches)
        }

        logger.info(
            f"Filtro concluído: should_reply={should_reply}, "
            f"score={best_score:.2f}, confidence={confidence}"
        )

        return result
