from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent / ".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    env: str = "development"

    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str

    session_ttl_days: int = 30
    # Password given to every seeded user. Development only.
    seed_password: str = "philmera123"


settings = Settings()
