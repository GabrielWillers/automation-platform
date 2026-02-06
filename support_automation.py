"""
Microserviço de Automação de Suporte
=====================================

Pipeline completo de processamento de e-mails de suporte com:
- Extração via REGEX
- RAG usando Pinecone
- Deduplicação inteligente
- Resposta automática

Autor: Sistema de Automação
Data: 2026-01-31
"""

import re
import os
import hashlib
import logging
import time
import json
import functools
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Callable, Any
from dataclasses import dataclass, field
from email import message_from_bytes
from email.header import decode_header
import imaplib
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
import html2text

# Clientes oficiais
from openai import OpenAI
from pinecone import Pinecone

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ========================
# RETRY LOGIC COM EXPONENTIAL BACKOFF
# ========================

def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    exceptions: Tuple = (Exception,)
) -> Callable:
    """
    Decorator para retry com exponential backoff.

    Args:
        max_retries: Número máximo de tentativas
        base_delay: Delay inicial em segundos
        max_delay: Delay máximo em segundos
        exponential_base: Base para cálculo exponencial
        exceptions: Tupla de exceções que disparam retry
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e

                    if attempt == max_retries:
                        logger.error(f"Falha após {max_retries + 1} tentativas: {func.__name__}")
                        raise

                    delay = min(base_delay * (exponential_base ** attempt), max_delay)
                    logger.warning(
                        f"Tentativa {attempt + 1}/{max_retries + 1} falhou para {func.__name__}: {e}. "
                        f"Aguardando {delay:.1f}s antes de retry..."
                    )
                    time.sleep(delay)

            raise last_exception
        return wrapper
    return decorator


# ========================
# CACHE DE EMBEDDINGS
# ========================

class EmbeddingCache:
    """Cache local para embeddings com TTL configurável"""

    def __init__(self, cache_dir: str = ".cache/embeddings", ttl_hours: int = 48):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = timedelta(hours=ttl_hours)
        self._memory_cache: Dict[str, Tuple[List[float], datetime]] = {}

    def _get_cache_key(self, text: str) -> str:
        """Gera chave de cache baseada no hash do texto"""
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    def _get_cache_file(self, key: str) -> Path:
        """Retorna o caminho do arquivo de cache"""
        return self.cache_dir / f"{key}.json"

    def get(self, text: str) -> Optional[List[float]]:
        """
        Recupera embedding do cache se existir e não estiver expirado.

        Args:
            text: Texto original

        Returns:
            Embedding ou None se não encontrado/expirado
        """
        key = self._get_cache_key(text)

        # Verificar cache em memória primeiro
        if key in self._memory_cache:
            embedding, timestamp = self._memory_cache[key]
            if datetime.now() - timestamp < self.ttl:
                logger.debug(f"Cache hit (memória) para embedding: {key[:8]}...")
                return embedding
            else:
                del self._memory_cache[key]

        # Verificar cache em disco
        cache_file = self._get_cache_file(key)
        if cache_file.exists():
            try:
                with open(cache_file, 'r') as f:
                    data = json.load(f)

                timestamp = datetime.fromisoformat(data['timestamp'])
                if datetime.now() - timestamp < self.ttl:
                    embedding = data['embedding']
                    # Atualizar cache em memória
                    self._memory_cache[key] = (embedding, timestamp)
                    logger.debug(f"Cache hit (disco) para embedding: {key[:8]}...")
                    return embedding
                else:
                    # Cache expirado, remover arquivo
                    cache_file.unlink()
            except (json.JSONDecodeError, KeyError, ValueError) as e:
                logger.warning(f"Erro ao ler cache: {e}")
                cache_file.unlink(missing_ok=True)

        return None

    def set(self, text: str, embedding: List[float]) -> None:
        """
        Armazena embedding no cache.

        Args:
            text: Texto original
            embedding: Vetor de embedding
        """
        key = self._get_cache_key(text)
        timestamp = datetime.now()

        # Salvar em memória
        self._memory_cache[key] = (embedding, timestamp)

        # Salvar em disco
        cache_file = self._get_cache_file(key)
        try:
            with open(cache_file, 'w') as f:
                json.dump({
                    'embedding': embedding,
                    'timestamp': timestamp.isoformat()
                }, f)
            logger.debug(f"Embedding salvo no cache: {key[:8]}...")
        except IOError as e:
            logger.warning(f"Erro ao salvar cache em disco: {e}")

    def clear_expired(self) -> int:
        """
        Remove entradas expiradas do cache.

        Returns:
            Número de entradas removidas
        """
        removed = 0

        # Limpar memória
        expired_keys = [
            key for key, (_, timestamp) in self._memory_cache.items()
            if datetime.now() - timestamp >= self.ttl
        ]
        for key in expired_keys:
            del self._memory_cache[key]
            removed += 1

        # Limpar disco
        for cache_file in self.cache_dir.glob("*.json"):
            try:
                with open(cache_file, 'r') as f:
                    data = json.load(f)
                timestamp = datetime.fromisoformat(data['timestamp'])
                if datetime.now() - timestamp >= self.ttl:
                    cache_file.unlink()
                    removed += 1
            except (json.JSONDecodeError, KeyError, ValueError, IOError):
                cache_file.unlink(missing_ok=True)
                removed += 1

        if removed > 0:
            logger.info(f"Cache: {removed} entradas expiradas removidas")

        return removed


# ========================
# MÉTRICAS PROMETHEUS
# ========================

class Metrics:
    """Coletor de métricas para monitoramento"""

    def __init__(self, metrics_file: str = ".metrics/support_automation.json"):
        self.metrics_file = Path(metrics_file)
        self.metrics_file.parent.mkdir(parents=True, exist_ok=True)
        self._metrics = self._load_metrics()

    def _load_metrics(self) -> Dict:
        """Carrega métricas existentes ou inicializa"""
        if self.metrics_file.exists():
            try:
                with open(self.metrics_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass

        return {
            'emails_processed_total': 0,
            'emails_success_total': 0,
            'emails_failed_total': 0,
            'documents_indexed_total': 0,
            'replies_sent_total': 0,
            'cache_hits_total': 0,
            'cache_misses_total': 0,
            'api_calls_openai_total': 0,
            'api_calls_pinecone_total': 0,
            'api_retries_total': 0,
            'processing_time_seconds': [],
            'last_run': None,
            'last_error': None
        }

    def _save_metrics(self) -> None:
        """Persiste métricas em disco"""
        try:
            with open(self.metrics_file, 'w') as f:
                json.dump(self._metrics, f, indent=2, default=str)
        except IOError as e:
            logger.warning(f"Erro ao salvar métricas: {e}")

    def increment(self, metric: str, value: int = 1) -> None:
        """Incrementa um contador"""
        if metric in self._metrics:
            self._metrics[metric] += value
            self._save_metrics()

    def record_time(self, seconds: float) -> None:
        """Registra tempo de processamento"""
        # Manter apenas últimos 100 registros
        self._metrics['processing_time_seconds'].append(seconds)
        self._metrics['processing_time_seconds'] = self._metrics['processing_time_seconds'][-100:]
        self._save_metrics()

    def set_last_run(self) -> None:
        """Registra timestamp da última execução"""
        self._metrics['last_run'] = datetime.now().isoformat()
        self._save_metrics()

    def set_last_error(self, error: str) -> None:
        """Registra último erro"""
        self._metrics['last_error'] = {
            'message': error,
            'timestamp': datetime.now().isoformat()
        }
        self._save_metrics()

    def get_summary(self) -> Dict:
        """Retorna resumo das métricas"""
        times = self._metrics['processing_time_seconds']
        avg_time = sum(times) / len(times) if times else 0

        return {
            **self._metrics,
            'avg_processing_time_seconds': round(avg_time, 3),
            'success_rate': (
                self._metrics['emails_success_total'] / self._metrics['emails_processed_total']
                if self._metrics['emails_processed_total'] > 0 else 0
            )
        }

    def export_prometheus(self) -> str:
        """Exporta métricas no formato Prometheus"""
        lines = [
            "# HELP support_automation_emails_processed_total Total de emails processados",
            "# TYPE support_automation_emails_processed_total counter",
            f"support_automation_emails_processed_total {self._metrics['emails_processed_total']}",
            "",
            "# HELP support_automation_emails_success_total Total de emails processados com sucesso",
            "# TYPE support_automation_emails_success_total counter",
            f"support_automation_emails_success_total {self._metrics['emails_success_total']}",
            "",
            "# HELP support_automation_emails_failed_total Total de emails que falharam",
            "# TYPE support_automation_emails_failed_total counter",
            f"support_automation_emails_failed_total {self._metrics['emails_failed_total']}",
            "",
            "# HELP support_automation_documents_indexed_total Total de documentos indexados",
            "# TYPE support_automation_documents_indexed_total counter",
            f"support_automation_documents_indexed_total {self._metrics['documents_indexed_total']}",
            "",
            "# HELP support_automation_cache_hits_total Total de cache hits",
            "# TYPE support_automation_cache_hits_total counter",
            f"support_automation_cache_hits_total {self._metrics['cache_hits_total']}",
            "",
            "# HELP support_automation_api_calls_total Total de chamadas a APIs externas",
            "# TYPE support_automation_api_calls_total counter",
            f'support_automation_api_calls_total{{service="openai"}} {self._metrics["api_calls_openai_total"]}',
            f'support_automation_api_calls_total{{service="pinecone"}} {self._metrics["api_calls_pinecone_total"]}',
        ]
        return "\n".join(lines)


# Instâncias globais (inicializadas sob demanda)
_metrics: Optional['Metrics'] = None
_embedding_cache: Optional['EmbeddingCache'] = None


def get_metrics() -> Metrics:
    """Retorna instância singleton de métricas"""
    global _metrics
    if _metrics is None:
        _metrics = Metrics()
    return _metrics


def get_embedding_cache() -> EmbeddingCache:
    """Retorna instância singleton do cache"""
    global _embedding_cache
    if _embedding_cache is None:
        _embedding_cache = EmbeddingCache()
    return _embedding_cache


# ========================
# DATACLASSES
# ========================

@dataclass
class EmailData:
    """Estrutura para armazenar dados do e-mail"""
    message_id: str
    sender: str
    subject: str
    body: str
    raw_body: str
    uid: Optional[bytes] = None  # UID do email no servidor IMAP (para mark_as_read)


@dataclass
class ExtractedFields:
    """Campos extraídos via REGEX"""
    problema: Optional[str]
    solucao: Optional[str]
    categoria: Optional[str]
    autor: Optional[str]
    
    def is_valid(self) -> bool:
        """Verifica se os campos obrigatórios estão preenchidos"""
        return bool(self.problema and self.solucao)


@dataclass
class PineconeMatch:
    """Resultado de busca no Pinecone"""
    id: str
    score: float
    metadata: Dict


# ========================
# CONFIGURAÇÃO
# ========================

class Config:
    """Centraliza todas as configurações via variáveis de ambiente"""

    # OpenAI
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4")
    OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

    # Pinecone
    PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
    PINECONE_INDEX = os.getenv("PINECONE_INDEX", "support-kb")

    # Email IMAP
    EMAIL_HOST = os.getenv("EMAIL_HOST", "imap.gmail.com")
    EMAIL_PORT = int(os.getenv("EMAIL_PORT", "993"))
    EMAIL_USER = os.getenv("EMAIL_USER")
    EMAIL_PASS = os.getenv("EMAIL_PASS")
    EMAIL_FOLDER = os.getenv("EMAIL_FOLDER", "INBOX")

    # Email SMTP
    SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))

    # Configurações de processamento
    SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.75"))
    TOP_K_RESULTS = int(os.getenv("TOP_K_RESULTS", "5"))

    # Configurações de retry
    MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
    RETRY_BASE_DELAY = float(os.getenv("RETRY_BASE_DELAY", "1.0"))

    # Configurações de cache
    CACHE_ENABLED = os.getenv("CACHE_ENABLED", "true").lower() == "true"
    CACHE_TTL_HOURS = int(os.getenv("CACHE_TTL_HOURS", "48"))

    # Configurações de métricas
    METRICS_ENABLED = os.getenv("METRICS_ENABLED", "true").lower() == "true"

    # Domínios de email válidos (opcional - lista separada por vírgula)
    ALLOWED_EMAIL_DOMAINS = os.getenv("ALLOWED_EMAIL_DOMAINS", "")

    @classmethod
    def validate(cls) -> List[str]:
        """
        Valida configurações obrigatórias e valores válidos.

        Returns:
            Lista de warnings (não-críticos)

        Raises:
            ValueError: Se configurações obrigatórias estiverem faltando ou inválidas
        """
        errors = []
        warnings = []

        # Verificar configurações obrigatórias
        required = [
            ("OPENAI_API_KEY", "Chave da API OpenAI"),
            ("PINECONE_API_KEY", "Chave da API Pinecone"),
            ("EMAIL_USER", "Usuário de email"),
            ("EMAIL_PASS", "Senha de email")
        ]

        for key, description in required:
            value = getattr(cls, key)
            if not value:
                errors.append(f"{key} ({description}) não configurado")
            elif key.endswith("_API_KEY") and value.startswith("sk-XXXX"):
                errors.append(f"{key} contém valor placeholder. Configure com sua chave real.")

        # Validar valores numéricos
        if not 0.0 <= cls.SIMILARITY_THRESHOLD <= 1.0:
            errors.append(f"SIMILARITY_THRESHOLD deve estar entre 0.0 e 1.0 (atual: {cls.SIMILARITY_THRESHOLD})")

        if cls.TOP_K_RESULTS < 1 or cls.TOP_K_RESULTS > 100:
            errors.append(f"TOP_K_RESULTS deve estar entre 1 e 100 (atual: {cls.TOP_K_RESULTS})")

        if cls.EMAIL_PORT not in [993, 143]:
            warnings.append(f"EMAIL_PORT={cls.EMAIL_PORT} não é porta IMAP padrão (993 ou 143)")

        if cls.SMTP_PORT not in [587, 465, 25]:
            warnings.append(f"SMTP_PORT={cls.SMTP_PORT} não é porta SMTP padrão (587, 465 ou 25)")

        if cls.MAX_RETRIES < 0 or cls.MAX_RETRIES > 10:
            warnings.append(f"MAX_RETRIES={cls.MAX_RETRIES} fora do intervalo recomendado (0-10)")

        if cls.CACHE_TTL_HOURS < 1 or cls.CACHE_TTL_HOURS > 168:
            warnings.append(f"CACHE_TTL_HOURS={cls.CACHE_TTL_HOURS} fora do intervalo recomendado (1-168)")

        # Validar formato de domínios de email
        if cls.ALLOWED_EMAIL_DOMAINS:
            domains = [d.strip() for d in cls.ALLOWED_EMAIL_DOMAINS.split(",")]
            for domain in domains:
                if domain and not re.match(r'^[a-zA-Z0-9][a-zA-Z0-9\-\.]*\.[a-zA-Z]{2,}$', domain):
                    warnings.append(f"Domínio de email possivelmente inválido: {domain}")

        # Log warnings
        for warning in warnings:
            logger.warning(f"Configuração: {warning}")

        # Lançar exceção se houver erros
        if errors:
            raise ValueError(f"Erros de configuração:\n - " + "\n - ".join(errors))

        return warnings

    @classmethod
    def is_email_allowed(cls, email: str) -> bool:
        """
        Verifica se o email está em um domínio permitido.

        Args:
            email: Endereço de email

        Returns:
            True se permitido, False caso contrário
        """
        if not cls.ALLOWED_EMAIL_DOMAINS:
            return True

        allowed = [d.strip().lower() for d in cls.ALLOWED_EMAIL_DOMAINS.split(",") if d.strip()]
        if not allowed:
            return True

        try:
            domain = email.split("@")[1].lower()
            return domain in allowed
        except IndexError:
            return False


# ========================
# ETAPA 1 — COLETA DE E-MAIL
# ========================

class EmailFetcher:
    """Responsável por conectar e buscar e-mails via IMAP"""
    
    def __init__(self):
        self.host = Config.EMAIL_HOST
        self.port = Config.EMAIL_PORT
        self.user = Config.EMAIL_USER
        self.password = Config.EMAIL_PASS
        self.folder = Config.EMAIL_FOLDER
        self.connection: Optional[imaplib.IMAP4_SSL] = None
    
    def connect(self):
        """Estabelece conexão IMAP"""
        try:
            self.connection = imaplib.IMAP4_SSL(self.host, self.port)
            self.connection.login(self.user, self.password)
            self.connection.select(self.folder)
            logger.info(f"Conectado ao servidor IMAP: {self.host}")
        except Exception as e:
            logger.error(f"Erro ao conectar IMAP: {e}")
            raise
    
    def fetch_unread_emails(self) -> List[EmailData]:
        """Busca e-mails não lidos"""
        if not self.connection:
            self.connect()
        
        emails = []
        
        try:
            # Buscar e-mails não lidos
            status, messages = self.connection.search(None, 'UNSEEN')
            
            if status != 'OK':
                logger.warning("Nenhum e-mail não lido encontrado")
                return emails
            
            email_ids = messages[0].split()
            logger.info(f"Encontrados {len(email_ids)} e-mails não lidos")
            
            for email_id in email_ids:
                try:
                    email_data = self._fetch_email(email_id)
                    if email_data:
                        # Guardar o UID para poder marcar como lido depois
                        email_data.uid = email_id
                        emails.append(email_data)
                except Exception as e:
                    logger.error(f"Erro ao processar e-mail {email_id}: {e}")
                    continue
            
        except Exception as e:
            logger.error(f"Erro ao buscar e-mails: {e}")
        
        return emails
    
    def _fetch_email(self, email_id: bytes) -> Optional[EmailData]:
        """Busca um e-mail específico e extrai seus dados"""
        try:
            status, msg_data = self.connection.fetch(email_id, '(RFC822)')
            
            if status != 'OK':
                return None
            
            email_body = msg_data[0][1]
            email_message = message_from_bytes(email_body)
            
            # Extrair campos
            message_id = email_message.get('Message-ID', f'no-id-{email_id.decode()}')
            sender = self._decode_header(email_message.get('From', ''))
            subject = self._decode_header(email_message.get('Subject', ''))
            
            # Extrair corpo
            body = self._extract_body(email_message)
            
            return EmailData(
                message_id=message_id,
                sender=sender,
                subject=subject,
                body=body,
                raw_body=body
            )
            
        except Exception as e:
            logger.error(f"Erro ao extrair dados do e-mail: {e}")
            return None
    
    def _decode_header(self, header: str) -> str:
        """Decodifica header de e-mail"""
        decoded_parts = decode_header(header)
        result = []
        for content, encoding in decoded_parts:
            if isinstance(content, bytes):
                result.append(content.decode(encoding or 'utf-8', errors='ignore'))
            else:
                result.append(content)
        return ''.join(result)
    
    def _extract_body(self, email_message) -> str:
        """Extrai o corpo do e-mail em texto puro"""
        body = ""
        
        if email_message.is_multipart():
            for part in email_message.walk():
                content_type = part.get_content_type()
                disposition = str(part.get('Content-Disposition', ''))
                
                # Ignora anexos
                if 'attachment' in disposition:
                    continue
                
                if content_type == 'text/plain':
                    charset = part.get_content_charset() or 'utf-8'
                    body = part.get_payload(decode=True).decode(charset, errors='ignore')
                    break
                elif content_type == 'text/html' and not body:
                    charset = part.get_content_charset() or 'utf-8'
                    html_content = part.get_payload(decode=True).decode(charset, errors='ignore')
                    body = html2text.html2text(html_content)
        else:
            charset = email_message.get_content_charset() or 'utf-8'
            content = email_message.get_payload(decode=True).decode(charset, errors='ignore')
            
            if email_message.get_content_type() == 'text/html':
                body = html2text.html2text(content)
            else:
                body = content
        
        return body
    
    def mark_as_read(self, email_uid: bytes) -> bool:
        """
        Marca e-mail como lido no servidor IMAP.

        Args:
            email_uid: UID do email (bytes)

        Returns:
            True se marcado com sucesso, False caso contrário
        """
        if not self.connection:
            logger.error("Conexão IMAP não estabelecida")
            return False

        try:
            # Adicionar flag \Seen para marcar como lido
            status, _ = self.connection.store(email_uid, '+FLAGS', '\\Seen')

            if status == 'OK':
                logger.info(f"E-mail {email_uid.decode()} marcado como lido")
                return True
            else:
                logger.warning(f"Falha ao marcar e-mail {email_uid.decode()} como lido: status={status}")
                return False

        except imaplib.IMAP4.error as e:
            logger.error(f"Erro IMAP ao marcar e-mail como lido: {e}")
            return False
        except Exception as e:
            logger.error(f"Erro inesperado ao marcar e-mail como lido: {e}")
            return False

    def mark_as_unread(self, email_uid: bytes) -> bool:
        """
        Marca e-mail como não lido no servidor IMAP.

        Args:
            email_uid: UID do email (bytes)

        Returns:
            True se marcado com sucesso, False caso contrário
        """
        if not self.connection:
            logger.error("Conexão IMAP não estabelecida")
            return False

        try:
            # Remover flag \Seen para marcar como não lido
            status, _ = self.connection.store(email_uid, '-FLAGS', '\\Seen')

            if status == 'OK':
                logger.info(f"E-mail {email_uid.decode()} marcado como não lido")
                return True
            else:
                logger.warning(f"Falha ao marcar e-mail {email_uid.decode()} como não lido: status={status}")
                return False

        except imaplib.IMAP4.error as e:
            logger.error(f"Erro IMAP ao marcar e-mail como não lido: {e}")
            return False
        except Exception as e:
            logger.error(f"Erro inesperado ao marcar e-mail como não lido: {e}")
            return False

    def disconnect(self):
        """Fecha conexão IMAP de forma segura"""
        if self.connection:
            try:
                self.connection.close()
                self.connection.logout()
                logger.info("Desconectado do servidor IMAP")
            except imaplib.IMAP4.error as e:
                logger.warning(f"Erro IMAP ao desconectar (não crítico): {e}")
            except OSError as e:
                logger.warning(f"Erro de conexão ao desconectar (não crítico): {e}")
            except Exception as e:
                logger.warning(f"Erro inesperado ao desconectar (não crítico): {e}")
            finally:
                self.connection = None


# ========================
# ETAPA 2 — LIMPEZA DO TEXTO
# ========================

class TextCleaner:
    """Responsável pela limpeza e normalização de texto"""
    
    @staticmethod
    def clean(text: str) -> str:
        """
        Limpa o texto preservando quebras de linha mas
        normalizando espaços e removendo HTML residual
        """
        if not text:
            return ""
        
        # Remover HTML residual
        text = re.sub(r'<[^>]+>', '', text)
        
        # Normalizar quebras de linha
        text = re.sub(r'\r\n', '\n', text)
        text = re.sub(r'\r', '\n', text)
        
        # Reduzir múltiplas quebras de linha
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        # Reduzir múltiplos espaços (mas não quebras de linha)
        text = re.sub(r'[ \t]+', ' ', text)
        
        # Remover espaços no início e fim de cada linha
        lines = [line.strip() for line in text.split('\n')]
        text = '\n'.join(lines)
        
        return text.strip()


# ========================
# ETAPA 3 — EXTRAÇÃO VIA REGEX
# ========================

class RegexExtractor:
    """Extrai campos estruturados usando REGEX com delimitadores $"""
    
    @staticmethod
    def extract_field(tag: str, text: str) -> Optional[str]:
        """
        Extrai conteúdo entre $tag$ e $/tag$
        
        Args:
            tag: nome do campo (ex: 'problema', 'solucao')
            text: texto completo do e-mail
        
        Returns:
            Conteúdo extraído ou None se não encontrado
        """
        pattern = rf"\${re.escape(tag)}\$(.*?)\$/{re.escape(tag)}\$"
        match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        
        if match:
            content = match.group(1).strip()
            return content if content else None
        
        return None
    
    @classmethod
    def extract_all_fields(cls, text: str) -> ExtractedFields:
        """
        Extrai todos os campos do padrão de e-mail
        
        Args:
            text: corpo do e-mail limpo
        
        Returns:
            ExtractedFields com todos os campos
        """
        return ExtractedFields(
            problema=cls.extract_field('problema', text),
            solucao=cls.extract_field('solucao', text),
            categoria=cls.extract_field('categoria', text),
            autor=cls.extract_field('autor', text)
        )


# ========================
# ETAPA 4 — MONTAGEM DO TEXTO FINAL
# ========================

class TextBuilder:
    """Constrói o texto final para indexação e embedding"""
    
    @staticmethod
    def build_final_text(fields: ExtractedFields) -> str:
        """
        Monta o texto no formato padronizado:
        
        Problema:
        <problema>
        
        Solução:
        <solucao>
        """
        if not fields.is_valid():
            raise ValueError("Campos obrigatórios (problema e solução) não encontrados")
        
        return f"""Problema:
{fields.problema}

Solução:
{fields.solucao}"""


# ========================
# ETAPA 5 — EMBEDDINGS
# ========================

class EmbeddingGenerator:
    """Gera embeddings usando OpenAI com cache e retry"""

    def __init__(self):
        self.client = OpenAI(api_key=Config.OPENAI_API_KEY)
        self.model = Config.OPENAI_EMBEDDING_MODEL
        self.cache = get_embedding_cache() if Config.CACHE_ENABLED else None
        self.metrics = get_metrics() if Config.METRICS_ENABLED else None

    def generate(self, text: str) -> List[float]:
        """
        Gera embedding para o texto fornecido (com cache e retry).

        Args:
            text: texto para gerar embedding

        Returns:
            Lista de floats representando o vetor
        """
        # Verificar cache primeiro
        if self.cache:
            cached = self.cache.get(text)
            if cached:
                logger.info(f"Embedding recuperado do cache ({len(cached)} dimensões)")
                if self.metrics:
                    self.metrics.increment('cache_hits_total')
                return cached
            if self.metrics:
                self.metrics.increment('cache_misses_total')

        # Gerar novo embedding com retry
        embedding = self._generate_with_retry(text)

        # Salvar no cache
        if self.cache and embedding:
            self.cache.set(text, embedding)

        return embedding

    @retry_with_backoff(
        max_retries=Config.MAX_RETRIES,
        base_delay=Config.RETRY_BASE_DELAY,
        exceptions=(Exception,)
    )
    def _generate_with_retry(self, text: str) -> List[float]:
        """Chamada à API com retry automático"""
        try:
            if self.metrics:
                self.metrics.increment('api_calls_openai_total')

            response = self.client.embeddings.create(
                input=text,
                model=self.model
            )

            embedding = response.data[0].embedding
            logger.info(f"Embedding gerado com {len(embedding)} dimensões")
            return embedding

        except Exception as e:
            if self.metrics:
                self.metrics.increment('api_retries_total')
            logger.error(f"Erro ao gerar embedding: {e}")
            raise


# ========================
# ETAPA 6 e 7 — PINECONE
# ========================

class KnowledgeBase:
    """Gerencia indexação e consulta no Pinecone com retry"""

    def __init__(self):
        self.pc = Pinecone(api_key=Config.PINECONE_API_KEY)
        self.index = self.pc.Index(Config.PINECONE_INDEX)
        self.threshold = Config.SIMILARITY_THRESHOLD
        self.top_k = Config.TOP_K_RESULTS
        self.metrics = get_metrics() if Config.METRICS_ENABLED else None

    def query(self, embedding: List[float]) -> List[PineconeMatch]:
        """
        Consulta documentos similares no Pinecone (com retry).

        Args:
            embedding: vetor de embedding

        Returns:
            Lista de matches ordenados por score
        """
        return self._query_with_retry(embedding)

    @retry_with_backoff(
        max_retries=Config.MAX_RETRIES,
        base_delay=Config.RETRY_BASE_DELAY,
        exceptions=(Exception,)
    )
    def _query_with_retry(self, embedding: List[float]) -> List[PineconeMatch]:
        """Consulta com retry automático"""
        try:
            if self.metrics:
                self.metrics.increment('api_calls_pinecone_total')

            results = self.index.query(
                vector=embedding,
                top_k=self.top_k,
                include_metadata=True
            )

            matches = [
                PineconeMatch(
                    id=match['id'],
                    score=match['score'],
                    metadata=match.get('metadata', {})
                )
                for match in results.get('matches', [])
            ]

            logger.info(f"Encontrados {len(matches)} resultados no Pinecone")
            return matches

        except Exception as e:
            if self.metrics:
                self.metrics.increment('api_retries_total')
            logger.error(f"Erro ao consultar Pinecone: {e}")
            raise
    
    def should_index(self, matches: List[PineconeMatch]) -> Tuple[bool, Optional[PineconeMatch]]:
        """
        Decide se deve indexar com base no score de similaridade
        
        Args:
            matches: resultados da consulta
        
        Returns:
            (deve_indexar, melhor_match)
        """
        if not matches:
            logger.info("Nenhum resultado encontrado - deve indexar")
            return True, None
        
        best_match = matches[0]
        
        if best_match.score >= self.threshold:
            logger.info(f"Solução similar encontrada (score: {best_match.score:.3f}) - NÃO indexar")
            return False, best_match
        else:
            logger.info(f"Melhor score {best_match.score:.3f} abaixo do threshold - deve indexar")
            return True, None
    
    def index_document(
        self,
        text: str,
        embedding: List[float],
        fields: ExtractedFields
    ) -> str:
        """
        Indexa novo documento no Pinecone (com retry).

        Args:
            text: texto final formatado
            embedding: vetor de embedding
            fields: campos extraídos

        Returns:
            ID do documento indexado
        """
        # Gerar hash determinístico do conteúdo
        doc_id = self._generate_hash(text)

        # Preparar metadata
        metadata = {
            'autor': fields.autor or 'desconhecido',
            'categoria': fields.categoria or 'outro',
            'origem': 'email_suporte',
            'data_ingestao': datetime.now().isoformat(),
            'hash_conteudo': doc_id,
            'texto': text[:1000]  # Primeiros 1000 chars para referência
        }

        self._index_with_retry(doc_id, embedding, metadata)

        if self.metrics:
            self.metrics.increment('documents_indexed_total')

        return doc_id

    @retry_with_backoff(
        max_retries=Config.MAX_RETRIES,
        base_delay=Config.RETRY_BASE_DELAY,
        exceptions=(Exception,)
    )
    def _index_with_retry(self, doc_id: str, embedding: List[float], metadata: Dict) -> None:
        """Indexação com retry automático"""
        try:
            if self.metrics:
                self.metrics.increment('api_calls_pinecone_total')

            self.index.upsert(
                vectors=[
                    {
                        'id': doc_id,
                        'values': embedding,
                        'metadata': metadata
                    }
                ]
            )

            logger.info(f"Documento indexado com ID: {doc_id}")

        except Exception as e:
            if self.metrics:
                self.metrics.increment('api_retries_total')
            logger.error(f"Erro ao indexar documento: {e}")
            raise
    
    @staticmethod
    def _generate_hash(text: str) -> str:
        """Gera hash SHA256 do conteúdo"""
        return hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]


# ========================
# ETAPA 8 — GERAÇÃO DE RESPOSTA
# ========================

class ReplyGenerator:
    """Gera respostas usando LLM com retry"""

    def __init__(self):
        self.client = OpenAI(api_key=Config.OPENAI_API_KEY)
        self.model = Config.OPENAI_CHAT_MODEL
        self.metrics = get_metrics() if Config.METRICS_ENABLED else None

    def generate_reply(
        self,
        problema: str,
        match: Optional[PineconeMatch] = None
    ) -> str:
        """
        Gera resposta baseada no contexto do Pinecone (com retry).

        Args:
            problema: descrição do problema do usuário
            match: melhor match encontrado (se houver)

        Returns:
            Texto da resposta
        """
        if match:
            # Há solução similar na base de conhecimento
            solucao = match.metadata.get('texto', '')
            prompt = f"""Você é um assistente de suporte técnico corporativo.

Um usuário relatou o seguinte problema:
{problema}

Encontramos uma solução similar em nossa base de conhecimento:
{solucao}

Escreva uma resposta curta, objetiva e profissional, adaptando a solução encontrada para o problema relatado.
Use tom corporativo mas amigável. Seja direto."""

        else:
            # Não há solução - pedir mais informações
            prompt = f"""Você é um assistente de suporte técnico corporativo.

Um usuário relatou o seguinte problema:
{problema}

Não encontramos uma solução exata em nossa base de conhecimento.

Escreva uma resposta curta e profissional:
1. Reconheça o problema
2. Peça informações adicionais específicas que ajudem a diagnosticar
3. Use tom corporativo mas amigável
4. Seja objetivo"""

        return self._generate_with_retry(prompt)

    @retry_with_backoff(
        max_retries=Config.MAX_RETRIES,
        base_delay=Config.RETRY_BASE_DELAY,
        exceptions=(Exception,)
    )
    def _generate_with_retry(self, prompt: str) -> str:
        """Geração de resposta com retry automático"""
        try:
            if self.metrics:
                self.metrics.increment('api_calls_openai_total')

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "Você é um assistente de suporte técnico profissional."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=300
            )

            reply = response.choices[0].message.content.strip()
            logger.info("Resposta gerada com sucesso")
            return reply

        except Exception as e:
            if self.metrics:
                self.metrics.increment('api_retries_total')
            logger.error(f"Erro ao gerar resposta: {e}")
            raise


# ========================
# ETAPA 9 — ENVIO DE E-MAIL
# ========================

class EmailSender:
    """Responsável por enviar respostas via SMTP"""
    
    def __init__(self):
        self.host = Config.SMTP_HOST
        self.port = Config.SMTP_PORT
        self.user = Config.EMAIL_USER
        self.password = Config.EMAIL_PASS
    
    def send_reply(
        self,
        to: str,
        subject: str,
        body: str,
        in_reply_to: Optional[str] = None
    ):
        """
        Envia resposta de e-mail
        
        Args:
            to: destinatário
            subject: assunto
            body: corpo da mensagem
            in_reply_to: ID da mensagem original (para threading)
        """
        try:
            # Criar mensagem
            msg = MIMEMultipart()
            msg['From'] = self.user
            msg['To'] = to
            msg['Subject'] = f"Re: {subject}" if not subject.startswith('Re:') else subject
            
            if in_reply_to:
                msg['In-Reply-To'] = in_reply_to
                msg['References'] = in_reply_to
            
            msg.attach(MIMEText(body, 'plain', 'utf-8'))
            
            # Conectar e enviar
            with smtplib.SMTP(self.host, self.port) as server:
                server.starttls()
                server.login(self.user, self.password)
                server.send_message(msg)
            
            logger.info(f"E-mail enviado para {to}")
            
        except Exception as e:
            logger.error(f"Erro ao enviar e-mail: {e}")
            raise


# ========================
# ORCHESTRATOR — PIPELINE COMPLETO
# ========================

class SupportAutomationPipeline:
    """Orquestra todo o pipeline de automação com métricas"""

    def __init__(self):
        Config.validate()

        self.email_fetcher = EmailFetcher()
        self.text_cleaner = TextCleaner()
        self.extractor = RegexExtractor()
        self.text_builder = TextBuilder()
        self.embedding_generator = EmbeddingGenerator()
        self.knowledge_base = KnowledgeBase()
        self.reply_generator = ReplyGenerator()
        self.email_sender = EmailSender()
        self.metrics = get_metrics() if Config.METRICS_ENABLED else None
    
    def process_email(self, email_data: EmailData) -> Dict:
        """
        Processa um único e-mail através de todo o pipeline.

        Returns:
            Dicionário com resultado do processamento
        """
        start_time = time.time()

        result = {
            'message_id': email_data.message_id,
            'sender': email_data.sender,
            'success': False,
            'error': None,
            'indexed': False,
            'reply_sent': False
        }

        try:
            logger.info(f"Processando e-mail de {email_data.sender}")

            # Verificar se o domínio do remetente é permitido
            if not Config.is_email_allowed(email_data.sender):
                logger.warning(f"Domínio de email não permitido: {email_data.sender}")
                result['error'] = 'domain_not_allowed'
                return result

            # ETAPA 2: Limpeza
            clean_body = self.text_cleaner.clean(email_data.body)
            logger.info("Texto limpo")

            # ETAPA 3: Extração via REGEX
            fields = self.extractor.extract_all_fields(clean_body)

            if not fields.is_valid():
                logger.warning("Campos obrigatórios não encontrados")
                result['error'] = 'missing_required_fields'

                # Enviar e-mail solicitando correção
                self._send_format_correction_email(email_data)
                result['reply_sent'] = True
                return result

            logger.info(f"Campos extraídos - Categoria: {fields.categoria}, Autor: {fields.autor}")

            # ETAPA 4: Montagem do texto final
            final_text = self.text_builder.build_final_text(fields)
            logger.info("Texto final montado")

            # ETAPA 5: Geração de embedding
            embedding = self.embedding_generator.generate(final_text)

            # ETAPA 6: Consulta ao Pinecone
            matches = self.knowledge_base.query(embedding)
            should_index, best_match = self.knowledge_base.should_index(matches)

            # ETAPA 7: Indexação (se necessário)
            if should_index:
                doc_id = self.knowledge_base.index_document(
                    text=final_text,
                    embedding=embedding,
                    fields=fields
                )
                result['indexed'] = True
                result['doc_id'] = doc_id
                logger.info(f"Documento indexado: {doc_id}")

            # ETAPA 8: Geração de resposta
            reply = self.reply_generator.generate_reply(
                problema=fields.problema,
                match=best_match
            )

            # ETAPA 9: Envio de resposta (opcional - configurável)
            if os.getenv('AUTO_REPLY_ENABLED', 'false').lower() == 'true':
                self.email_sender.send_reply(
                    to=email_data.sender,
                    subject=email_data.subject,
                    body=reply,
                    in_reply_to=email_data.message_id
                )
                result['reply_sent'] = True

                if self.metrics:
                    self.metrics.increment('replies_sent_total')

            # ETAPA 10: Marcar e-mail como lido
            if email_data.uid:
                self.email_fetcher.mark_as_read(email_data.uid)

            result['success'] = True
            result['reply'] = reply

            if self.metrics:
                self.metrics.increment('emails_success_total')

            logger.info("E-mail processado com sucesso")

        except Exception as e:
            logger.error(f"Erro ao processar e-mail: {e}")
            result['error'] = str(e)

            if self.metrics:
                self.metrics.increment('emails_failed_total')
                self.metrics.set_last_error(str(e))

        finally:
            # Registrar métricas de tempo
            elapsed = time.time() - start_time
            if self.metrics:
                self.metrics.increment('emails_processed_total')
                self.metrics.record_time(elapsed)

            result['processing_time_seconds'] = round(elapsed, 3)

        return result
    
    def _send_format_correction_email(self, email_data: EmailData):
        """Envia e-mail solicitando correção do formato"""
        body = """Olá,

Recebemos seu e-mail mas não conseguimos processar automaticamente devido ao formato incorreto.

Por favor, reenvie seguindo o padrão:

$problema$
Descreva o problema aqui
$/problema$

$solucao$
Descreva a solução aplicada aqui
$/solucao$

$categoria$
VPN | Acesso | Sistema | Impressora | Outro
$/categoria$

$autor$
Seu nome
$/autor$

Atenciosamente,
Sistema de Automação de Suporte"""

        try:
            self.email_sender.send_reply(
                to=email_data.sender,
                subject=email_data.subject,
                body=body,
                in_reply_to=email_data.message_id
            )
        except Exception as e:
            logger.error(f"Erro ao enviar e-mail de correção: {e}")
    
    def run(self) -> List[Dict]:
        """Executa o pipeline completo para todos os e-mails não lidos"""
        logger.info("Iniciando pipeline de automação de suporte")

        if self.metrics:
            self.metrics.set_last_run()

        try:
            # Buscar e-mails
            emails = self.email_fetcher.fetch_unread_emails()
            logger.info(f"Total de e-mails para processar: {len(emails)}")

            results = []
            for email_data in emails:
                result = self.process_email(email_data)
                results.append(result)

            # Estatísticas
            successful = sum(1 for r in results if r['success'])
            indexed = sum(1 for r in results if r.get('indexed', False))
            total_time = sum(r.get('processing_time_seconds', 0) for r in results)

            logger.info(f"""
Pipeline finalizado:
- Total processado: {len(results)}
- Sucesso: {successful}
- Indexados: {indexed}
- Falhas: {len(results) - successful}
- Tempo total: {total_time:.2f}s
""")

            return results

        except Exception as e:
            logger.error(f"Erro no pipeline: {e}")
            if self.metrics:
                self.metrics.set_last_error(str(e))
            raise
        finally:
            self.email_fetcher.disconnect()

    def get_metrics_summary(self) -> Optional[Dict]:
        """Retorna resumo das métricas coletadas"""
        if self.metrics:
            return self.metrics.get_summary()
        return None

    def export_prometheus_metrics(self) -> Optional[str]:
        """Exporta métricas no formato Prometheus"""
        if self.metrics:
            return self.metrics.export_prometheus()
        return None


# ========================
# PONTO DE ENTRADA
# ========================

def main():
    """Função principal para execução como script"""
    try:
        pipeline = SupportAutomationPipeline()
        results = pipeline.run()

        # Log resumo
        print("\n" + "=" * 50)
        print("RESULTADOS DO PROCESSAMENTO")
        print("=" * 50)

        for result in results:
            status = "OK" if result['success'] else "ERRO"
            time_str = f"{result.get('processing_time_seconds', 0):.2f}s"
            error_info = f" - {result.get('error', '')}" if result.get('error') else ""
            print(f"[{status}] {result['sender']} ({time_str}){error_info}")

        # Exibir métricas se habilitadas
        if Config.METRICS_ENABLED:
            metrics_summary = pipeline.get_metrics_summary()
            if metrics_summary:
                print("\n" + "=" * 50)
                print("METRICAS")
                print("=" * 50)
                print(f"Total processados: {metrics_summary['emails_processed_total']}")
                print(f"Taxa de sucesso: {metrics_summary['success_rate']:.1%}")
                print(f"Documentos indexados: {metrics_summary['documents_indexed_total']}")
                print(f"Cache hits: {metrics_summary['cache_hits_total']}")
                print(f"Tempo medio: {metrics_summary['avg_processing_time_seconds']:.3f}s")

    except ValueError as e:
        logger.error(f"Erro de configuracao: {e}")
        print(f"\nERRO DE CONFIGURACAO:\n{e}")
        raise SystemExit(1)
    except Exception as e:
        logger.error(f"Erro fatal: {e}")
        raise


if __name__ == "__main__":
    main()
