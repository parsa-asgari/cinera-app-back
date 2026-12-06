from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "development"

    db_host: str = "localhost"
    db_port: int = 5433
    db_name: str = "cinera"
    db_user: str = "cinera"
    db_password: str = "cinera"

    session_ttl_days: int = 30
    # Password given to every seeded user. Development only.
    seed_password: str = "philmera123"


settings = Settings()
