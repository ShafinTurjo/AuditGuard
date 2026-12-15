"""Field-level encryption (SRS NFR Security) for bank accounts and tax IDs."""
import hashlib
import hmac

from cryptography.fernet import Fernet
from sqlalchemy.types import Text, TypeDecorator

from app.config import settings

_fernet = Fernet(settings.fernet_key)


class EncryptedString(TypeDecorator):
    """Transparently encrypts on write / decrypts on read (Fernet = AES-128-CBC + HMAC)."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else _fernet.encrypt(value.encode()).decode()

    def process_result_value(self, value, dialect):
        return None if value is None else _fernet.decrypt(value.encode()).decode()


def blind_index(value: str | None) -> str | None:
    """Deterministic keyed hash so encrypted fields can still be matched / de-duplicated."""
    if not value:
        return None
    return hmac.new(settings.SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


def mask(value: str | None, visible: int = 4) -> str | None:
    if not value:
        return value
    return "*" * max(len(value) - visible, 0) + value[-visible:]
