"""Módulo 3b: base de conocimiento para RAG (``knowledge_document``, ``knowledge_chunk``)."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field

from app.models.base import BaseTableMixin, check, enum_check

# text-embedding-3-small
EMBEDDING_DIMENSIONS = 1536


class DocumentCategory(StrEnum):
    CRAVING = "craving"
    RELAPSE = "relapse"
    DEBT = "debt"
    FAMILY = "family"
    PSYCHOEDUCATION = "psychoeducation"
    CRISIS = "crisis"


class KnowledgeDocument(BaseTableMixin, table=True):
    """Documento revisado por un profesional. Solo los activos entran al RAG."""

    __tablename__ = "knowledge_document"
    __table_args__ = (
        enum_check("knowledge_document", "category", DocumentCategory),
        # Un documento solo puede activarse si un profesional lo revisó
        CheckConstraint(
            "NOT is_active OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="ck_document_reviewed_to_activate",
        ),
        Index(
            "ix_knowledge_document_category",
            "category",
            postgresql_where=text("is_active"),
        ),
    )

    title: str = Field(max_length=255)
    category: DocumentCategory = Field(sa_type=String(50))
    # null = general
    habit_type_id: uuid.UUID | None = Field(
        default=None, foreign_key="habit_type.id", ondelete="SET NULL"
    )
    # Origen o referencia
    source: str | None = Field(default=None, max_length=255)
    version: int = Field(default=1, sa_column_kwargs={"server_default": text("1")})
    reviewed_by: uuid.UUID | None = Field(
        default=None, foreign_key="professional.id", ondelete="SET NULL"
    )
    reviewed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    is_active: bool = Field(
        default=False, sa_column_kwargs={"server_default": text("false")}
    )
    metadata_: dict[str, Any] = Field(
        default_factory=dict,
        sa_type=JSONB,
        sa_column_kwargs={"name": "metadata", "server_default": text("'{}'::jsonb")},
    )


class KnowledgeChunk(BaseTableMixin, table=True):
    """Fragmento de un documento con su embedding.

    ``content`` no es dato personal: no se cifra. ``embedding_model`` permite cambiar de
    modelo y regenerar embeddings sin perder datos.
    """

    __tablename__ = "knowledge_chunk"
    __table_args__ = (
        check("knowledge_chunk", "chunk_index", "chunk_index >= 0"),
        check("knowledge_chunk", "token_count", "token_count >= 0"),
        UniqueConstraint("document_id", "chunk_index", name="ux_chunk_document_index"),
        # Búsqueda por similitud (RAG)
        Index(
            "ix_knowledge_chunk_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    document_id: uuid.UUID = Field(
        foreign_key="knowledge_document.id", ondelete="CASCADE"
    )
    chunk_index: int = Field(ge=0)
    content: str = Field(sa_type=Text)
    token_count: int | None = Field(default=None, ge=0)
    embedding: list[float] | None = Field(
        default=None, sa_type=Vector(EMBEDDING_DIMENSIONS)
    )
    embedding_model: str | None = Field(default=None, max_length=50)
