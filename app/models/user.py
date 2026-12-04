from pydantic import EmailStr
from sqlalchemy import text
from sqlmodel import Field, SQLModel

from app.models.base import BaseTableMixin


# Shared properties
class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = Field(
        default=True, sa_column_kwargs={"server_default": text("true")}
    )
    is_superuser: bool = Field(
        default=False, sa_column_kwargs={"server_default": text("false")}
    )
    # Nunca se envía a la IA (solo el alias de user_profile)
    full_name: str | None = Field(default=None, max_length=255)


# Database model, database table inferred from class name.
# id, created_at y updated_at vienen de BaseTableMixin.
class User(UserBase, BaseTableMixin, table=True):
    hashed_password: str
