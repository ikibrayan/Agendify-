"""Módulo 1: identidad y consentimiento (``user_profile``, ``consent``, ``professional``).

El modelo ``User`` de la plantilla vive en ``app/models/user.py``.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Index, SmallInteger, String, text
from sqlmodel import Field

from app.models.base import BaseTableMixin, TimestampMixin, check, enum_check


class ConsentType(StrEnum):
    TERMS = "terms"
    PRIVACY = "privacy"
    SENSITIVE_DATA = "sensitive_data"
    AI_PROCESSING = "ai_processing"


class Profession(StrEnum):
    PSYCHOLOGIST = "psychologist"
    PSYCHIATRIST = "psychiatrist"
    SOCIAL_WORKER = "social_worker"


class UserProfile(TimestampMixin, table=True):
    """Perfil 1:1 con ``user``.

    La regla "mayor de 18 años" depende de la fecha actual, así que se valida en la
    aplicación al registrarse; la base solo acota el rango del año.
    """

    __tablename__ = "user_profile"
    __table_args__ = (
        check("user_profile", "birth_year", "birth_year BETWEEN 1900 AND 2100"),
    )

    user_id: uuid.UUID = Field(
        foreign_key="user.id", primary_key=True, ondelete="CASCADE"
    )
    # Nombre que ve la IA
    alias: str = Field(max_length=50)
    birth_year: int = Field(sa_type=SmallInteger)
    city: str | None = Field(default=None, max_length=100)
    timezone: str = Field(
        default="America/Bogota",
        max_length=64,
        sa_column_kwargs={"server_default": text("'America/Bogota'")},
    )
    locale: str = Field(
        default="es-CO",
        max_length=10,
        sa_column_kwargs={"server_default": text("'es-CO'")},
    )
    onboarding_completed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )


class Consent(BaseTableMixin, table=True):
    """Registro de consentimientos: solo inserción, nunca se edita.

    El consentimiento vigente es el último registro por (user_id, type).
    """

    __table_args__ = (
        enum_check("consent", "type", ConsentType),
        Index("ix_consent_user_type", "user_id", "type", text("created_at DESC")),
    )

    user_id: uuid.UUID = Field(foreign_key="user.id", ondelete="CASCADE")
    type: ConsentType = Field(sa_type=String(40))
    # Versión del texto aceptado
    version: str = Field(max_length=20)
    # true = acepta, false = retira
    granted: bool


class Professional(BaseTableMixin, table=True):
    __table_args__ = (
        enum_check("professional", "profession", Profession),
        Index("ix_professional_user", "user_id"),
    )

    # Cuenta en el sistema, si la tiene
    user_id: uuid.UUID | None = Field(
        default=None, foreign_key="user.id", ondelete="SET NULL"
    )
    full_name: str = Field(max_length=255)
    profession: Profession = Field(sa_type=String(50))
    # Tarjeta profesional
    license_number: str | None = Field(default=None, max_length=50)
    specialty: str | None = Field(default=None, max_length=100)
    is_active: bool = Field(
        default=True, sa_column_kwargs={"server_default": text("true")}
    )
