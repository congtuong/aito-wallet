from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://app:password@localhost:5432/badminton"
    JWT_SECRET: str = "dev-secret"
    REFRESH_JWT_SECRET: str = "refresh-dev-secret"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 days
    CORS_ORIGINS: str = "http://localhost:3000"
    TELEGRAM_BOT_TOKEN: str | None = None
    FRONTEND_URL: str = "http://localhost:3000"
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    AUTO_CREATE_TABLES: bool = True

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


settings = Settings()
