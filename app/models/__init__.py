"""Modelos de base de datos (tablas SQLModel).

Importa aquí todos los modelos con ``table=True`` para que queden registrados en
``SQLModel.metadata`` (lo usan Alembic y las relaciones entre modelos).
"""

from sqlmodel import SQLModel

from app.models.user import User, UserBase

__all__ = ["SQLModel", "User", "UserBase"]
