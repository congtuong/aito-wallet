import pytest

from courtpay_agents.crypto import encrypt_key, decrypt_key


class TestCrypto:
    """Test encryption and decryption of API keys."""

    def test_encrypt_decrypt_roundtrip(self):
        """Test that encrypting and decrypting returns the original value."""
        original = "my-secret-api-key-12345"
        encrypted = encrypt_key(original)
        decrypted = decrypt_key(encrypted)

        assert decrypted == original
        assert encrypted != original  # Encrypted value should be different

    def test_encrypt_produces_different_output_each_time(self):
        """Test that encryption produces different output each time (due to IV)."""
        original = "my-secret-api-key"
        encrypted1 = encrypt_key(original)
        encrypted2 = encrypt_key(original)

        # Due to random IV, encrypted values should differ
        assert encrypted1 != encrypted2

        # But both should decrypt to the same value
        assert decrypt_key(encrypted1) == original
        assert decrypt_key(encrypted2) == original

    def test_decrypt_invalid_string_raises_error(self):
        """Test that decrypting an invalid string raises an error."""
        with pytest.raises(Exception):
            decrypt_key("invalid-encrypted-string")


class TestUserApiKey:
    """Test UserApiKey model."""

    @pytest.mark.asyncio
    async def test_create_user_api_key(self, db_session):
        """Test creating a user API key."""
        from courtpay_agents.models.user_api_key import UserApiKey
        from courtpay_agents.crypto import encrypt_key
        import uuid

        user_id = uuid.uuid4()
        encrypted_key = encrypt_key("my-gemini-key")

        user_key = UserApiKey(
            user_id=user_id,
            provider="gemini",
            encrypted_key=encrypted_key
        )
        db_session.add(user_key)
        await db_session.flush()

        assert user_key.id is not None
        assert user_key.user_id == user_id
        assert user_key.provider == "gemini"
        assert user_key.encrypted_key == encrypted_key

    @pytest.mark.asyncio
    async def test_get_user_api_key_by_user_and_provider(self, db_session):
        """Test retrieving a user API key by user_id and provider."""
        from courtpay_agents.models.user_api_key import UserApiKey
        from courtpay_agents.crypto import encrypt_key
        from sqlalchemy import select
        import uuid

        user_id = uuid.uuid4()
        encrypted_key = encrypt_key("my-openai-key")

        user_key = UserApiKey(
            user_id=user_id,
            provider="openai",
            encrypted_key=encrypted_key
        )
        db_session.add(user_key)
        await db_session.flush()

        # Query the key back
        stmt = select(UserApiKey).where(
            UserApiKey.user_id == user_id,
            UserApiKey.provider == "openai"
        )
        result = await db_session.execute(stmt)
        retrieved_key = result.scalar_one()

        assert retrieved_key.id == user_key.id
        assert retrieved_key.user_id == user_id
        assert retrieved_key.provider == "openai"

    @pytest.mark.asyncio
    async def test_user_can_have_multiple_keys_for_different_providers(self, db_session):
        """Test that a user can have keys for multiple providers."""
        from courtpay_agents.models.user_api_key import UserApiKey
        from courtpay_agents.crypto import encrypt_key
        from sqlalchemy import select
        import uuid

        user_id = uuid.uuid4()

        gemini_key = UserApiKey(
            user_id=user_id,
            provider="gemini",
            encrypted_key=encrypt_key("gemini-key")
        )
        openai_key = UserApiKey(
            user_id=user_id,
            provider="openai",
            encrypted_key=encrypt_key("openai-key")
        )

        db_session.add_all([gemini_key, openai_key])
        await db_session.flush()

        # Query all keys for the user
        stmt = select(UserApiKey).where(UserApiKey.user_id == user_id)
        result = await db_session.execute(stmt)
        keys = result.scalars().all()

        assert len(keys) == 2
        providers = {key.provider for key in keys}
        assert providers == {"gemini", "openai"}
