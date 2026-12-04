"""Restricciones de la base (CHECK, UNIQUE, índices únicos parciales)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, text

from app.models import (
    ChatMessage,
    Checkin,
    Consent,
    Conversation,
    CravingEvent,
    HabitStatus,
    KnowledgeChunk,
    KnowledgeDocument,
    Professional,
    Relapse,
    UserHabit,
    UserMemory,
    UserProfile,
)
from tests.utils.factories import create_habit_type, create_user, create_user_habit


def assert_violates(session: Session, obj: SQLModel, constraint: str) -> None:
    session.add(obj)
    with pytest.raises(IntegrityError) as exc_info:
        session.flush()
    assert exc_info.value.orig is not None
    assert exc_info.value.orig.diag.constraint_name == constraint  # type: ignore[attr-defined]
    session.rollback()


def assert_accepted(session: Session, obj: SQLModel) -> None:
    session.add(obj)
    session.commit()


# --- Un check-in por día ---------------------------------------------------


def test_one_checkin_per_day(session: Session) -> None:
    habit = create_user_habit(session)
    assert_accepted(
        session,
        Checkin(user_habit_id=habit.id, date=date(2026, 3, 1), mood=3, craving=2),
    )
    # Otro día: permitido
    assert_accepted(
        session,
        Checkin(user_habit_id=habit.id, date=date(2026, 3, 2), mood=3, craving=2),
    )
    # Mismo día: rechazado
    assert_violates(
        session,
        Checkin(user_habit_id=habit.id, date=date(2026, 3, 1), mood=4, craving=1),
        "ux_checkin_per_day",
    )


def test_same_day_checkin_allowed_for_other_habit(session: Session) -> None:
    user = create_user(session)
    habit_a = create_user_habit(session, user=user)
    habit_b = create_user_habit(session, user=user)
    day = date(2026, 3, 1)
    assert_accepted(
        session, Checkin(user_habit_id=habit_a.id, date=day, mood=3, craving=2)
    )
    assert_accepted(
        session, Checkin(user_habit_id=habit_b.id, date=day, mood=3, craving=2)
    )


# --- Rangos CHECK -----------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value", "constraint"),
    [
        ("mood", 0, "checkin_mood_check"),
        ("mood", 6, "checkin_mood_check"),
        ("craving", -1, "checkin_craving_check"),
        ("craving", 11, "checkin_craving_check"),
    ],
)
def test_checkin_ranges(
    session: Session, field: str, value: int, constraint: str
) -> None:
    habit = create_user_habit(session)
    data: dict[str, Any] = {"mood": 3, "craving": 5, field: value}
    assert_violates(
        session,
        Checkin(user_habit_id=habit.id, date=date(2026, 3, 1), **data),
        constraint,
    )


@pytest.mark.parametrize(("mood", "craving"), [(1, 0), (5, 10)])
def test_checkin_range_limits_are_valid(
    session: Session, mood: int, craving: int
) -> None:
    habit = create_user_habit(session)
    assert_accepted(
        session,
        Checkin(
            user_habit_id=habit.id, date=date(2026, 3, 1), mood=mood, craving=craving
        ),
    )


@pytest.mark.parametrize("intensity", [-1, 11])
def test_craving_event_intensity_range(session: Session, intensity: int) -> None:
    habit = create_user_habit(session)
    assert_violates(
        session,
        CravingEvent(user_habit_id=habit.id, intensity=intensity),
        "craving_event_intensity_check",
    )


@pytest.mark.parametrize("birth_year", [1899, 2101])
def test_user_profile_birth_year_range(session: Session, birth_year: int) -> None:
    user = create_user(session)
    assert_violates(
        session,
        UserProfile(user_id=user.id, alias="Juan", birth_year=birth_year),
        "user_profile_birth_year_check",
    )


def test_money_cannot_be_negative(session: Session) -> None:
    habit = create_user_habit(session)
    assert_violates(
        session,
        UserHabit(
            user_id=habit.user_id,
            habit_type_id=create_habit_type(session).id,
            baseline_weekly_spend=Decimal("-1"),
        ),
        "user_habit_baseline_weekly_spend_check",
    )
    assert_violates(
        session,
        Relapse(user_habit_id=habit.id, amount_lost=Decimal("-0.01")),
        "relapse_amount_lost_check",
    )


def test_non_negative_counters(session: Session) -> None:
    user = create_user(session)
    conversation = Conversation(user_id=user.id)
    assert_accepted(session, conversation)
    assert_violates(
        session,
        ChatMessage(
            conversation_id=conversation.id,
            role="assistant",
            content="hola",
            tokens_in=-1,
        ),
        "chat_message_tokens_in_check",
    )
    assert_violates(
        session,
        UserMemory(user_id=user.id, messages_covered=-1),
        "user_memory_messages_covered_check",
    )


@pytest.mark.parametrize(
    ("factory", "constraint"),
    [
        (lambda h: Consent(user_id=h.user_id, type="marketing", version="1", granted=True), "consent_type_check"),
        (lambda h: UserHabit(user_id=h.user_id, habit_type_id=h.habit_type_id, status="deleted"), "user_habit_status_check"),
        (lambda h: UserHabit(user_id=h.user_id, habit_type_id=h.habit_type_id, goal="more"), "user_habit_goal_check"),
        (lambda h: CravingEvent(user_habit_id=h.id, intensity=3, outcome="maybe"), "craving_event_outcome_check"),
        (lambda h: CravingEvent(user_habit_id=h.id, intensity=3, coping_action="run"), "craving_event_coping_action_check"),
        (lambda _h: Professional(full_name="Ana", profession="coach"), "professional_profession_check"),
    ],
)  # fmt: skip
def test_enum_values_are_checked(
    session: Session, factory: Any, constraint: str
) -> None:
    habit = create_user_habit(session, status=HabitStatus.PAUSED)
    assert_violates(session, factory(habit), constraint)


# --- Un solo hábito activo por tipo ----------------------------------------


def test_only_one_active_habit_per_type(session: Session) -> None:
    user = create_user(session)
    habit_type = create_habit_type(session)
    create_user_habit(session, user=user, habit_type=habit_type)

    assert_violates(
        session,
        UserHabit(user_id=user.id, habit_type_id=habit_type.id),
        "ux_user_habit_active",
    )


def test_inactive_habits_do_not_block_a_new_active_one(session: Session) -> None:
    user = create_user(session)
    habit_type = create_habit_type(session)
    create_user_habit(
        session, user=user, habit_type=habit_type, status=HabitStatus.COMPLETED
    )
    create_user_habit(
        session, user=user, habit_type=habit_type, status=HabitStatus.PAUSED
    )
    # Varios no activos + uno activo: permitido
    create_user_habit(session, user=user, habit_type=habit_type)


def test_active_habits_of_other_users_or_types_are_independent(
    session: Session,
) -> None:
    habit_type = create_habit_type(session)
    user = create_user(session)
    create_user_habit(session, user=user, habit_type=habit_type)
    create_user_habit(session, habit_type=habit_type)  # otro usuario
    create_user_habit(session, user=user)  # otro tipo


# --- Documento activo solo si fue revisado ---------------------------------


def test_document_cannot_be_active_without_review(session: Session) -> None:
    professional = Professional(full_name="Ana Pérez", profession="psychologist")
    assert_accepted(session, professional)
    reviewed_at = datetime(2026, 1, 10, tzinfo=UTC)

    for reviewed_by, reviewed_at_value in [
        (None, None),
        (professional.id, None),
        (None, reviewed_at),
    ]:
        assert_violates(
            session,
            KnowledgeDocument(
                title="Manejo de antojos",
                category="craving",
                is_active=True,
                reviewed_by=reviewed_by,
                reviewed_at=reviewed_at_value,
            ),
            "ck_document_reviewed_to_activate",
        )


def test_reviewed_document_can_be_activated(session: Session) -> None:
    professional = Professional(full_name="Ana Pérez", profession="psychologist")
    assert_accepted(session, professional)
    draft = KnowledgeDocument(title="Borrador", category="debt")
    assert_accepted(session, draft)  # inactivo sin revisión: permitido

    draft.reviewed_by = professional.id
    draft.reviewed_at = datetime(2026, 1, 10, tzinfo=UTC)
    draft.is_active = True
    assert_accepted(session, draft)


def test_chunk_index_unique_per_document(session: Session) -> None:
    document = KnowledgeDocument(title="Doc", category="relapse")
    assert_accepted(session, document)
    assert_accepted(
        session,
        KnowledgeChunk(
            document_id=document.id, chunk_index=0, content="a", embedding=[0.1] * 1536
        ),
    )
    assert_violates(
        session,
        KnowledgeChunk(document_id=document.id, chunk_index=0, content="b"),
        "ux_chunk_document_index",
    )


# --- Trigger de updated_at ---------------------------------------------------


def test_updated_at_trigger(session: Session) -> None:
    old = datetime(2000, 1, 1, tzinfo=UTC)
    # El trigger solo actúa en UPDATE: el INSERT conserva las fechas dadas
    habit = create_user_habit(session, created_at=old, updated_at=old)
    assert habit.updated_at == old

    # UPDATE por SQL (sin el onupdate del ORM): lo actualiza el trigger
    session.execute(
        text("UPDATE user_habit SET goal = 'reduce' WHERE id = :id"), {"id": habit.id}
    )
    created_at, updated_at = session.execute(
        text("SELECT created_at, updated_at FROM user_habit WHERE id = :id"),
        {"id": habit.id},
    ).one()
    assert created_at == old
    assert updated_at > old
