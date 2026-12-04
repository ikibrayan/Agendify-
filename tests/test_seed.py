"""Seed idempotente de los catálogos habit_type y trigger."""

from sqlmodel import Session, col, select

from app.models import HabitType, Trigger
from app.seed import HABIT_TYPES, TRIGGERS, seed_catalogs


def snapshot(session: Session) -> tuple[dict[str, bool], dict[str, str | None]]:
    habit_codes = [code for code, _, _ in HABIT_TYPES]
    trigger_codes = [code for code, _, _ in TRIGGERS]
    habits = session.exec(
        select(HabitType).where(col(HabitType.code).in_(habit_codes))
    ).all()
    ids_to_code = {h.id: h.code for h in habits}
    triggers = session.exec(
        select(Trigger).where(col(Trigger.code).in_(trigger_codes))
    ).all()
    return (
        {h.code: h.is_enabled for h in habits},
        {
            t.code: ids_to_code[t.habit_type_id] if t.habit_type_id else None
            for t in triggers
        },
    )


def test_seed_creates_catalogs(session: Session) -> None:
    seed_catalogs(session)
    habits, triggers = snapshot(session)
    assert habits == {"gambling": True, "alcohol": False, "tobacco": False}
    assert triggers == {code: habit for code, _, habit in TRIGGERS}
    assert len(triggers) == 10


def test_seed_is_idempotent(session: Session) -> None:
    seed_catalogs(session)
    first = snapshot(session)
    seed_catalogs(session)
    seed_catalogs(session)
    assert snapshot(session) == first


def test_seed_does_not_overwrite_manual_changes(session: Session) -> None:
    seed_catalogs(session)
    alcohol = session.exec(select(HabitType).where(HabitType.code == "alcohol")).one()
    alcohol.is_enabled = True
    session.add(alcohol)
    session.commit()

    seed_catalogs(session)
    session.refresh(alcohol)
    assert alcohol.is_enabled is True
