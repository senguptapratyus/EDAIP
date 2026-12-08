import base64
import os

import pytest

from app.core.security import SecretKeyMissingError, decrypt, encrypt


def _key() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).decode()


def test_roundtrip_and_ciphertext_hides_plaintext():
    key = _key()
    token = encrypt("warehouse-password", key)
    assert "warehouse-password" not in token
    assert decrypt(token, key) == "warehouse-password"


def test_wrong_key_is_rejected_without_leaking():
    token = encrypt("secret", _key())
    with pytest.raises(ValueError) as exc:
        decrypt(token, _key())
    assert "secret" not in str(exc.value)


def test_missing_key_fails_clearly():
    with pytest.raises(SecretKeyMissingError):
        encrypt("x", "")
