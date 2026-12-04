"""Cifrado en la aplicación de las columnas EncryptedText."""

from datetime import date
from unittest.mock import patch

import pytest
from cryptography.fernet import Fernet
from sqlmodel import Session, text

from app.core.config import settings
from app.core.encryption import DecryptionError, decrypt, encrypt
from app.models import ChatMessage, Checkin, Conversation, UserHabit, UserMemory
from tests.utils.factories import create_user, create_user_habit


def raw_value(session: Session, table: str, column: str, row_id: object) -> str:
    """Lee la columna tal como la guarda la base, sin pasar por el ORM."""
    return session.execute(
        text(
            f"SELECT {column} FROM {table} WHERE {'user_id' if table == 'user_memory' else 'id'} = :id"
        ),
        {"id": row_id},
    ).scalar_one()


def test_encrypt_decrypt_roundtrip() -> None:
    plaintext = "Quiero dejar de apostar por mi hija 💛 — ñandú"
    token = encrypt(plaintext)
    assert token != plaintext
    assert plaintext not in token
    assert decrypt(token) == plaintext


def test_same_text_encrypts_differently_each_time() -> None:
    assert encrypt("mismo texto") != encrypt("mismo texto")


def test_decrypt_with_wrong_key_fails() -> None:
    token = encrypt("secreto")
    with patch.object(settings, "DATA_ENCRYPTION_KEY", Fernet.generate_key().decode()):
        with pytest.raises(DecryptionError):
            decrypt(token)


def test_decrypt_tampered_value_fails() -> None:
    token = encrypt("secreto")
    tampered = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")
    with pytest.raises(DecryptionError):
        decrypt(tampered)


def test_encrypted_columns_store_only_ciphertext(session: Session) -> None:
    reason = "Para pagar la deuda y recuperar la confianza de mi familia"
    habit = create_user_habit(session, personal_reason=reason)
    checkin = Checkin(
        user_habit_id=habit.id,
        date=date(2026, 3, 1),
        mood=2,
        craving=8,
        note="Partido hoy",
    )
    conversation = Conversation(user_id=habit.user_id)
    session.add_all([checkin, conversation])
    session.commit()
    message = ChatMessage(
        conversation_id=conversation.id, role="user", content="Tengo ganas de apostar"
    )
    memory = UserMemory(
        user_id=habit.user_id, summary="Se arriesga los fines de semana"
    )
    session.add_all([message, memory])
    session.commit()

    for table, column, row_id, plaintext in [
        ("user_habit", "personal_reason", habit.id, reason),
        ("checkin", "note", checkin.id, "Partido hoy"),
        ("chat_message", "content", message.id, "Tengo ganas de apostar"),
        ("user_memory", "summary", habit.user_id, "Se arriesga los fines de semana"),
    ]:
        stored = raw_value(session, table, column, row_id)
        assert plaintext not in stored, f"{table}.{column} se guardó en claro"
        assert decrypt(stored) == plaintext

    # Al leer por el ORM se obtiene el texto plano
    session.expire_all()
    reloaded = session.get(UserHabit, habit.id)
    assert reloaded is not None
    assert reloaded.personal_reason == reason


def test_null_stays_null(session: Session) -> None:
    habit = create_user_habit(session)
    assert raw_value(session, "user_habit", "personal_reason", habit.id) is None
    session.expire_all()
    reloaded = session.get(UserHabit, habit.id)
    assert reloaded is not None
    assert reloaded.personal_reason is None


def test_user_email_is_not_encrypted(session: Session) -> None:
    """Solo se cifran las columnas sensibles marcadas como EncryptedText."""
    user = create_user(session)
    assert raw_value(session, '"user"', "email", user.id) == user.email
