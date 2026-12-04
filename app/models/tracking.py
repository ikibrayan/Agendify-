"""Módulo 2b: seguimiento del hábito (``checkin``, ``craving_event``, ``relapse``)."""

import uuid
from datetime import date as date_type
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    CHAR,
    DateTime,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field

from app.core.encryption import EncryptedText
from app.models.base import BaseTableMixin, check, enum_check, get_datetime_utc


class CopingAction(StrEnum):
    BREATHING = "breathing"
    CHAT = "chat"
    CALL_SOMEONE = "call_someone"
    WALK = "walk"
    OTHER = "other"


class CravingOutcome(StrEnum):
    RESISTED = "resisted"
    RELAPSED = "relapsed"
    UNKNOWN = "unknown"


class Checkin(BaseTableMixin, table=True):
    """Registro diario: uno por hábito y fecha local del usuario."""

    __table_args__ = (
        check("checkin", "mood", "mood BETWEEN 1 AND 5"),
        check("checkin", "craving", "craving BETWEEN 0 AND 10"),
        UniqueConstraint("user_habit_id", "date", name="ux_checkin_per_day"),
    )

    user_habit_id: uuid.UUID = Field(foreign_key="user_habit.id", ondelete="CASCADE")
    # Fecha local del usuario (según user_profile.timezone)
    date: date_type
    mood: int = Field(ge=1, le=5, sa_type=SmallInteger)
    craving: int = Field(ge=0, le=10, sa_type=SmallInteger)
    note: str | None = Field(default=None, sa_type=EncryptedText)


class CravingEvent(BaseTableMixin, table=True):
    """Pulsación del "botón de antojo"."""

    __tablename__ = "craving_event"
    __table_args__ = (
        check("craving_event", "intensity", "intensity BETWEEN 0 AND 10"),
        enum_check("craving_event", "coping_action", CopingAction),
        enum_check("craving_event", "outcome", CravingOutcome),
        Index("ix_craving_event_habit_time", "user_habit_id", text("occurred_at DESC")),
        Index("ix_craving_event_trigger", "trigger_id"),
    )

    user_habit_id: uuid.UUID = Field(foreign_key="user_habit.id", ondelete="CASCADE")
    occurred_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": text("now()")},
    )
    intensity: int = Field(ge=0, le=10, sa_type=SmallInteger)
    trigger_id: uuid.UUID | None = Field(
        default=None, foreign_key="trigger.id", ondelete="SET NULL"
    )
    coping_action: CopingAction | None = Field(default=None, sa_type=String(30))
    outcome: CravingOutcome = Field(
        default=CravingOutcome.UNKNOWN,
        sa_type=String(20),
        sa_column_kwargs={"server_default": text("'unknown'")},
    )
    # "metadata" está reservado en los modelos de SQLAlchemy: el atributo se llama
    # metadata_ y la columna, metadata. Ej.: ejercicio usado, duración.
    metadata_: dict[str, Any] = Field(
        default_factory=dict,
        sa_type=JSONB,
        sa_column_kwargs={"name": "metadata", "server_default": text("'{}'::jsonb")},
    )


class Relapse(BaseTableMixin, table=True):
    """Recaída. Crear una debe pasar por ``app/services/relapse.py``, que reinicia la
    racha (``user_habit.streak_started_at``) en la misma transacción."""

    __table_args__ = (
        check("relapse", "amount_lost", "amount_lost >= 0"),
        Index("ix_relapse_habit_time", "user_habit_id", text("occurred_at DESC")),
        Index("ix_relapse_trigger", "trigger_id"),
    )

    user_habit_id: uuid.UUID = Field(foreign_key="user_habit.id", ondelete="CASCADE")
    occurred_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": text("now()")},
    )
    amount_lost: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    currency: str = Field(
        default="COP",
        min_length=3,
        max_length=3,
        sa_type=CHAR(3),
        sa_column_kwargs={"server_default": text("'COP'")},
    )
    trigger_id: uuid.UUID | None = Field(
        default=None, foreign_key="trigger.id", ondelete="SET NULL"
    )
    note: str | None = Field(default=None, sa_type=EncryptedText)
