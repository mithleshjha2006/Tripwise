from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str

    SECRET_KEY: str
    ALGORITHM: str = "HS256"

    GROQ_API_KEY: str
    GROQ_MODEL: str

    GROQ_SAFEGUARD_MODEL: str = "openai/gpt-oss-safeguard-20b"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8"
    )


settings = Settings()

# Preserve compatibility with existing security.py imports
SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.ALGORITHM
