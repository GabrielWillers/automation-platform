"""
Cliente Gmail para envio de respostas.
"""

import base64
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
import logging

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)


class GmailSender:
    """Cliente para envio de e-mails via Gmail API."""

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        refresh_token: str,
        user_email: str,
        from_name: str = "Suporte Técnico"
    ):
        self.client_id = client_id
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.user_email = user_email
        self.from_name = from_name
        self._service = None

    def _get_service(self):
        """Inicializa e retorna o serviço Gmail."""
        if self._service is None:
            credentials = Credentials(
                token=None,
                refresh_token=self.refresh_token,
                token_uri="https://oauth2.googleapis.com/token",
                client_id=self.client_id,
                client_secret=self.client_secret,
                scopes=[
                    "https://www.googleapis.com/auth/gmail.send",
                    "https://www.googleapis.com/auth/gmail.modify"
                ]
            )
            self._service = build("gmail", "v1", credentials=credentials)
        return self._service

    def _create_message(
        self,
        to: str,
        subject: str,
        body_html: str,
        thread_id: Optional[str] = None,
        in_reply_to: Optional[str] = None,
        references: Optional[str] = None
    ) -> dict:
        """
        Cria mensagem MIME para envio.

        Args:
            to: Destinatário
            subject: Assunto
            body_html: Corpo em HTML
            thread_id: ID da thread para manter conversa
            in_reply_to: Message-ID original para reply
            references: Referencias para threading

        Returns:
            Dicionário com mensagem codificada
        """
        message = MIMEMultipart("alternative")

        # Headers básicos
        message["to"] = to
        message["from"] = f"{self.from_name} <{self.user_email}>"
        message["subject"] = subject

        # Headers de threading
        if in_reply_to:
            message["In-Reply-To"] = in_reply_to
        if references:
            message["References"] = references

        # Corpo HTML
        html_part = MIMEText(body_html, "html", "utf-8")
        message.attach(html_part)

        # Codifica
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")

        result = {"raw": raw}
        if thread_id:
            result["threadId"] = thread_id

        return result

    async def send_reply(
        self,
        to: str,
        subject: str,
        body_html: str,
        thread_id: str,
        in_reply_to: Optional[str] = None
    ) -> dict:
        """
        Envia resposta mantendo a thread.

        Args:
            to: Destinatário
            subject: Assunto (geralmente "Re: ...")
            body_html: Corpo em HTML
            thread_id: ID da thread para manter conversa
            in_reply_to: Message-ID original

        Returns:
            Resultado do envio
        """
        try:
            service = self._get_service()

            # Garante prefixo Re:
            if not subject.lower().startswith("re:"):
                subject = f"Re: {subject}"

            # Cria mensagem
            message = self._create_message(
                to=to,
                subject=subject,
                body_html=body_html,
                thread_id=thread_id,
                in_reply_to=in_reply_to
            )

            # Envia
            result = service.users().messages().send(
                userId="me",
                body=message
            ).execute()

            logger.info(f"E-mail enviado: {result.get('id')} para {to}")

            return {
                "success": True,
                "message_id": result.get("id"),
                "thread_id": result.get("threadId"),
                "labels": result.get("labelIds", [])
            }

        except Exception as e:
            logger.error(f"Erro ao enviar e-mail: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def mark_as_read(self, message_id: str) -> bool:
        """Marca uma mensagem como lida."""
        try:
            service = self._get_service()

            service.users().messages().modify(
                userId="me",
                id=message_id,
                body={"removeLabelIds": ["UNREAD"]}
            ).execute()

            logger.info(f"Mensagem {message_id} marcada como lida")
            return True

        except Exception as e:
            logger.error(f"Erro ao marcar como lida: {e}")
            return False

    async def remove_label(self, message_id: str, label_name: str) -> bool:
        """Remove um label de uma mensagem."""
        try:
            service = self._get_service()

            # Busca ID do label
            labels_result = service.users().labels().list(userId="me").execute()
            label_id = None

            for label in labels_result.get("labels", []):
                if label["name"].lower() == label_name.lower():
                    label_id = label["id"]
                    break

            if not label_id:
                logger.warning(f"Label '{label_name}' não encontrado")
                return False

            # Remove
            service.users().messages().modify(
                userId="me",
                id=message_id,
                body={"removeLabelIds": [label_id]}
            ).execute()

            logger.info(f"Label '{label_name}' removido de {message_id}")
            return True

        except Exception as e:
            logger.error(f"Erro ao remover label: {e}")
            return False

    async def get_message_for_reply(self, message_id: str) -> Optional[dict]:
        """
        Busca informações de uma mensagem para reply.
        Retorna Message-ID e References para threading.
        """
        try:
            service = self._get_service()

            message = service.users().messages().get(
                userId="me",
                id=message_id,
                format="metadata",
                metadataHeaders=["Message-ID", "References", "In-Reply-To"]
            ).execute()

            headers = {
                h["name"].lower(): h["value"]
                for h in message.get("payload", {}).get("headers", [])
            }

            return {
                "message_id_header": headers.get("message-id"),
                "references": headers.get("references"),
                "in_reply_to": headers.get("in-reply-to"),
                "thread_id": message.get("threadId")
            }

        except Exception as e:
            logger.error(f"Erro ao buscar mensagem: {e}")
            return None
