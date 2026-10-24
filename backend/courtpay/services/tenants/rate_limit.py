import uuid
from courtpay.services.cache.service import CacheService


class JoinRateLimiter:
    PREFIX = "join_attempts:"
    MAX_ATTEMPTS = 10
    WINDOW_SECONDS = 3600  # 1 hour (3600 seconds)

    def __init__(self, cache: CacheService):
        self.cache = cache

    async def check_and_increment(self, user_id: uuid.UUID) -> tuple[bool, int]:
        """
        Check if the user is allowed to make another join attempt, and increment the counter.
        Returns a tuple of (is_allowed, remaining_attempts).
        """
        key = f"{self.PREFIX}{user_id}"
        current = await self.cache.get(key)

        current_count = int(current) if current is not None else 0

        if current_count >= self.MAX_ATTEMPTS:
            return False, 0

        new_count = current_count + 1
        await self.cache.set(key, new_count, expire=self.WINDOW_SECONDS)

        remaining = self.MAX_ATTEMPTS - new_count
        return True, remaining

    async def reset(self, user_id: uuid.UUID) -> None:
        """Reset the rate limit counter for a user (e.g. after successful join)."""
        key = f"{self.PREFIX}{user_id}"
        await self.cache.delete(key)
