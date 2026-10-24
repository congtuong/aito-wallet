"""Cryptographic utilities for encrypting/decrypting API keys."""

from cryptography.fernet import Fernet

from courtpay_agents.config import settings


def _get_fernet() -> Fernet:
    """Get Fernet instance with system encryption key."""
    return Fernet(settings.SYSTEM_ENCRYPTION_KEY.encode())


def encrypt_key(plain: str) -> str:
    """Encrypt a plaintext API key.

    Args:
        plain: The plaintext API key to encrypt

    Returns:
        The encrypted key as a string
    """
    fernet = _get_fernet()
    encrypted = fernet.encrypt(plain.encode())
    return encrypted.decode()


def decrypt_key(encrypted: str) -> str:
    """Decrypt an encrypted API key.

    Args:
        encrypted: The encrypted API key to decrypt

    Returns:
        The decrypted plaintext key

    Raises:
        cryptography.fernet.InvalidToken: If the key cannot be decrypted
    """
    fernet = _get_fernet()
    decrypted = fernet.decrypt(encrypted.encode())
    return decrypted.decode()
