"""Módulo 2a: catálogos y hábito del usuario (``habit_type``, ``trigger``, ``user_habit``)."""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CHAR, DateTime, Index, String, text
from sqlmodel import Field

from app.core.encryption import EncryptedText
from app.models.base import BaseTableMixin, check, enum_check, get_datetime_utc


class HabitGoal(StrEnum):
    QUIT = "quit"
    REDUCE = "reduce"


class HabitStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"


class HabitType(BaseTableMixin, table=True):
    """Catálogo de hábitos. En la fase 1 solo ``gambling`` está habilitado."""

    __tablename__ = "habit_type"

    code: str = Field(max_length=30, sa_column_kwargs={"unique": True})
    name: str = Field(max_length=100)
    is_enabled: bool = Field(
        default=False, sa_column_kwargs={"server_default": text("false")}
    )


class Trigger(BaseTableMixin, table=True):
    """Catálogo de disparadores. ``habit_type_id`` null = aplica a todos los hábitos."""

    __table_args__ = (Index("ix_trigger_habit_type", "habit_type_id"),)

    habit_type_id: uuid.UUID | None = Field(
        default=None, foreign_key="habit_type.id", ondelete="CASCADE"
    )
    code: str = Field(max_length=40, sa_column_kwargs={"unique": True})
    name: str = Field(max_length=100)
    is_active: bool = Field(
        default=True, sa_column_kwargs={"server_default": text("true")}
    )


class UserHabit(BaseTableMixin, table=True):
    """Proceso de un usuario con un hábito.

    ``streak_started_at`` es el inicio de la racha actual: se reinicia con cada recaída
    (``app/services/relapse.py``). Los días sin apostar y el dinero ahorrado no se
    guardan: se calculan en ``app/services/progress.py``.
    """

    __tablename__ = "user_habit"
    __table_args__ = (
        enum_check("user_habit", "goal", HabitGoal),
        enum_check("user_habit", "status", HabitStatus),
        check("user_habit", "baseline_weekly_spend", "baseline_weekly_spend >= 0"),
        Index("ix_user_habit_user", "user_id"),
        Index("ix_user_habit_habit_type", "habit_type_id"),
        # Un solo proceso activo por usuario y tipo de hábito
        Index(
            "ux_user_habit_active",
            "user_id",
            "habit_type_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    user_id: uuid.UUID = Field(foreign_key="user.id", ondelete="CASCADE")
    habit_type_id: uuid.UUID = Field(foreign_key="habit_type.id")
    goal: HabitGoal = Field(
        default=HabitGoal.QUIT,
        sa_type=String(20),
        sa_column_kwargs={"server_default": text("'quit'")},
    )
    status: HabitStatus = Field(
        default=HabitStatus.ACTIVE,
        sa_type=String(20),
        sa_column_kwargs={"server_default": text("'active'")},
    )
    started_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": text("now()")},
    )
    streak_started_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": text("now()")},
    )
    # Gasto semanal antes de dejar
    baseline_weekly_spend: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    # ISO 4217
    currency: str = Field(
        default="COP",
        min_length=3,
        max_length=3,
        sa_type=CHAR(3),
        sa_column_kwargs={"server_default": text("'COP'")},
    )
    # El "para qué" del usuario (cifrado)
    personal_reason: str | None = Field(default=None, sa_type=EncryptedText)
