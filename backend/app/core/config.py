"""Application configuration loaded from environment variables."""

from pydantic import model_validator
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "QueueLess"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # Development-only fallback. Production requires an externally supplied key.
    SECRET_KEY: str = "change-this-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: list[str] = ["http://localhost:5173"]

    DATABASE_URL: str = "postgresql+asyncpg://queueless:queueless_password@localhost:5432/queueless_db"
    REDIS_URL: str = "redis://localhost:6379/0"
    ML_MODEL_DIR: str = "./ml_models"

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:1.5b"
    OLLAMA_TIMEOUT_SECONDS: int = 60

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.APP_ENV.lower() in {"production", "prod"}:
            if self.SECRET_KEY.startswith("change-this") or len(self.SECRET_KEY) < 32:
                raise ValueError(
                    "SECRET_KEY must be a non-default value of at least 32 characters in production."
                )
            if self.DEBUG:
                raise ValueError("DEBUG must be False in production.")
        return self

    @model_validator(mode="after")
    def validate_production_security(self):
        """Reject development security defaults in production."""
        if self.APP_ENV.strip().lower() in {"production", "prod"}:
            secret_lower = self.SECRET_KEY.strip().lower()
            placeholder_markers = ("change-this", "replace-me", "your-secret", "example")
            if (
                len(self.SECRET_KEY) < 32
                or any(marker in secret_lower for marker in placeholder_markers)
            ):
                raise ValueError(
                    "Production requires a SECRET_KEY of at least 32 characters."
                )
            if self.DEBUG:
                raise ValueError("DEBUG must be false in production.")
        return self


settings = Settings()
