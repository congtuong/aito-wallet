from pydantic import Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://app:password@localhost:5432/badminton"  # pragma: allowlist secret
    # JWT secrets are required. No defaults — the process must fail to boot
    # if env vars are missing rather than silently signing tokens with a
    # publicly known value. Docker-compose is responsible for injecting them.
    JWT_SECRET: str = Field(min_length=32)
    # Signs outbound action links (email/Telegram buttons). Optional: without
    # it the servers still boot, notifications keep their deep link, and no
    # action buttons are minted. Set it (>=32 chars) to enable the buttons;
    # keep it stable, rotating it invalidates every outstanding link.
    ACTION_TOKEN_SECRET: str | None = Field(default=None, min_length=32)

    @field_validator("ACTION_TOKEN_SECRET", mode="before")
    @classmethod
    def _blank_action_secret(cls, value):
        """An empty line in .env means "not configured", not a short secret."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    REFRESH_JWT_SECRET: str = Field(min_length=32)
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440
    # 30 days. The refresh token is one-time-use and rotated on every refresh,
    # and the frontend mirrors the access token into a cookie with the same
    # 30-day lifetime so a browser restart does not strand a live session on
    # the login page. Keep the two in step.
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 43200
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
    # Bound every cache round-trip. Without a timeout a paused/unreachable
    # Redis parks the request (and its pooled DB connection) for the OS TCP
    # timeout; fifteen of those exhaust the pool and the whole API 500s.
    REDIS_SOCKET_TIMEOUT_SECONDS: float = 1.0
    # DB pool. The defaults are the SQLAlchemy ones, named here so an
    # operator can tune them and so the code reads intent instead of magic.
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT_SECONDS: int = 30
    # Recycle before Postgres's idle cutoff and re-validate on checkout, so a
    # database restart cannot leave dead connections in the pool.
    DB_POOL_RECYCLE_SECONDS: int = 1800
    EMAIL_ENABLED: bool = False
    EMAIL_FROM: str = "noreply@example.com"
    # Shared secret nginx sends as ``X-Proxy-Auth`` together with the
    # resolved client address. The API trusts a forwarded address only when
    # this matches, so a client cannot choose its own rate-limit bucket even
    # if it reaches the backend directly. Empty means "trust no forwarded
    # address" (fail closed); generate one with ``openssl rand -hex 32``.
    PROXY_AUTH_TOKEN: str = ""
    # Optional extra guard: accept the forwarded address only when the socket
    # peer also belongs to one of these CIDRs. Empty means "no CIDR check"
    # (the token alone is the trust anchor). Narrow this to the proxy network
    # when the backend can be reached from more than one network.
    TRUSTED_PROXY_CIDRS: str = ""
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
