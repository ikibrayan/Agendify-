"""Piezas comunes de los modelos: mixins de id/fechas y helpers de restricciones.

Convenciones (docs/database.md):
- Clave primaria UUID generada en la aplicación (la base también tiene
  ``gen_random_uuid()`` como respaldo para inserciones por SQL).
- ``created_at`` y ``updated_at`` en ``timestamptz`` (UTC) en todas las tablas. La base
  actualiza ``updated_at`` con el trigger ``set_updated_at`` en cada UPDATE.
- Estados fijos = ``varchar`` + ``StrEnum`` + ``CHECK`` (nunca enums nativos de Postgres).
"""

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, text
from sqlmodel import Field, SQLModel


def get_datetime_utc() -> datetime:
    return datetime.now(UTC)


class TimestampMixin(SQLModel):
    created_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": text("now()")},
    )
    updated_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={
            "server_default": text("now()"),
            # El trigger de la base también lo actualiza; esto mantiene el valor
            # coherente en el objeto en memoria tras un UPDATE desde el ORM.
            "onupdate": get_datetime_utc,
        },
    )


class BaseTableMixin(TimestampMixin):
    """Mixin base: ``id`` UUID + ``created_at`` + ``updated_at``.

    Las tablas 1:1 con ``user`` (``user_profile``, ``user_memory``) usan ``user_id``
    como clave primaria y heredan solo de :class:`TimestampMixin`.
    """

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        primary_key=True,
        sa_column_kwargs={"server_default": text("gen_random_uuid()")},
    )


def enum_check(table: str, column: str, enum: type[StrEnum]) -> CheckConstraint:
    """CHECK ``column IN (...)`` con los valores de un ``StrEnum``.

    El nombre sigue la convención automática de Postgres (``<tabla>_<columna>_check``),
    la misma que produce ``docs/fase1_schema.sql``.
    """
    values = ", ".join(f"'{member.value}'" for member in enum)
    return CheckConstraint(f"{column} IN ({values})", name=f"{table}_{column}_check")


def check(table: str, column: str, condition: str) -> CheckConstraint:
    """CHECK sobre una columna, con el nombre automático de Postgres."""
    return CheckConstraint(condition, name=f"{table}_{column}_check")
