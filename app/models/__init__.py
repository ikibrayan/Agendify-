"""Modelos de base de datos (tablas SQLModel), un archivo por dominio.

Importa aquí todos los modelos con ``table=True`` para que queden registrados en
``SQLModel.metadata`` (lo usan Alembic y las relaciones entre modelos).
Especificación: docs/database.md.
"""

from sqlmodel import SQLModel

from app.models.ai import ChatMessage, Conversation, MessageRole, UserMemory
from app.models.habits import HabitGoal, HabitStatus, HabitType, Trigger, UserHabit
from app.models.identity import (
    Consent,
    ConsentType,
    Profession,
    Professional,
    UserProfile,
)
from app.models.knowledge import (
    EMBEDDING_DIMENSIONS,
    DocumentCategory,
    KnowledgeChunk,
    KnowledgeDocument,
)
from app.models.safety import CrisisAction, CrisisEvent, RiskLevel
from app.models.tracking import (
    Checkin,
    CopingAction,
    CravingEvent,
    CravingOutcome,
    Relapse,
)
from app.models.user import User, UserBase

__all__ = [
    "EMBEDDING_DIMENSIONS",
    "ChatMessage",
    "Checkin",
    "Consent",
    "ConsentType",
    "Conversation",
    "CopingAction",
    "CravingEvent",
    "CravingOutcome",
    "CrisisAction",
    "CrisisEvent",
    "DocumentCategory",
    "HabitGoal",
    "HabitStatus",
    "HabitType",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "MessageRole",
    "Profession",
    "Professional",
    "Relapse",
    "RiskLevel",
    "SQLModel",
    "Trigger",
    "User",
    "UserBase",
    "UserHabit",
    "UserMemory",
    "UserProfile",
]
