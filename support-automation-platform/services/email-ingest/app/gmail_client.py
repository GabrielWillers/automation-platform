"""
Cliente Gmail usando OAuth2.
Responsável por buscar, ler e marcar e-mails.
"""

import base64
import re
from typing import List, Optional, Dict, Any
from datetime import datetime

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from bs4 import BeautifulSoup

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))

from shared.models.email import EmailMessage
from .config import Settings

import logging

logger = logging.getLogger(__name__)


class GmailClient:
    """Cliente para interação com Gmail API."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._service = None

    def _get_service(self):
        """Inicializa e retorna o serviço Gmail."""
        if self._service is None:
            credentials = Credentials(
                token=None,
                refresh_token=self.settings.gmail_refresh_token,
                token_uri="https://oauth2.googleapis.com/token",
                client_id=self.settings.gmail_client_id,
                client_secret=self.settings.gmail_client_secret,
                scopes=[
                    "https://www.googleapis.com/auth/gmail.readonly",
                    "https://www.googleapis.com/auth/gmail.modify",
                    "https://www.googleapis.com/auth/gmail.send"
                ]
            )
            self._service = build("gmail", "v1", credentials=credentials)
        return self._service

    def _get_label_id(self, label_name: str) -> Optional[str]:
        """Busca o ID de um label pelo nome."""
        service = self._get_service()
        results = service.users().labels().list(userId="me").execute()
        labels = results.get("labels", [])

        for label in labels:
            if label["name"].lower() == label_name.lower():
                return label["id"]
        return None

    def _decode_body(self, payload: Dict[str, Any]) -> tuple[str, Optional[str]]:
        """
        Extrai o corpo do e-mail do payload.
        Retorna (texto_plano, html).
        """
        text_body = ""
        html_body = None

        if "parts" in payload:
            for part in payload["parts"]:
                mime_type = part.get("mimeType", "")
                body_data = part.get("body", {}).get("data", "")

                if body_data:
                    decoded = base64.urlsafe_b64decode(body_data).decode("utf-8", errors="ignore")

                    if mime_type == "text/plain":
                        text_body = decoded
                    elif mime_type == "text/html":
                        html_body = decoded

                # Recursão para partes aninhadas
                if "parts" in part:
                    nested_text, nested_html = self._decode_body(part)
                    if nested_text and not text_body:
                        text_body = nested_text
                    if nested_html and not html_body:
                        html_body = nested_html
        else:
            body_data = payload.get("body", {}).get("data", "")
            if body_data:
                decoded = base64.urlsafe_b64decode(body_data).decode("utf-8", errors="ignore")
                mime_type = payload.get("mimeType", "")

                if mime_type == "text/html":
                    html_body = decoded
                    # Extrai texto do HTML
                    soup = BeautifulSoup(decoded, "html.parser")
                    text_body = soup.get_text(separator=" ", strip=True)
                else:
                    text_body = decoded

        # Se só temos HTML, extrai texto
        if not text_body and html_body:
            soup = BeautifulSoup(html_body, "html.parser")
            text_body = soup.get_text(separator=" ", strip=True)

        return text_body, html_body

    def _extract_sender_info(self, from_header: str) -> tuple[str, Optional[str]]:
        """
        Extrai e-mail e nome do header From.
        Ex: "João Silva <joao@email.com>" -> ("joao@email.com", "João Silva")
        """
        # Padrão: "Nome <email>"
        match = re.match(r'^"?([^"<]*)"?\s*<?([^>]+)>?$', from_header.strip())
        if match:
            name = match.group(1).strip()
            email = match.group(2).strip()
            return email, name if name else None
        return from_header.strip(), None

    async def fetch_unread_emails(
        self,
        label_name: Optional[str] = None,
        max_results: Optional[int] = None
    ) -> List[EmailMessage]:
        """
        Busca e-mails não lidos com label específico.

        Args:
            label_name: Nome do label para filtrar (default: config)
            max_results: Máximo de resultados (default: config)

        Returns:
            Lista de EmailMessage
        """
        label_name = label_name or self.settings.gmail_label_to_process
        max_results = max_results or self.settings.gmail_max_results

        logger.info(f"Buscando e-mails não lidos com label: {label_name}")

        service = self._get_service()

        # Busca label ID
        label_id = self._get_label_id(label_name)
        if not label_id:
            logger.warning(f"Label '{label_name}' não encontrado")
            return []

        # Query: não lidos + label específico
        query = f"is:unread label:{label_name}"

        try:
            results = service.users().messages().list(
                userId="me",
                q=query,
                maxResults=max_results
            ).execute()

            messages = results.get("messages", [])
            logger.info(f"Encontrados {len(messages)} e-mails")

            emails = []
            for msg in messages:
                email = await self._get_message_details(msg["id"])
                if email:
                    emails.append(email)

            return emails

        except Exception as e:
            logger.error(f"Erro ao buscar e-mails: {e}")
            raise

    async def _get_message_details(self, message_id: str) -> Optional[EmailMessage]:
        """Busca detalhes de uma mensagem específica."""
        service = self._get_service()

        try:
            message = service.users().messages().get(
                userId="me",
                id=message_id,
                format="full"
            ).execute()

            headers = {h["name"].lower(): h["value"] for h in message["payload"]["headers"]}

            # Extrai informações do remetente
            from_header = headers.get("from", "")
            sender_email, sender_name = self._extract_sender_info(from_header)

            # Extrai corpo
            text_body, html_body = self._decode_body(message["payload"])

            # Monta objeto
            email = EmailMessage(
                message_id=message["id"],
                thread_id=message["threadId"],
                sender=sender_email,
                sender_name=sender_name,
                subject=headers.get("subject", "(Sem assunto)"),
                body=text_body,
                body_html=html_body,
                snippet=message.get("snippet", ""),
                labels=message.get("labelIds", []),
                received_at=datetime.fromtimestamp(int(message["internalDate"]) / 1000)
            )

            logger.debug(f"E-mail processado: {email.message_id} - {email.subject}")
            return email

        except Exception as e:
            logger.error(f"Erro ao buscar detalhes da mensagem {message_id}: {e}")
            return None

    async def mark_as_read(self, message_id: str) -> bool:
        """Marca uma mensagem como lida."""
        service = self._get_service()

        try:
            service.users().messages().modify(
                userId="me",
                id=message_id,
                body={"removeLabelIds": ["UNREAD"]}
            ).execute()
            logger.info(f"Mensagem {message_id} marcada como lida")
            return True
        except Exception as e:
            logger.error(f"Erro ao marcar mensagem como lida: {e}")
            return False

    async def remove_label(self, message_id: str, label_name: str) -> bool:
        """Remove um label de uma mensagem."""
        service = self._get_service()
        label_id = self._get_label_id(label_name)

        if not label_id:
            logger.warning(f"Label '{label_name}' não encontrado")
            return False

        try:
            service.users().messages().modify(
                userId="me",
                id=message_id,
                body={"removeLabelIds": [label_id]}
            ).execute()
            logger.info(f"Label '{label_name}' removido da mensagem {message_id}")
            return True
        except Exception as e:
            logger.error(f"Erro ao remover label: {e}")
            return False
