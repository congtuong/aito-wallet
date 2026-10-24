import pytest

from courtpay_agents.agent.providers import create_model, PROVIDERS


class TestProviderRegistry:
    """Test the provider registry system."""

    def test_registry_has_all_providers(self):
        """Test that all expected providers are registered."""
        assert "gemini" in PROVIDERS
        assert "openai" in PROVIDERS
        assert "anthropic" in PROVIDERS
        assert "openrouter" in PROVIDERS

    def test_create_model_with_unknown_provider_raises_error(self):
        """Test that creating a model with an unknown provider raises ValueError."""
        with pytest.raises(ValueError, match="Unknown provider"):
            create_model("unknown_provider")

    def test_create_model_with_gemini_provider(self):
        """Test creating a model with the Gemini provider."""
        model = create_model("gemini")
        assert model is not None
        # The model should be a Gemini model
        assert model.__class__.__name__ == "Gemini"

    def test_create_model_with_openai_provider(self):
        """Test creating a model with the OpenAI provider."""
        model = create_model("openai")
        assert model is not None
        # The model should be an OpenAI model
        assert model.__class__.__name__ == "OpenAIChat"

    def test_create_model_with_anthropic_provider(self):
        """Test creating a model with the Anthropic provider."""
        model = create_model("anthropic")
        assert model is not None
        # The model should be a Claude model
        assert model.__class__.__name__ == "Claude"

    def test_create_model_with_openrouter_provider(self):
        """Test creating a model with the OpenRouter provider."""
        model = create_model("openrouter")
        assert model is not None
        # The model should be an OpenRouter model (OpenAILike with custom base_url)
        assert model.__class__.__name__ == "OpenAILike"

    def test_create_model_with_custom_model_id(self):
        """Test creating a model with a custom model ID."""
        model = create_model("gemini", model_id="gemini-2.5-flash-exp")
        assert model is not None
        # The model should use the custom ID

    def test_create_model_with_custom_api_key(self):
        """Test creating a model with a custom API key."""
        custom_key = "my-custom-api-key"
        model = create_model("gemini", api_key=custom_key)
        assert model is not None
        # The model should use the custom key


class TestKeyResolution:
    """Test API key resolution logic."""

    @pytest.mark.asyncio
    async def test_resolve_api_key_returns_user_key_when_present(self, db_session):
        """Test that user's encrypted key is decrypted and returned."""
        from courtpay_agents.agent.providers import resolve_api_key
        from courtpay_agents.models.user_api_key import UserApiKey
        from courtpay_agents.crypto import encrypt_key
        import uuid

        user_id = uuid.uuid4()
        encrypted_key = encrypt_key("my-user-key")

        user_key = UserApiKey(
            user_id=user_id,
            provider="gemini",
            encrypted_key=encrypted_key
        )
        db_session.add(user_key)
        await db_session.flush()

        key = await resolve_api_key(db_session, user_id, "gemini")
        assert key == "my-user-key"

    @pytest.mark.asyncio
    async def test_resolve_api_key_falls_back_to_system_key(self, db_session):
        """Test that system key is returned when user key is not present."""
        from courtpay_agents.agent.providers import resolve_api_key
        import uuid

        user_id = uuid.uuid4()
        key = await resolve_api_key(db_session, user_id, "gemini")
        assert key == "test-gemini-key"

    @pytest.mark.asyncio
    async def test_resolve_api_key_returns_none_when_no_keys_available(self, db_session):
        """Test that None is returned when neither user nor system key exists."""
        from courtpay_agents.agent.providers import resolve_api_key
        import uuid

        user_id = uuid.uuid4()
        # Use a provider with no system key set
        key = await resolve_api_key(db_session, user_id, "unknown_provider")
        assert key is None
