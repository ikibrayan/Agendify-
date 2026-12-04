"""Cifrado de datos sensibles en la aplicación (Ley 1581 de 2012).

Las columnas ``EncryptedText`` guardan en la base solo texto cifrado con Fernet
(AES-128-CBC + HMAC-SHA256, con IV aleatorio por valor) usando ``DATA_ENCRYPTION_KEY``.
La base nunca ve el texto plano.
"""

from functools import lru_cache
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import Dialect, Text
from sqlalchemy.types import TypeDecorator

from app.core.config import settings


class DecryptionError(Exception):
    """El valor no se pudo descifrar (clave incorrecta o dato corrupto)."""


@lru_cache
def _fernet(key: str) -> Fernet:
    return Fernet(key.encode())


def get_fernet() -> Fernet:
    return _fernet(settings.DATA_ENCRYPTION_KEY)


def encrypt(plaintext: str) -> str:
    return get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt(token: str) -> str:
    try:
        return get_fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise DecryptionError(
            "No se pudo descifrar el valor: clave incorrecta o dato corrupto"
        ) from exc


class EncryptedText(TypeDecorator[str]):
    """Columna ``text`` que se cifra al guardar y se descifra al leer.

    No se puede filtrar ni ordenar por su contenido (cada cifrado es distinto).
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Dialect) -> str | None:
        if value is None:
            return None
        return encrypt(str(value))

    def process_result_value(self, value: Any, dialect: Dialect) -> str | None:
        if value is None:
            return None
        return decrypt(value)
