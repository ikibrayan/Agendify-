"""Datos iniciales de los catálogos ``habit_type`` y ``trigger`` (docs/database.md).

Idempotente: usa ``INSERT ... ON CONFLICT (code) DO NOTHING``, así que se puede correr
en cada arranque (``scripts/prestart.sh``) sin duplicar ni pisar cambios hechos a mano
(por ejemplo, habilitar ``alcohol`` desde Adminer).

Uso:  python app/seed.py
"""

import logging
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, col, select

from app.core.db import engine
from app.models import HabitType, Trigger

logger = logging.getLogger(__name__)

# (code, name, is_enabled). En la fase 1 solo está habilitado gambling.
HABIT_TYPES: list[tuple[str, str, bool]] = [
    ("gambling", "Apuestas", True),
    ("alcohol", "Alcohol", False),
    ("tobacco", "Cigarrillo", False),
]

# (code, name, habit_type code o None = aplica a todos). Los códigos son estables.
TRIGGERS: list[tuple[str, str, str | None]] = [
    ("stress", "Estrés", None),
    ("boredom", "Aburrimiento", None),
    ("loneliness", "Soledad", None),
    ("argument", "Discusión o conflicto", None),
    ("payday", "Quincena o pago", None),
    ("alcohol_use", "Consumo de alcohol", None),
    ("football_match", "Partido de fútbol", "gambling"),
    ("betting_ads", "Publicidad de apuestas", "gambling"),
    ("chasing_losses", "Querer recuperar lo perdido", "gambling"),
    ("friends_betting", "Amigos apostando", "gambling"),
]


def seed_catalogs(session: Session) -> None:
    """Inserta los catálogos que falten. No modifica filas existentes."""
    habit_rows: list[dict[str, Any]] = [
        {"code": code, "name": name, "is_enabled": is_enabled}
        for code, name, is_enabled in HABIT_TYPES
    ]
    session.connection().execute(
        insert(HabitType)
        .values(habit_rows)
        .on_conflict_do_nothing(index_elements=["code"])
    )

    habit_type_ids = dict(
        session.exec(select(col(HabitType.code), col(HabitType.id))).all()
    )
    trigger_rows: list[dict[str, Any]] = [
        {
            "code": code,
            "name": name,
            "habit_type_id": habit_type_ids[habit_code] if habit_code else None,
        }
        for code, name, habit_code in TRIGGERS
    ]
    session.connection().execute(
        insert(Trigger)
        .values(trigger_rows)
        .on_conflict_do_nothing(index_elements=["code"])
    )
    session.commit()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    logger.info("Seeding catalogs (habit_type, trigger)")
    with Session(engine) as session:
        seed_catalogs(session)
    logger.info("Catalogs seeded")


if __name__ == "__main__":
    main()
