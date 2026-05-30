from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    db_user: str = Field(...)
    db_password: str = Field(...)
    db_host: str = Field(...)
    db_port: int = Field(...)
    db_name: str = Field(...)


    secret_key: str = Field(...)
    algorithm: str = Field(...)
    access_token_expire_minutes: int = Field(...)

    admin_password: str = Field(...)
    admin_username: str = Field(...)
    admin_email: str = Field(...)
    admin_full_name: str = Field(...)

    redis_url: str = Field(...)

    model_config = SettingsConfigDict(
        env_file=BASE_DIR/".env",
        case_sensitive=False
    )

    @property
    def db_url(self):
        return f"postgresql+asyncpg://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"


settings = Settings()

