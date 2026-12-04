"""Borrado real en cascada al eliminar la cuenta (derecho de supresión, Ley 1581)."""

from datetime import date
from decimal import Decimal

from sqlmodel import Session, func, select

from app.models import (
    ChatMessage,
    Checkin,
    Consent,
    Conversation,
    CravingEvent,
    CrisisEvent,
    HabitType,
    Professional,
    Relapse,
    UserHabit,
    UserMemory,
    UserProfile,
)
from app.services.relapse import register_relapse
from tests.utils.factories import create_user, create_user_habit


def count(session: Session, model: type, **filters: object) -> int:
    statement = select(func.count()).select_from(model)
    for column, value in filters.items():
        statement = statement.where(getattr(model, column) == value)
    return session.exec(statement).one()


def test_deleting_user_deletes_all_their_data(session: Session) -> None:
    user = create_user(session)
    other_user = create_user(session)
    habit = create_user_habit(
        session, user=user, baseline_weekly_spend=Decimal("50000")
    )
    other_habit = create_user_habit(session, user=other_user)

    conversation = Conversation(user_id=user.id, user_habit_id=habit.id)
    session.add_all(
        [
            UserProfile(user_id=user.id, alias="Juan", birth_year=1990),
            UserMemory(
                user_id=user.id, summary="Resumen", facts={"apoyos": ["hermana"]}
            ),
            Consent(user_id=user.id, type="terms", version="1.0", granted=True),
            Checkin(user_habit_id=habit.id, date=date(2026, 3, 1), mood=3, craving=4),
            CravingEvent(
                user_habit_id=habit.id, intensity=7, metadata_={"ejercicio": "4-7-8"}
            ),
            conversation,
            Checkin(
                user_habit_id=other_habit.id, date=date(2026, 3, 1), mood=3, craving=4
            ),
        ]
    )
    session.commit()
    message = ChatMessage(conversation_id=conversation.id, role="user", content="Hola")
    session.add(message)
    session.commit()
    session.add(
        CrisisEvent(
            user_id=user.id,
            message_id=message.id,
            risk_level="high",
            action_taken="crisis_message_sent",
        )
    )
    # La cuenta del profesional se borra, pero su ficha queda (ON DELETE SET NULL)
    professional = Professional(
        user_id=user.id, full_name="Ana", profession="psychologist"
    )
    session.add(professional)
    session.commit()
    register_relapse(session=session, user_habit_id=habit.id, note="Aposté")

    user_id, habit_id, habit_type_id = user.id, habit.id, habit.habit_type_id
    professional_id = professional.id
    conversation_id = conversation.id
    session.delete(user)
    session.commit()
    session.expire_all()

    assert count(session, UserProfile, user_id=user_id) == 0
    assert count(session, UserMemory, user_id=user_id) == 0
    assert count(session, Consent, user_id=user_id) == 0
    assert count(session, UserHabit, user_id=user_id) == 0
    assert count(session, Checkin, user_habit_id=habit_id) == 0
    assert count(session, CravingEvent, user_habit_id=habit_id) == 0
    assert count(session, Relapse, user_habit_id=habit_id) == 0
    assert count(session, Conversation, user_id=user_id) == 0
    assert count(session, ChatMessage, conversation_id=conversation_id) == 0
    assert count(session, CrisisEvent, user_id=user_id) == 0

    # Lo que no es del usuario se conserva
    remaining = session.get(Professional, professional_id)
    assert remaining is not None
    assert remaining.user_id is None
    assert session.get(HabitType, habit_type_id) is not None
    assert count(session, UserHabit, user_id=other_user.id) == 1
    assert count(session, Checkin, user_habit_id=other_habit.id) == 1


def test_deleting_chat_message_keeps_crisis_event(session: Session) -> None:
    """La retención borra mensajes; el evento de crisis queda con message_id NULL."""
    user = create_user(session)
    conversation = Conversation(user_id=user.id)
    session.add(conversation)
    session.commit()
    message = ChatMessage(conversation_id=conversation.id, role="user", content="...")
    session.add(message)
    session.commit()
    event = CrisisEvent(
        user_id=user.id,
        message_id=message.id,
        risk_level="medium",
        action_taken="escalated",
    )
    session.add(event)
    session.commit()

    session.delete(message)
    session.commit()
    session.refresh(event)
    assert event.message_id is None
