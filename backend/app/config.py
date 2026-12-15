import base64
import hashlib
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_KEY = "CHANGE_THIS_TO_A_STRONG_SECRET_KEY"


class Settings(BaseSettings):
    PROJECT_NAME: str = "Autonomous Financial Compliance & Audit Copilot"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"  # development | test | production

    SECRET_KEY: str = INSECURE_DEFAULT_KEY
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    # Fernet key (urlsafe base64, 32 bytes) for field-level encryption of bank / tax IDs.
    # If empty (dev/test only) it is derived from SECRET_KEY.
    FIELD_ENCRYPTION_KEY: str = ""

    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/compliance_db"
    DB_ECHO: bool = False

    DEFAULT_CURRENCY: str = "BDT"
    DEFAULT_COUNTRY: str = "BD"
    ALLOWED_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_MB: int = 20
    MAX_INGEST_ROWS: int = 100_000
    OCR_LANGS: str = "ben+eng"

    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_WINDOW_SECONDS: int = 900

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=True, extra="ignore"
    )

    @model_validator(mode="after")
    def _validate_secrets(self) -> "Settings":
        if self.ENVIRONMENT not in {"development", "test"}:
            if self.SECRET_KEY == INSECURE_DEFAULT_KEY or len(self.SECRET_KEY) < 32:
                raise ValueError("SECRET_KEY must be set to a random value of 32+ characters")
            if not self.FIELD_ENCRYPTION_KEY:
                raise ValueError("FIELD_ENCRYPTION_KEY must be set outside development/test")
        return self

    @property
    def fernet_key(self) -> bytes:
        if self.FIELD_ENCRYPTION_KEY:
            return self.FIELD_ENCRYPTION_KEY.encode()
        return base64.urlsafe_b64encode(hashlib.sha256(self.SECRET_KEY.encode()).digest())

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
