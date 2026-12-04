"""Registro de recaídas: reinicia la racha en la misma transacción."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, func, select, text

from app.models import Relapse, Trigger, UserHabit
from app.services.progress import calculate_progress
from app.services.relapse import (
    InvalidRelapseDateError,
    UserHabitNotFoundError,
    register_relapse,
)
from tests.utils.factories import create_user_habit

STREAK_START = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)
NOW = datetime(2026, 3, 11, 8, 0, tzinfo=UTC)


def relapse_count(session: Session, user_habit_id: uuid.UUID) -> int:
    return session.exec(
        select(func.count())
        .select_from(Relapse)
        .where(Relapse.user_habit_id == user_habit_id)
    ).one()


def test_relapse_resets_streak(session: Session) -> None:
    habit = create_user_habit(
        session, streak_started_at=STREAK_START, baseline_weekly_spend=Decimal("70000")
    )
    assert calculate_progress(habit, now=NOW).days_without == 10

    occurred_at = NOW - timedelta(hours=3)
    relapse = register_relapse(
        session=session,
        user_habit_id=habit.id,
        occurred_at=occurred_at,
        amount_lost=Decimal("150000"),
        note="Partido del domingo",
        now=NOW,
    )

    session.expire_all()
    reloaded = session.get(UserHabit, habit.id)
    assert reloaded is not None
    assert reloaded.streak_started_at == occurred_at
    assert relapse.occurred_at == occurred_at
    assert relapse.amount_lost == Decimal("150000.00")
    assert relapse.currency == "COP"  # hereda la moneda del hábito
    assert relapse.note == "Partido del domingo"

    progress = calculate_progress(reloaded, now=NOW)
    assert progress.days_without == 0
    assert progress.money_saved == Decimal("0.00")


def test_relapse_defaults_to_now(session: Session) -> None:
    habit = create_user_habit(session, streak_started_at=STREAK_START)
    relapse = register_relapse(session=session, user_habit_id=habit.id, now=NOW)
    session.refresh(habit)
    assert relapse.occurred_at == NOW
    assert habit.streak_started_at == NOW


def test_relapse_with_trigger(session: Session) -> None:
    habit = create_user_habit(session, streak_started_at=STREAK_START)
    trigger = Trigger(code=f"test_{uuid.uuid4().hex[:12]}", name="Prueba")
    session.add(trigger)
    session.commit()
    relapse = register_relapse(
        session=session, user_habit_id=habit.id, trigger_id=trigger.id, now=NOW
    )
    assert relapse.trigger_id == trigger.id


def test_backdated_relapse_does_not_move_streak_backwards(session: Session) -> None:
    habit = create_user_habit(session, streak_started_at=STREAK_START)
    old = STREAK_START - timedelta(days=30)
    register_relapse(session=session, user_habit_id=habit.id, occurred_at=old, now=NOW)
    session.refresh(habit)
    assert habit.streak_started_at == STREAK_START
    assert relapse_count(session, habit.id) == 1  # queda en el historial


def test_future_relapse_is_rejected(session: Session) -> None:
    habit = create_user_habit(session, streak_started_at=STREAK_START)
    with pytest.raises(InvalidRelapseDateError):
        register_relapse(
            session=session,
            user_habit_id=habit.id,
            occurred_at=NOW + timedelta(minutes=1),
            now=NOW,
        )
    assert relapse_count(session, habit.id) == 0


def test_naive_date_is_rejected(session: Session) -> None:
    habit = create_user_habit(session)
    with pytest.raises(InvalidRelapseDateError):
        register_relapse(
            session=session, user_habit_id=habit.id, occurred_at=datetime(2026, 3, 1)
        )


def test_unknown_habit(session: Session) -> None:
    with pytest.raises(UserHabitNotFoundError):
        register_relapse(session=session, user_habit_id=uuid.uuid4())


def test_relapse_and_streak_change_are_atomic(session: Session) -> None:
    """Si la recaída no se puede guardar, la racha no cambia."""
    habit = create_user_habit(session, streak_started_at=STREAK_START)
    with pytest.raises(IntegrityError):
        register_relapse(
            session=session,
            user_habit_id=habit.id,
            occurred_at=NOW,
            amount_lost=Decimal("-1"),  # viola relapse_amount_lost_check
            now=NOW,
        )
    streak = session.execute(
        text("SELECT streak_started_at FROM user_habit WHERE id = :id"),
        {"id": habit.id},
    ).scalar_one()
    assert streak == STREAK_START
    assert relapse_count(session, habit.id) == 0
