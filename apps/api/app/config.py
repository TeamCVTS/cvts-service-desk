# te

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    APP_ENV: str = "local"
    APP_CORS_ORIGINS: str = "http://localhost:5173"

    DATABASE_URL: str
    SUPABASE_URL: str
    SUPABASE_SERVICE_KEY: str
    SUPABASE_JWT_SECRET: str
    ATTACHMENT_ROOT: str = "./.attachments"
    # Platform break-glass: upper bound a platform admin may request (hard DB cap is 8h).
    BREAK_GLASS_MAX_MINUTES: int = 120
    # In-process automatic-closure scheduler. 0 = disabled (use `python -m app.jobs.auto_close`
    # from cron / a scheduled function instead). Safe with several instances (advisory lock).
    AUTO_CLOSE_INTERVAL_SECONDS: int = 0

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.APP_CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()