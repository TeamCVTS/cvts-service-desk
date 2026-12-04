from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    APP_ENV: str = "local"
    APP_CORS_ORIGINS: str = "http://localhost:5173"
    APP_WEB_URL: str = "http://localhost:5173"
    DATABASE_URL: str
    SUPABASE_URL: str
    SUPABASE_SERVICE_KEY: str
    SUPABASE_JWT_SECRET: str

    # Transactional email settings: "disabled" | "log" | "smtp" | "resend"
    EMAIL_PROVIDER: str = "disabled"
    EMAIL_FROM: str = "CVTS Service Desk <noreply@example.com>"
    EMAIL_API_KEY: str | None = None


    # --- AI Assist ---
    ASSISTANT_PROVIDER: str = "disabled"
    ASSISTANT_MODEL: str = "gpt-4o-mini"
    OPENAI_API_KEY: str = ""

    # SMTP settings (used when EMAIL_PROVIDER == "smtp")
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_USE_TLS: bool = True

        # Email-to-ticket intake (reads the support mailbox over IMAP)
    INTAKE_SECRET: str = ""            # empty = feature switched off
    INTAKE_TENANT_ID: str = ""         # tenant that receives the tickets
    INTAKE_SEND_ACK: bool = True       # send "ticket logged" email to the sender
    INTAKE_LOOKBACK_DAYS: int = 3      # how far back each poll looks
    INTAKE_MAX_PER_POLL: int = 10      # messages handled per poll
    INTAKE_IGNORE_SENDERS: str = ""    # comma-separated domains or addresses to never turn into tickets
    IMAP_HOST: str = ""
    IMAP_PORT: int = 993
    IMAP_USERNAME: str = ""
    IMAP_PASSWORD: str = ""
    IMAP_FOLDER: str = "INBOX"
    
    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.APP_CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
