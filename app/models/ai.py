"""Módulo 3a: chat con IA y memoria (``conversation``, ``chat_message``, ``user_memory``)."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field

from app.core.encryption import EncryptedText
from app.models.base import BaseTableMixin, TimestampMixin, check, enum_check


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    # Respuesta fija de crisis (no la genera el modelo)
    SAFETY = "safety"


class Conversation(BaseTableMixin, table=True):
    __table_args__ = (
        Index("ix_conversation_user_last", "user_id", text("last_message_at DESC")),
    )

    user_id: uuid.UUID = Field(foreign_key="user.id", ondelete="CASCADE")
    user_habit_id: uuid.UUID | None = Field(
        default=None, foreign_key="user_habit.id", ondelete="SET NULL"
    )
    last_message_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )


class ChatMessage(BaseTableMixin, table=True):
    """Mensaje del chat. Se conserva ``CHAT_RETENTION_DAYS`` días; después queda solo
    el resumen en ``user_memory``."""

    __tablename__ = "chat_message"
    __table_args__ = (
        enum_check("chat_message", "role", MessageRole),
        check("chat_message", "tokens_in", "tokens_in >= 0"),
        check("chat_message", "tokens_out", "tokens_out >= 0"),
        Index("ix_chat_message_conversation_time", "conversation_id", "created_at"),
        # Para el borrado por retención
        Index("ix_chat_message_created", "created_at"),
    )

    conversation_id: uuid.UUID = Field(
        foreign_key="conversation.id", ondelete="CASCADE"
    )
    role: MessageRole = Field(sa_type=String(20))
    content: str = Field(sa_type=EncryptedText, nullable=False)
    # Modelo usado (solo assistant)
    model: str | None = Field(default=None, max_length=50)
    tokens_in: int | None = Field(default=None, ge=0)
    tokens_out: int | None = Field(default=None, ge=0)
    # true si pasó por la alerta de seguridad
    flagged: bool = Field(
        default=False, sa_column_kwargs={"server_default": text("false")}
    )


class UserMemory(TimestampMixin, table=True):
    """Memoria de largo plazo del usuario para la IA (1:1 con ``user``)."""

    __tablename__ = "user_memory"
    __table_args__ = (
        check("user_memory", "messages_covered", "messages_covered >= 0"),
    )

    user_id: uuid.UUID = Field(
        foreign_key="user.id", primary_key=True, ondelete="CASCADE"
    )
    # Resumen narrativo para la IA (cifrado)
    summary: str | None = Field(default=None, sa_type=EncryptedText)
    # Disparadores frecuentes, horarios de riesgo, apoyos, metas
    facts: dict[str, Any] = Field(
        default_factory=dict,
        sa_type=JSONB,
        sa_column_kwargs={"server_default": text("'{}'::jsonb")},
    )
    # Cuántos mensajes resume
    messages_covered: int = Field(
        default=0, ge=0, sa_column_kwargs={"server_default": text("0")}
    )
