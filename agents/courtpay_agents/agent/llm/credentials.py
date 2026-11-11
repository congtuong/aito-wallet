"""Encrypted storage adapter for provider secrets."""

from __future__ import annotations

import json

from courtpay_agents.agent.llm.domain import LLMConfigError


class FernetCredentialVault:
    """Encrypt all secret provider fields as one JSON blob."""

    def __init__(self, encrypt, decrypt) -> None:
        self._encrypt = encrypt
        self._decrypt = decrypt

    def encrypt(self, credentials: dict[str, str]) -> str:
        return self._encrypt(json.dumps(credentials, sort_keys=True))

    def decrypt(self, blob: str) -> dict[str, str]:
        try:
            value = json.loads(self._decrypt(blob))
        except (TypeError, ValueError) as exc:
            raise LLMConfigError(
                "Stored provider credentials are invalid. Save them again.",
                code="invalid_llm_credentials",
            ) from exc
        if not isinstance(value, dict):
            raise LLMConfigError(
                "Stored provider credentials are invalid. Save them again.",
                code="invalid_llm_credentials",
            )
        return {str(key): str(item) for key, item in value.items()}

    def decrypt_legacy(self, key: str) -> dict[str, str]:
        """Backward-compatible single API key from the old encrypted column."""
        return {"api_key": self._decrypt(key)}
