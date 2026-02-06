"""
Configuração do banco de dados e modelos SQLAlchemy.
"""

from datetime import datetime
from typing import Optional, List
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, JSON, Enum as SQLEnum
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
import enum
import logging

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Base para modelos SQLAlchemy."""
    pass


class ConversationStatus(str, enum.Enum):
    """Status da conversa."""
    PENDING = "pending"
    REPLIED = "replied"
    NEEDS_INFO = "needs_info"
    ESCALATED = "escalated"
    CLOSED = "closed"


class Conversation(Base):
    """Modelo de conversa no banco de dados."""

    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    thread_id = Column(String(100), index=True, nullable=False)
    message_id = Column(String(100), unique=True, nullable=False)
    sender = Column(String(255), nullable=False)
    sender_name = Column(String(255), nullable=True)
    subject = Column(String(500), nullable=False)
    question = Column(Text, nullable=False)
    response = Column(Text, nullable=True)
    response_html = Column(Text, nullable=True)
    score = Column(Float, nullable=True)
    status = Column(
        SQLEnum(ConversationStatus),
        default=ConversationStatus.PENDING,
        nullable=False
    )
    knowledge_sources = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, onupdate=datetime.utcnow, nullable=True)

    def to_dict(self):
        """Converte para dicionário."""
        return {
            "id": self.id,
            "thread_id": self.thread_id,
            "message_id": self.message_id,
            "sender": self.sender,
            "sender_name": self.sender_name,
            "subject": self.subject,
            "question": self.question,
            "response": self.response,
            "response_html": self.response_html,
            "score": self.score,
            "status": self.status.value if self.status else None,
            "knowledge_sources": self.knowledge_sources,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }


class Database:
    """Gerenciador de conexão com banco de dados."""

    def __init__(self, database_url: str, pool_size: int = 5, max_overflow: int = 10):
        self.database_url = database_url
        self.engine = create_async_engine(
            database_url,
            pool_size=pool_size,
            max_overflow=max_overflow,
            echo=False
        )
        self.async_session = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False
        )

    async def create_tables(self):
        """Cria tabelas no banco de dados."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Tabelas criadas/verificadas com sucesso")

    async def get_session(self) -> AsyncSession:
        """Retorna uma nova sessão."""
        return self.async_session()

    async def close(self):
        """Fecha conexões."""
        await self.engine.dispose()
        logger.info("Conexões do banco fechadas")


# SQL para criação manual (caso necessário)
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS conversations (
    id SERIAL PRIMARY KEY,
    thread_id VARCHAR(100) NOT NULL,
    message_id VARCHAR(100) UNIQUE NOT NULL,
    sender VARCHAR(255) NOT NULL,
    sender_name VARCHAR(255),
    subject VARCHAR(500) NOT NULL,
    question TEXT NOT NULL,
    response TEXT,
    response_html TEXT,
    score FLOAT,
    status VARCHAR(20) DEFAULT 'pending' NOT NULL,
    knowledge_sources JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_conversations_thread_id ON conversations(thread_id);
CREATE INDEX IF NOT EXISTS idx_conversations_sender ON conversations(sender);
CREATE INDEX IF NOT EXISTS idx_conversations_status ON conversations(status);
CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON conversations(created_at);
"""
