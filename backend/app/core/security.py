"""Encryption at rest for stored credentials (warehouse connections, source logins).

Fernet (AES-128-CBC + HMAC-SHA256) with the key from EDAIP_SECRET_KEY. Plaintext never leaves
this module except to the caller that needs it to open a connection.
"""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.core.settings import get_settings


class SecretKeyMissingError(RuntimeError):
    pass


def _fernet(key: str | None = None) -> Fernet:
    raw = key if key is not None else get_settings().secret_key.get_secret_value()
    if not raw:
        raise SecretKeyMissingError("EDAIP_SECRET_KEY is not set; run scripts/init_env.py")
    return Fernet(raw.encode())


def encrypt(plaintext: str, key: str | None = None) -> str:
    return _fernet(key).encrypt(plaintext.encode()).decode()


def decrypt(token: str, key: str | None = None) -> str:
    try:
        return _fernet(key).decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("credential could not be decrypted (wrong key or corrupted value)") from exc
