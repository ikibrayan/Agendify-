"""Phase 1 data model

Modelo de datos de la fase 1 (docs/database.md). Equivale a docs/fase1_schema.sql,
salvo los datos iniciales, que carga el seed idempotente (app/seed.py) en prestart.

Generada con --autogenerate y revisada a mano:
- extensión vector, función set_updated_at() y un trigger por tabla (autogenerate
  no los detecta);
- tipos sin dependencias del código de la app (EncryptedText -> text);
- índices parciales, índices DESC y HNSW con vector_cosine_ops;
- tabla user: backfill de created_at antes del NOT NULL y server defaults.

Revision ID: 5f7f4df25483
Revises: 94db32741923
Create Date: 2026-12-04 19:35:33.316270

"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "5f7f4df25483"
down_revision = "94db32741923"
branch_labels = None
depends_on = None

# Tablas con trigger de updated_at (mismo orden que docs/fase1_schema.sql)
UPDATED_AT_TABLES = [
    "user",
    "user_profile",
    "consent",
    "professional",
    "habit_type",
    "trigger",
    "user_habit",
    "checkin",
    "craving_event",
    "relapse",
    "conversation",
    "chat_message",
    "user_memory",
    "knowledge_document",
    "knowledge_chunk",
    "crisis_event",
]

SET_UPDATED_AT_FUNCTION = """
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""


def uuid_pk() -> sa.Column:
    return sa.Column(
        "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
    )


def timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    ]


def jsonb(name: str, default: str) -> sa.Column:
    return sa.Column(
        name,
        postgresql.JSONB(astext_type=sa.Text()),
        server_default=sa.text(f"'{default}'::jsonb"),
        nullable=False,
    )


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute(SET_UPDATED_AT_FUNCTION)

    # ------------------------------------------------------------------
    # Módulo 1: identidad y consentimiento
    # ------------------------------------------------------------------

    # user (viene de la migración inicial): updated_at, NOT NULL en created_at
    # y los defaults del lado de la base.
    op.add_column(
        "user",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.execute('UPDATE "user" SET created_at = now() WHERE created_at IS NULL')
    op.alter_column(
        "user",
        "created_at",
        existing_type=postgresql.TIMESTAMP(timezone=True),
        server_default=sa.text("now()"),
        nullable=False,
    )
    op.alter_column("user", "id", server_default=sa.text("gen_random_uuid()"))
    op.alter_column("user", "is_active", server_default=sa.text("true"))
    op.alter_column("user", "is_superuser", server_default=sa.text("false"))

    op.create_table(
        "user_profile",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("alias", sa.String(length=50), nullable=False),
        sa.Column("birth_year", sa.SmallInteger(), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column(
            "timezone",
            sa.String(length=64),
            server_default=sa.text("'America/Bogota'"),
            nullable=False,
        ),
        sa.Column(
            "locale",
            sa.String(length=10),
            server_default=sa.text("'es-CO'"),
            nullable=False,
        ),
        sa.Column("onboarding_completed_at", sa.DateTime(timezone=True), nullable=True),
        *timestamps(),
        sa.CheckConstraint(
            "birth_year BETWEEN 1900 AND 2100", name="user_profile_birth_year_check"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )

    op.create_table(
        "consent",
        uuid_pk(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(length=40), nullable=False),
        sa.Column("version", sa.String(length=20), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False),
        *timestamps(),
        sa.CheckConstraint(
            "type IN ('terms', 'privacy', 'sensitive_data', 'ai_processing')",
            name="consent_type_check",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_consent_user_type",
        "consent",
        ["user_id", "type", sa.literal_column("created_at DESC")],
    )

    op.create_table(
        "professional",
        uuid_pk(),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("profession", sa.String(length=50), nullable=False),
        sa.Column("license_number", sa.String(length=50), nullable=True),
        sa.Column("specialty", sa.String(length=100), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        *timestamps(),
        sa.CheckConstraint(
            "profession IN ('psychologist', 'psychiatrist', 'social_worker')",
            name="professional_profession_check",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_professional_user", "professional", ["user_id"])

    # ------------------------------------------------------------------
    # Módulo 2: hábito y progreso
    # ------------------------------------------------------------------

    op.create_table(
        "habit_type",
        uuid_pk(),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column(
            "is_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        *timestamps(),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="habit_type_code_key"),
    )

    op.create_table(
        "trigger",
        uuid_pk(),
        # null = aplica a todos los hábitos
        sa.Column("habit_type_id", sa.Uuid(), nullable=True),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        *timestamps(),
        sa.ForeignKeyConstraint(
            ["habit_type_id"], ["habit_type.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="trigger_code_key"),
    )
    op.create_index("ix_trigger_habit_type", "trigger", ["habit_type_id"])

    op.create_table(
        "user_habit",
        uuid_pk(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("habit_type_id", sa.Uuid(), nullable=False),
        sa.Column(
            "goal",
            sa.String(length=20),
            server_default=sa.text("'quit'"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "streak_started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "baseline_weekly_spend", sa.Numeric(precision=12, scale=2), nullable=True
        ),
        sa.Column(
            "currency", sa.CHAR(length=3), server_default=sa.text("'COP'"), nullable=False
        ),
        # Cifrado en la aplicación (EncryptedText)
        sa.Column("personal_reason", sa.Text(), nullable=True),
        *timestamps(),
        sa.CheckConstraint(
            "goal IN ('quit', 'reduce')", name="user_habit_goal_check"
        ),
        sa.CheckConstraint(
            "status IN ('active', 'paused', 'completed')",
            name="user_habit_status_check",
        ),
        sa.CheckConstraint(
            "baseline_weekly_spend >= 0",
            name="user_habit_baseline_weekly_spend_check",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["habit_type_id"], ["habit_type.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_user_habit_user", "user_habit", ["user_id"])
    op.create_index("ix_user_habit_habit_type", "user_habit", ["habit_type_id"])
    # Un solo proceso activo por usuario y tipo de hábito
    op.create_index(
        "ux_user_habit_active",
        "user_habit",
        ["user_id", "habit_type_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )

    op.create_table(
        "checkin",
        uuid_pk(),
        sa.Column("user_habit_id", sa.Uuid(), nullable=False),
        # Fecha local del usuario
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("mood", sa.SmallInteger(), nullable=False),
        sa.Column("craving", sa.SmallInteger(), nullable=False),
        # Cifrado en la aplicación (EncryptedText)
        sa.Column("note", sa.Text(), nullable=True),
        *timestamps(),
        sa.CheckConstraint("mood BETWEEN 1 AND 5", name="checkin_mood_check"),
        sa.CheckConstraint("craving BETWEEN 0 AND 10", name="checkin_craving_check"),
        sa.ForeignKeyConstraint(
            ["user_habit_id"], ["user_habit.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_habit_id", "date", name="ux_checkin_per_day"),
    )

    op.create_table(
        "craving_event",
        uuid_pk(),
        sa.Column("user_habit_id", sa.Uuid(), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("intensity", sa.SmallInteger(), nullable=False),
        sa.Column("trigger_id", sa.Uuid(), nullable=True),
        sa.Column("coping_action", sa.String(length=30), nullable=True),
        sa.Column(
            "outcome",
            sa.String(length=20),
            server_default=sa.text("'unknown'"),
            nullable=False,
        ),
        jsonb("metadata", "{}"),
        *timestamps(),
        sa.CheckConstraint(
            "intensity BETWEEN 0 AND 10", name="craving_event_intensity_check"
        ),
        sa.CheckConstraint(
            "coping_action IN ('breathing', 'chat', 'call_someone', 'walk', 'other')",
            name="craving_event_coping_action_check",
        ),
        sa.CheckConstraint(
            "outcome IN ('resisted', 'relapsed', 'unknown')",
            name="craving_event_outcome_check",
        ),
        sa.ForeignKeyConstraint(
            ["user_habit_id"], ["user_habit.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["trigger_id"], ["trigger.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_craving_event_habit_time",
        "craving_event",
        ["user_habit_id", sa.literal_column("occurred_at DESC")],
    )
    op.create_index("ix_craving_event_trigger", "craving_event", ["trigger_id"])

    op.create_table(
        "relapse",
        uuid_pk(),
        sa.Column("user_habit_id", sa.Uuid(), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("amount_lost", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column(
            "currency", sa.CHAR(length=3), server_default=sa.text("'COP'"), nullable=False
        ),
        sa.Column("trigger_id", sa.Uuid(), nullable=True),
        # Cifrado en la aplicación (EncryptedText)
        sa.Column("note", sa.Text(), nullable=True),
        *timestamps(),
        sa.CheckConstraint("amount_lost >= 0", name="relapse_amount_lost_check"),
        sa.ForeignKeyConstraint(
            ["user_habit_id"], ["user_habit.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["trigger_id"], ["trigger.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_relapse_habit_time",
        "relapse",
        ["user_habit_id", sa.literal_column("occurred_at DESC")],
    )
    op.create_index("ix_relapse_trigger", "relapse", ["trigger_id"])

    # ------------------------------------------------------------------
    # Módulo 3: IA, memoria y RAG
    # ------------------------------------------------------------------

    op.create_table(
        "conversation",
        uuid_pk(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("user_habit_id", sa.Uuid(), nullable=True),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True),
        *timestamps(),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["user_habit_id"], ["user_habit.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_conversation_user_last",
        "conversation",
        ["user_id", sa.literal_column("last_message_at DESC")],
    )

    op.create_table(
        "chat_message",
        uuid_pk(),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        # Cifrado en la aplicación (EncryptedText)
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("model", sa.String(length=50), nullable=True),
        sa.Column("tokens_in", sa.Integer(), nullable=True),
        sa.Column("tokens_out", sa.Integer(), nullable=True),
        sa.Column(
            "flagged", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        *timestamps(),
        sa.CheckConstraint(
            "role IN ('user', 'assistant', 'safety')", name="chat_message_role_check"
        ),
        sa.CheckConstraint("tokens_in >= 0", name="chat_message_tokens_in_check"),
        sa.CheckConstraint("tokens_out >= 0", name="chat_message_tokens_out_check"),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["conversation.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_chat_message_conversation_time",
        "chat_message",
        ["conversation_id", "created_at"],
    )
    # Para el borrado por retención
    op.create_index("ix_chat_message_created", "chat_message", ["created_at"])

    op.create_table(
        "user_memory",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        # Cifrado en la aplicación (EncryptedText)
        sa.Column("summary", sa.Text(), nullable=True),
        jsonb("facts", "{}"),
        sa.Column(
            "messages_covered",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        *timestamps(),
        sa.CheckConstraint(
            "messages_covered >= 0", name="user_memory_messages_covered_check"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )

    op.create_table(
        "knowledge_document",
        uuid_pk(),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        # null = general
        sa.Column("habit_type_id", sa.Uuid(), nullable=True),
        sa.Column("source", sa.String(length=255), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        jsonb("metadata", "{}"),
        *timestamps(),
        sa.CheckConstraint(
            "category IN ('craving', 'relapse', 'debt', 'family', 'psychoeducation', 'crisis')",
            name="knowledge_document_category_check",
        ),
        # Un documento solo puede activarse si un profesional lo revisó
        sa.CheckConstraint(
            "NOT is_active OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="ck_document_reviewed_to_activate",
        ),
        sa.ForeignKeyConstraint(
            ["habit_type_id"], ["habit_type.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"], ["professional.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_knowledge_document_category",
        "knowledge_document",
        ["category"],
        postgresql_where=sa.text("is_active"),
    )

    op.create_table(
        "knowledge_chunk",
        uuid_pk(),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("embedding", Vector(1536), nullable=True),
        sa.Column("embedding_model", sa.String(length=50), nullable=True),
        *timestamps(),
        sa.CheckConstraint(
            "chunk_index >= 0", name="knowledge_chunk_chunk_index_check"
        ),
        sa.CheckConstraint(
            "token_count >= 0", name="knowledge_chunk_token_count_check"
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["knowledge_document.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "document_id", "chunk_index", name="ux_chunk_document_index"
        ),
    )
    # Búsqueda por similitud (RAG)
    op.create_index(
        "ix_knowledge_chunk_embedding",
        "knowledge_chunk",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )

    # ------------------------------------------------------------------
    # Módulo 4: seguridad
    # ------------------------------------------------------------------

    op.create_table(
        "crisis_event",
        uuid_pk(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("message_id", sa.Uuid(), nullable=True),
        sa.Column("risk_level", sa.String(length=10), nullable=False),
        jsonb("categories", "[]"),
        sa.Column("action_taken", sa.String(length=30), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        *timestamps(),
        sa.CheckConstraint(
            "risk_level IN ('low', 'medium', 'high')",
            name="crisis_event_risk_level_check",
        ),
        sa.CheckConstraint(
            "action_taken IN ('crisis_message_sent', 'escalated')",
            name="crisis_event_action_taken_check",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["message_id"], ["chat_message.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"], ["professional.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_crisis_event_user",
        "crisis_event",
        ["user_id", sa.literal_column("created_at DESC")],
    )
    # Cola de alertas pendientes de revisión
    op.create_index(
        "ix_crisis_event_pending",
        "crisis_event",
        ["created_at"],
        postgresql_where=sa.text("reviewed_at IS NULL"),
    )

    # ------------------------------------------------------------------
    # Triggers de updated_at en todas las tablas
    # ------------------------------------------------------------------
    for table in UPDATED_AT_TABLES:
        op.execute(
            f'CREATE TRIGGER trg_{table}_updated_at BEFORE UPDATE ON "{table}" '
            "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
        )


def downgrade():
    op.execute('DROP TRIGGER IF EXISTS trg_user_updated_at ON "user"')

    # Al borrar cada tabla se borran sus índices, restricciones y trigger
    for table in [
        "crisis_event",
        "knowledge_chunk",
        "knowledge_document",
        "user_memory",
        "chat_message",
        "conversation",
        "relapse",
        "craving_event",
        "checkin",
        "user_habit",
        "trigger",
        "habit_type",
        "professional",
        "consent",
        "user_profile",
    ]:
        op.drop_table(table)

    op.alter_column("user", "is_superuser", server_default=None)
    op.alter_column("user", "is_active", server_default=None)
    op.alter_column("user", "id", server_default=None)
    op.alter_column(
        "user",
        "created_at",
        existing_type=postgresql.TIMESTAMP(timezone=True),
        server_default=None,
        nullable=True,
    )
    op.drop_column("user", "updated_at")

    op.execute("DROP FUNCTION IF EXISTS set_updated_at()")
    op.execute("DROP EXTENSION IF EXISTS vector")
