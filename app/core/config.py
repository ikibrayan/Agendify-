import warnings
from pathlib import Path
from typing import Annotated, Any, Literal, Self

from cryptography.fernet import Fernet
from pydantic import (
    BeforeValidator,
    EmailStr,
    HttpUrl,
    PostgresDsn,
    computed_field,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Raíz del repositorio (donde viven .env, pyproject.toml, etc.)
BASE_DIR = Path(__file__).resolve().parents[2]

# Clave de ejemplo de .env.example (base64 de "changethis" * 3 + "!!"): válida para
# Fernet, pero pública. Igual que "changethis", solo se tolera en desarrollo.
EXAMPLE_DATA_ENCRYPTION_KEY = "Y2hhbmdldGhpc2NoYW5nZXRoaXNjaGFuZ2V0aGlzISE="


def parse_cors(value: Any) -> list[str] | Any:
    """Acepta una lista separada por comas ("http://a,http://b") o una lista JSON."""
    if isinstance(value, str) and not value.startswith("["):
        return [origin.strip() for origin in value.split(",") if origin.strip()]
    return value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # .env en la raíz de este repositorio, independiente del directorio actual
        env_file=BASE_DIR / ".env",
        env_ignore_empty=True,
        extra="ignore",
    )
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str
    # 60 minutes * 24 hours * 8 days = 8 days
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8
    # Orígenes permitidos por CORS (separados por comas). Vacío = CORS desactivado.
    BACKEND_CORS_ORIGINS: Annotated[
        list[str], NoDecode, BeforeValidator(parse_cors)
    ] = []
    # URL del cliente (web o app) a la que apuntan los enlaces de los correos
    CLIENT_URL: str = "http://localhost:3000"
    FASTAPI_ENV: Literal["development"] | None = None

    PROJECT_NAME: str
    SENTRY_DSN: HttpUrl | None = None
    DATABASE_URL: PostgresDsn

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _use_psycopg_driver(cls, value: str | PostgresDsn) -> str:
        database_url = str(value)
        for scheme in ("postgres://", "postgresql://"):
            if database_url.startswith(scheme):
                return database_url.replace(scheme, "postgresql+psycopg://", 1)
        return database_url

    SMTP_TLS: bool = True
    SMTP_SSL: bool = False
    SMTP_PORT: int = 587
    SMTP_HOST: str | None = None
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    EMAILS_FROM_EMAIL: EmailStr | None = None
    EMAILS_FROM_NAME: str | None = None

    @model_validator(mode="after")
    def _set_default_emails_from(self) -> Self:
        if not self.EMAILS_FROM_NAME:
            self.EMAILS_FROM_NAME = self.PROJECT_NAME
        return self

    EMAIL_RESET_TOKEN_EXPIRE_HOURS: int = 48

    @computed_field  # type: ignore[prop-decorator]
    @property
    def emails_enabled(self) -> bool:
        return bool(self.SMTP_HOST and self.EMAILS_FROM_EMAIL)

    EMAIL_TEST_USER: EmailStr = "test@example.com"
    FIRST_SUPERUSER: EmailStr
    FIRST_SUPERUSER_PASSWORD: str

    # Clave Fernet (32 bytes en base64 url-safe) para las columnas EncryptedText.
    # Si se pierde, los datos cifrados no se pueden recuperar.
    DATA_ENCRYPTION_KEY: str

    @field_validator("DATA_ENCRYPTION_KEY")
    @classmethod
    def _validate_data_encryption_key(cls, value: str) -> str:
        try:
            Fernet(value.encode())
        except ValueError:
            raise ValueError(
                "DATA_ENCRYPTION_KEY must be 32 url-safe base64-encoded bytes. "
                'Generate one with: python -c "from cryptography.fernet import '
                'Fernet; print(Fernet.generate_key().decode())"'
            )
        return value

    def _check_default_secret(self, var_name: str, value: str | None) -> None:
        if value in ("changethis", EXAMPLE_DATA_ENCRYPTION_KEY):
            message = (
                f"The value of {var_name} is the insecure example value, "
                "for security, please change it, at least for deployments."
            )
            if self.FASTAPI_ENV == "development":
                warnings.warn(message, stacklevel=1)
            else:
                raise ValueError(message)

    @model_validator(mode="after")
    def _enforce_non_default_secrets(self) -> Self:
        self._check_default_secret("SECRET_KEY", self.SECRET_KEY)
        for host in self.DATABASE_URL.hosts():
            self._check_default_secret("DATABASE_URL password", host["password"])
        self._check_default_secret(
            "FIRST_SUPERUSER_PASSWORD", self.FIRST_SUPERUSER_PASSWORD
        )
        self._check_default_secret("DATA_ENCRYPTION_KEY", self.DATA_ENCRYPTION_KEY)

        return self


settings = Settings()  # type: ignore # ty: ignore[unused-ignore-comment]
