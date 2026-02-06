"""
Processador de texto para normalização e preparação de queries.
"""

import re
from typing import List, Dict, Tuple
from unidecode import unidecode

import logging

logger = logging.getLogger(__name__)


class TextProcessor:
    """Processador de texto para normalização de queries."""

    # Dicionário de expansão de termos técnicos
    TERM_EXPANSIONS: Dict[str, List[str]] = {
        "vhf": ["radio vhf", "very high frequency", "comunicacao maritima"],
        "hf": ["radio hf", "high frequency", "ondas curtas"],
        "ais": ["automatic identification system", "sistema identificacao automatica", "transponder"],
        "gps": ["global positioning system", "navegacao satelite", "posicionamento"],
        "radar": ["deteccao", "navegacao radar", "colisao"],
        "epirb": ["emergency position indicating", "radiobaliza", "sart"],
        "dsc": ["digital selective calling", "chamada seletiva digital"],
        "nmea": ["national marine electronics", "protocolo maritimo"],
        "ssb": ["single side band", "banda lateral unica"],
        "plb": ["personal locator beacon", "localizador pessoal"],
        "navtex": ["navegational telex", "avisos nauticos"],
        "sart": ["search and rescue transponder", "busca salvamento"],
        "erro": ["problema", "falha", "nao funciona", "defeito"],
        "nao funciona": ["erro", "problema", "parou", "travou"],
        "configurar": ["setup", "ajustar", "parametros", "instalar"],
        "atualizar": ["upgrade", "update", "firmware", "versao"],
    }

    # Padrões para remoção
    REMOVE_PATTERNS = [
        r"<[^>]+>",  # Tags HTML
        r"http[s]?://\S+",  # URLs
        r"[\w\.-]+@[\w\.-]+",  # E-mails (já temos o remetente)
        r"[-]{3,}",  # Separadores
        r"[=]{3,}",  # Separadores
        r"_{3,}",  # Separadores
        r"\[cid:[^\]]+\]",  # Imagens inline
        r"^>.*$",  # Citações de e-mail
        r"^On .* wrote:$",  # Headers de resposta
        r"^Em .* escreveu:$",  # Headers de resposta PT
        r"^De:.*$",  # Headers
        r"^Para:.*$",  # Headers
        r"^Enviado:.*$",  # Headers
        r"^Assunto:.*$",  # Headers
    ]

    # Saudações para remover
    GREETINGS = [
        r"^(ol[aá]|oi|bom dia|boa tarde|boa noite|prezados?|caros?)[,!.]?\s*",
        r"^(hello|hi|dear|good morning|good afternoon)[,!.]?\s*",
    ]

    # Despedidas para remover
    CLOSINGS = [
        r"(atenciosamente|att\.?|cordialmente|abra[çc]os?|obrigad[oa])[,.]?\s*$",
        r"(regards|best regards|thanks|thank you|sincerely)[,.]?\s*$",
        r"--\s*$",
    ]

    def __init__(self, max_length: int = 2000, min_length: int = 10):
        self.max_length = max_length
        self.min_length = min_length

    def normalize(self, text: str) -> str:
        """
        Normaliza texto para busca.

        Args:
            text: Texto original

        Returns:
            Texto normalizado
        """
        if not text:
            return ""

        # Converte para lowercase
        normalized = text.lower()

        # Remove padrões indesejados
        for pattern in self.REMOVE_PATTERNS:
            normalized = re.sub(pattern, " ", normalized, flags=re.MULTILINE | re.IGNORECASE)

        # Remove saudações
        for pattern in self.GREETINGS:
            normalized = re.sub(pattern, "", normalized, flags=re.IGNORECASE)

        # Remove despedidas
        for pattern in self.CLOSINGS:
            normalized = re.sub(pattern, "", normalized, flags=re.IGNORECASE)

        # Remove múltiplas quebras de linha
        normalized = re.sub(r"\n+", " ", normalized)

        # Remove múltiplos espaços
        normalized = re.sub(r"\s+", " ", normalized)

        # Remove caracteres especiais mantendo pontuação básica
        normalized = re.sub(r"[^\w\s.,?!-]", " ", normalized)

        # Trim
        normalized = normalized.strip()

        return normalized

    def expand_terms(self, text: str) -> Tuple[str, List[str]]:
        """
        Expande termos técnicos com sinônimos e variações.

        Args:
            text: Texto normalizado

        Returns:
            Tupla (texto_expandido, termos_encontrados)
        """
        found_terms = []
        expanded = text

        for term, expansions in self.TERM_EXPANSIONS.items():
            if term in text.lower():
                found_terms.append(term)
                # Adiciona expansões ao texto para melhor busca
                expansion_text = " " + " ".join(expansions[:2])  # Limita expansões
                expanded += expansion_text

        return expanded, found_terms

    def truncate(self, text: str) -> str:
        """
        Trunca texto para tamanho máximo mantendo sentido.

        Args:
            text: Texto a truncar

        Returns:
            Texto truncado
        """
        if len(text) <= self.max_length:
            return text

        # Trunca em limite de sentença se possível
        truncated = text[:self.max_length]

        # Tenta encontrar último ponto ou quebra
        last_period = truncated.rfind(".")
        last_question = truncated.rfind("?")
        last_break = max(last_period, last_question)

        if last_break > self.max_length * 0.7:  # Se está depois de 70%
            truncated = truncated[:last_break + 1]

        return truncated.strip()

    def detect_language(self, text: str) -> str:
        """
        Detecta idioma do texto (simplificado).

        Args:
            text: Texto para análise

        Returns:
            Código do idioma (pt-br, en, etc.)
        """
        pt_keywords = ["você", "como", "qual", "quando", "onde", "porque", "problema", "ajuda", "obrigado"]
        en_keywords = ["you", "how", "what", "when", "where", "why", "problem", "help", "thanks"]

        text_lower = text.lower()

        pt_count = sum(1 for word in pt_keywords if word in text_lower)
        en_count = sum(1 for word in en_keywords if word in text_lower)

        return "pt-br" if pt_count >= en_count else "en"

    def process(self, text: str) -> Dict:
        """
        Pipeline completo de processamento.

        Args:
            text: Texto original do e-mail

        Returns:
            Dicionário com resultados do processamento
        """
        # Normaliza
        normalized = self.normalize(text)

        # Verifica tamanho mínimo
        if len(normalized) < self.min_length:
            logger.warning(f"Texto muito curto após normalização: {len(normalized)} chars")
            return {
                "normalized_query": normalized,
                "expanded_query": normalized,
                "expanded_terms": [],
                "language": "pt-br",
                "original_length": len(text),
                "processed_length": len(normalized),
                "is_valid": False,
                "validation_error": "Texto muito curto para processamento"
            }

        # Expande termos
        expanded, terms = self.expand_terms(normalized)

        # Trunca
        final_query = self.truncate(expanded)

        # Detecta idioma
        language = self.detect_language(normalized)

        return {
            "normalized_query": normalized,
            "expanded_query": final_query,
            "expanded_terms": terms,
            "language": language,
            "original_length": len(text),
            "processed_length": len(final_query),
            "is_valid": True,
            "validation_error": None
        }
