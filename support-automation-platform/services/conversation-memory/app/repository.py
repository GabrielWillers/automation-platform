"""
Repositório para operações no banco de dados.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import select, update, desc
from sqlalchemy.ext.asyncio import AsyncSession
import logging

from .database import Conversation, ConversationStatus

logger = logging.getLogger(__name__)


class ConversationRepository:
    """Repositório de conversas."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        thread_id: str,
        message_id: str,
        sender: str,
        subject: str,
        question: str,
        sender_name: Optional[str] = None,
        response: Optional[str] = None,
        response_html: Optional[str] = None,
        score: Optional[float] = None,
        knowledge_sources: Optional[List[str]] = None,
        status: ConversationStatus = ConversationStatus.PENDING
    ) -> Conversation:
        """
        Cria uma nova entrada de conversa.

        Returns:
            Conversa criada
        """
        conversation = Conversation(
            thread_id=thread_id,
            message_id=message_id,
            sender=sender,
            sender_name=sender_name,
            subject=subject,
            question=question,
            response=response,
            response_html=response_html,
            score=score,
            status=status,
            knowledge_sources=knowledge_sources or []
        )

        self.session.add(conversation)
        await self.session.commit()
        await self.session.refresh(conversation)

        logger.info(f"Conversa criada: {conversation.id} - thread: {thread_id}")
        return conversation

    async def get_by_id(self, conversation_id: int) -> Optional[Conversation]:
        """Busca conversa por ID."""
        result = await self.session.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        return result.scalar_one_or_none()

    async def get_by_message_id(self, message_id: str) -> Optional[Conversation]:
        """Busca conversa por message_id."""
        result = await self.session.execute(
            select(Conversation).where(Conversation.message_id == message_id)
        )
        return result.scalar_one_or_none()

    async def get_by_thread_id(
        self,
        thread_id: str,
        limit: int = 10
    ) -> List[Conversation]:
        """
        Busca conversas por thread_id.
        Retorna ordenado por data (mais recente primeiro).
        """
        result = await self.session.execute(
            select(Conversation)
            .where(Conversation.thread_id == thread_id)
            .order_by(desc(Conversation.created_at))
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_thread_context(
        self,
        thread_id: str,
        max_messages: int = 5
    ) -> Dict[str, Any]:
        """
        Retorna contexto resumido de uma thread.

        Args:
            thread_id: ID da thread
            max_messages: Máximo de mensagens para contexto

        Returns:
            Dicionário com contexto da conversa
        """
        conversations = await self.get_by_thread_id(thread_id, limit=max_messages)

        if not conversations:
            return {
                "thread_id": thread_id,
                "total_messages": 0,
                "last_question": None,
                "last_response": None,
                "summary": None,
                "topics": []
            }

        # Última conversa
        last = conversations[0]

        # Extrai tópicos (simplificado)
        topics = list(set(
            source for c in conversations
            for source in (c.knowledge_sources or [])
        ))

        # Gera resumo simples
        summary_parts = []
        for conv in reversed(conversations[:3]):  # Últimas 3
            if conv.question:
                summary_parts.append(f"Cliente: {conv.question[:100]}...")
            if conv.response:
                summary_parts.append(f"Suporte: {conv.response[:100]}...")

        return {
            "thread_id": thread_id,
            "total_messages": len(conversations),
            "last_question": last.question,
            "last_response": last.response,
            "summary": " | ".join(summary_parts) if summary_parts else None,
            "topics": topics[:5]  # Top 5 tópicos
        }

    async def update_response(
        self,
        message_id: str,
        response: str,
        response_html: str,
        score: Optional[float] = None,
        status: ConversationStatus = ConversationStatus.REPLIED
    ) -> Optional[Conversation]:
        """
        Atualiza resposta de uma conversa.

        Returns:
            Conversa atualizada ou None
        """
        await self.session.execute(
            update(Conversation)
            .where(Conversation.message_id == message_id)
            .values(
                response=response,
                response_html=response_html,
                score=score,
                status=status,
                updated_at=datetime.utcnow()
            )
        )
        await self.session.commit()

        return await self.get_by_message_id(message_id)

    async def update_status(
        self,
        message_id: str,
        status: ConversationStatus
    ) -> bool:
        """Atualiza status de uma conversa."""
        result = await self.session.execute(
            update(Conversation)
            .where(Conversation.message_id == message_id)
            .values(status=status, updated_at=datetime.utcnow())
        )
        await self.session.commit()
        return result.rowcount > 0

    async def get_recent(
        self,
        sender: Optional[str] = None,
        status: Optional[ConversationStatus] = None,
        limit: int = 50
    ) -> List[Conversation]:
        """
        Busca conversas recentes com filtros opcionais.

        Args:
            sender: Filtrar por remetente
            status: Filtrar por status
            limit: Máximo de resultados

        Returns:
            Lista de conversas
        """
        query = select(Conversation).order_by(desc(Conversation.created_at))

        if sender:
            query = query.where(Conversation.sender == sender)
        if status:
            query = query.where(Conversation.status == status)

        query = query.limit(limit)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas gerais."""
        from sqlalchemy import func

        # Total
        total_result = await self.session.execute(
            select(func.count(Conversation.id))
        )
        total = total_result.scalar_one()

        # Por status
        status_result = await self.session.execute(
            select(
                Conversation.status,
                func.count(Conversation.id)
            ).group_by(Conversation.status)
        )
        status_counts = {row[0].value: row[1] for row in status_result}

        # Score médio
        score_result = await self.session.execute(
            select(func.avg(Conversation.score))
            .where(Conversation.score.isnot(None))
        )
        avg_score = score_result.scalar_one() or 0

        return {
            "total_conversations": total,
            "by_status": status_counts,
            "average_score": round(float(avg_score), 3)
        }
