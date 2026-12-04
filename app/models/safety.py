"""Módulo 4: seguridad (``crisis_event``)."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field

from app.models.base import BaseTableMixin, enum_check


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CrisisAction(StrEnum):
    CRISIS_MESSAGE_SENT = "crisis_message_sent"
    ESCALATED = "escalated"


class CrisisEvent(BaseTableMixin, table=True):
    """Riesgo detectado por ``app/services/safety.py`` en un mensaje del usuario."""

    __tablename__ = "crisis_event"
    __table_args__ = (
        enum_check("crisis_event", "risk_level", RiskLevel),
        enum_check("crisis_event", "action_taken", CrisisAction),
        Index("ix_crisis_event_user", "user_id", text("created_at DESC")),
        # Cola de alertas pendientes de revisión
        Index(
            "ix_crisis_event_pending",
            "created_at",
            postgresql_where=text("reviewed_at IS NULL"),
        ),
    )

    user_id: uuid.UUID = Field(foreign_key="user.id", ondelete="CASCADE")
    # SET NULL: el mensaje puede borrarse por retención
    message_id: uuid.UUID | None = Field(
        default=None, foreign_key="chat_message.id", ondelete="SET NULL"
    )
    risk_level: RiskLevel = Field(sa_type=String(10))
    # Categorías detectadas (moderación + reglas propias)
    categories: list[str] = Field(
        default_factory=list,
        sa_type=JSONB,
        sa_column_kwargs={"server_default": text("'[]'::jsonb")},
    )
    action_taken: CrisisAction = Field(sa_type=String(30))
    reviewed_by: uuid.UUID | None = Field(
        default=None, foreign_key="professional.id", ondelete="SET NULL"
    )
    reviewed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
