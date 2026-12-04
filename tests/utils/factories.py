"""Fábricas de datos para tests de modelos y servicios (usar con el fixture ``session``)."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlmodel import Session

from app.core.security import get_password_hash
from app.models import HabitType, User, UserHabit
from tests.utils.utils import random_email, random_lower_string


def create_user(session: Session) -> User:
    user = User(
        email=random_email(), hashed_password=get_password_hash(random_lower_string())
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def create_habit_type(session: Session) -> HabitType:
    habit_type = HabitType(
        code=f"test_{random_lower_string()[:20]}", name="Hábito de prueba"
    )
    session.add(habit_type)
    session.commit()
    session.refresh(habit_type)
    return habit_type


def create_user_habit(
    session: Session,
    *,
    user: User | None = None,
    habit_type: HabitType | None = None,
    streak_started_at: datetime | None = None,
    baseline_weekly_spend: Decimal | None = None,
    **kwargs: Any,
) -> UserHabit:
    user = user or create_user(session)
    habit_type = habit_type or create_habit_type(session)
    data: dict[str, Any] = {
        "user_id": user.id,
        "habit_type_id": habit_type.id,
        "baseline_weekly_spend": baseline_weekly_spend,
        **kwargs,
    }
    if streak_started_at is not None:
        data["streak_started_at"] = streak_started_at
    user_habit = UserHabit(**data)
    session.add(user_habit)
    session.commit()
    session.refresh(user_habit)
    return user_habit
