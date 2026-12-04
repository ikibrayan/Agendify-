"""Registro de recaídas.

Regla (docs/database.md): al crear una recaída, ``user_habit.streak_started_at`` pasa a
ser ``occurred_at``, en la misma transacción. Toda recaída debe crearse por aquí, nunca
insertando ``Relapse`` directamente.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlmodel import Session, select

from app.models.base import get_datetime_utc
from app.models.habits import UserHabit
from app.models.tracking import Relapse


class UserHabitNotFoundError(LookupError):
    pass


class InvalidRelapseDateError(ValueError):
    pass


def register_relapse(
    *,
    session: Session,
    user_habit_id: uuid.UUID,
    occurred_at: datetime | None = None,
    amount_lost: Decimal | None = None,
    currency: str | None = None,
    trigger_id: uuid.UUID | None = None,
    note: str | None = None,
    now: datetime | None = None,
) -> Relapse:
    """Crea la recaída y reinicia la racha en una sola transacción.

    - ``occurred_at`` por defecto es ahora; no puede estar en el futuro.
    - Si se registra una recaída antigua (anterior al inicio de la racha actual), se
      guarda en el historial, pero la racha no retrocede.
    - Si algo falla, no queda ni la recaída ni el cambio de racha.
    """
    now = now or get_datetime_utc()
    occurred_at = occurred_at or now
    if occurred_at.tzinfo is None:
        raise InvalidRelapseDateError("occurred_at must be timezone-aware")
    if occurred_at > now:
        raise InvalidRelapseDateError("occurred_at cannot be in the future")

    # FOR UPDATE: dos recaídas simultáneas del mismo hábito no se pisan la racha
    user_habit = session.exec(
        select(UserHabit).where(UserHabit.id == user_habit_id).with_for_update()
    ).first()
    if user_habit is None:
        raise UserHabitNotFoundError(f"UserHabit {user_habit_id} not found")

    relapse = Relapse(
        user_habit_id=user_habit.id,
        occurred_at=occurred_at,
        amount_lost=amount_lost,
        currency=currency or user_habit.currency,
        trigger_id=trigger_id,
        note=note,
    )
    session.add(relapse)

    if occurred_at > user_habit.streak_started_at:
        user_habit.streak_started_at = occurred_at
        session.add(user_habit)

    try:
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(relapse)
    return relapse
