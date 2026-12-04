"""Progreso del usuario: días sin apostar y dinero ahorrado.

Son valores derivados (docs/database.md, convención 9): no se guardan en la base, se
calculan a partir de ``user_habit.streak_started_at`` y ``baseline_weekly_spend``.

Reglas:
- Días sin apostar = días completos (periodos de 24 h) desde el inicio de la racha
  actual. Así, una recaída a las 23:00 no cuenta como "1 día" a la medianoche.
- Dinero ahorrado = gasto semanal de referencia / 7 x días sin apostar, redondeado a
  centavos. Es ``None`` si el usuario no registró su gasto semanal.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.models.base import get_datetime_utc
from app.models.habits import UserHabit

DAYS_PER_WEEK = Decimal(7)
CENTS = Decimal("0.01")


@dataclass(frozen=True)
class Progress:
    streak_started_at: datetime
    days_without: int
    money_saved: Decimal | None
    currency: str


def days_since(start: datetime, now: datetime) -> int:
    """Días completos entre ``start`` y ``now`` (0 si ``start`` está en el futuro)."""
    if start.tzinfo is None or now.tzinfo is None:
        raise ValueError("start and now must be timezone-aware datetimes")
    elapsed = now - start
    if elapsed < timedelta(0):
        return 0
    return elapsed.days


def money_saved(baseline_weekly_spend: Decimal | None, days: int) -> Decimal | None:
    if baseline_weekly_spend is None:
        return None
    saved = Decimal(baseline_weekly_spend) / DAYS_PER_WEEK * days
    return saved.quantize(CENTS, rounding=ROUND_HALF_UP)


def calculate_progress(
    user_habit: UserHabit, *, now: datetime | None = None
) -> Progress:
    now = now or get_datetime_utc()
    days = days_since(user_habit.streak_started_at, now)
    return Progress(
        streak_started_at=user_habit.streak_started_at,
        days_without=days,
        money_saved=money_saved(user_habit.baseline_weekly_spend, days),
        currency=user_habit.currency,
    )
