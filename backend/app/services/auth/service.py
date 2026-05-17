import secrets
import uuid
from sqlalchemy.ext.asyncio import AsyncSession


from app.auth.jwt import create_token, verify_token
from app.auth.password import hash_password, verify_password
from app.config import settings
from app.models.user import User
from app.services.members.service import MemberService
from app.shared.repository import RepositoryProtocol


class AuthService:
    def __init__(self, repository: RepositoryProtocol[User], db: AsyncSession):
        self._repository = repository
        self._db = db
        self._member_service = MemberService(db)

    async def register(
        self,
        email: str,
        password: str,
        name: str,
        phone: str | None = None,
    ) -> User:
        # Check if email already exists
        existing = await self._repository.get_all(email=email)
        if existing:
            raise ValueError(f"Email {email} is already registered")

        # Hash password and create user
        password_hash = hash_password(password)
        user = await self._repository.create(
            email=email,
            password_hash=password_hash,
            name=name,
            phone=phone,
            webhook_secret=secrets.token_urlsafe(24),
        )

        # Auto-link ghost members if phone is provided
        if phone:
            await self._member_service.auto_link_ghost(user.id, phone, name)

        return user

    async def login(self, email: str, password: str) -> dict[str, str]:
        # Find user by email
        users = await self._repository.get_all(email=email)
        if not users:
            raise ValueError("Invalid credentials")

        user = users[0]
        if not verify_password(password, user.password_hash):
            raise ValueError("Invalid credentials")

        return {
            "access_token": create_token(str(user.id), token_type="access"),
            "refresh_token": create_token(
                str(user.id),
                minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
                token_type="refresh",
            ),
        }

    async def refresh(self, refresh_token: str) -> dict[str, str]:
        try:
            payload = verify_token(refresh_token, expected_type="refresh")
            user_id = payload["sub"]
        except Exception:
            raise ValueError("Invalid refresh token")

        return {
            "access_token": create_token(user_id, token_type="access"),
            "refresh_token": create_token(
                user_id,
                minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
                token_type="refresh",
            ),
        }

    async def get_current_user(self, token: str) -> User:
        try:
            payload = verify_token(token)
            user_id = uuid.UUID(payload["sub"])
        except Exception:
            raise ValueError("Invalid token")

        user = await self._repository.get_by_id(user_id)
        if user is None:
            raise ValueError("User not found")

        return user

    async def update_bank_account(
        self,
        user_id: uuid.UUID,
        *,
        bank_bin: str | None,
        bank_account_number: str | None,
        bank_account_name: str | None,
    ) -> User:
        normalized = {
            "bank_bin": self._normalize_optional_string(bank_bin),
            "bank_account_number": self._normalize_optional_string(bank_account_number),
            "bank_account_name": self._normalize_optional_string(bank_account_name),
        }

        provided = [value is not None for value in normalized.values()]
        if any(provided) and not all(provided):
            raise ValueError("Bank account config must be complete")

        user = await self._repository.update(user_id, **normalized)
        if user is None:
            raise ValueError("User not found")
        return user

    @staticmethod
    def _normalize_optional_string(value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None

    async def get_webhook_secret(self, user_id: uuid.UUID) -> str | None:
        """Get the webhook secret for a user."""
        user = await self._repository.get_by_id(user_id)
        if not user:
            raise ValueError("User not found")
        return user.webhook_secret

    async def regenerate_webhook_secret(self, user_id: uuid.UUID) -> str:
        """Regenerate the webhook secret for a user."""
        new_secret = secrets.token_urlsafe(24)
        user = await self._repository.update(user_id, webhook_secret=new_secret)
        if user is None:
            raise ValueError("User not found")
        return new_secret
