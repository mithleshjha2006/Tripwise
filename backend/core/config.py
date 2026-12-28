from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str

    SECRET_KEY: str
    ALGORITHM: str = "HS256"

    GROQ_API_KEY: str
    GROQ_MODEL: str

    GROQ_SAFEGUARD_MODEL: str = "openai/gpt-oss-safeguard-20b"
    GROQ_FAST_MODEL: str = "openai/gpt-oss-20b"
    GROQ_PLANNER_MODEL: str = "qwen/qwen3.8-27b"

    RESEND_API_KEY: str | None = None
    RESEND_FROM_EMAIL: str = "TripWise <onboarding@resend.dev>"
    SMTP_EMAIL: str | None = None
    SMTP_APP_PASSWORD: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8"
    )
    postgres_user: str
    postgres_password: str
    postgres_db: str

settings = Settings()

SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.ALGORITHM
