from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://app:password@localhost:5432/badminton"  # pragma: allowlist secret
    # JWT secrets are required. No defaults — the process must fail to boot
    # if env vars are missing rather than silently signing tokens with a
    # publicly known value. Docker-compose is responsible for injecting them.
    JWT_SECRET: str = Field(min_length=32)
    REFRESH_JWT_SECRET: str = Field(min_length=32)
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 10080
    # Ghost portal JWT TTL — separate from JWT_EXPIRE_MINUTES so a
    # bump of either knob is a deliberate one-line change. 8h covers
    # a typical evening of badminton without re-auth.
    GHOST_JWT_EXPIRE_MINUTES: int = 480
    # Comma-separated list of allowed CORS origins. Required at boot so a
    # missing or wildcard config can't silently leak in production.
    CORS_ORIGINS: str = Field(min_length=1)
    TELEGRAM_BOT_TOKEN: str | None = None
    FRONTEND_URL: str = "http://localhost:3000"
    # Shared secret for service-to-service calls (the MCP server calls
    # backend as an internal service). Optional: when it is not set the
    # service-auth path is disabled and only JWT callers are accepted.
    # The secret proves *who* is calling; the acting member is still
    # re-validated against the database by ``app.shared.service_auth``.
    SERVICE_API_KEY: str | None = None
    # Google OAuth — optional. Leave CLIENT_ID/SECRET blank to disable
    # the /api/auth/google/* endpoints (they return 503 if missing).
    GOOGLE_CLIENT_ID: str | None = None
    GOOGLE_CLIENT_SECRET: str | None = None
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/auth/google/callback"
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    EMAIL_ENABLED: bool = False
    EMAIL_FROM: str = "noreply@example.com"
    # Networks whose requests may carry a trusted ``X-Forwarded-For``
    # header. The API is served through nginx, so the peer address is the
    # proxy — the real client address is read from the header, but only
    # when the peer is one of these networks. Empty means "trust nobody"
    # and the peer address is used as-is.
    TRUSTED_PROXY_CIDRS: str = "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
    # Dev/test convenience: log email verification codes to stdout so an
    # automated run can read the code from the container logs instead of a
    # real mailbox. Never enable this outside local/dev environments.
    EMAIL_LOG_CODES: bool = False
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_USE_TLS: bool = True
    RESET_PASSWORD_TOKEN_EXPIRE_MINUTES: int = 30

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


try:
    settings = Settings()
except ValidationError as exc:
    missing = [
        ".".join(str(p) for p in err["loc"])
        for err in exc.errors()
        if err["type"] in ("missing", "string_too_short")
    ]
    raise SystemExit(
        "FATAL: required env vars are not set. "
        "Set the following before booting (docker-compose env_file / .env): "
        + ", ".join(sorted(set(missing)))
    ) from exc


settings = Settings()
