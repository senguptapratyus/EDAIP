import logging

from app.core.logging import RedactingFilter
from app.core.redaction import MASK, redact, redact_text


def test_connection_string_password_is_masked():
    text = "connect failed: postgresql+psycopg://edaip:s3cr3t-Pa55@postgres:5432/edaip"
    out = redact_text(text)
    assert "s3cr3t-Pa55" not in out
    assert "postgresql+psycopg://edaip:***@postgres:5432/edaip" in out


def test_api_keys_and_tokens_are_masked():
    samples = [
        "Authorization: Bearer abc.def-ghi_jkl",
        "key gsk_ABCDEFGHIJKLMNOPQRSTUV123",
        "openai sk-proj-ABCDEFGHIJKLMNOPQRST",
        "aws AKIAABCDEFGHIJKLMNOP",
        "neon npg_RH4tS6KTciYv",
        "password=hunter2 user=bob",
    ]
    for s in samples:
        out = redact_text(s)
        for secret in ("abc.def-ghi_jkl", "gsk_ABCDEF", "sk-proj-ABC", "AKIAABCD", "npg_RH4t", "hunter2"):
            assert secret not in out, (s, out)


def test_structured_redaction_masks_secret_keys_at_any_depth():
    data = {
        "host": "db.example.com",
        "password": "hunter2",
        "nested": {"api_key": "abc", "items": [{"token": "t"}, {"note": "uri postgres://u:p4ss@h/db"}]},
    }
    out = redact(data)
    assert out["host"] == "db.example.com"
    assert out["password"] == MASK
    assert out["nested"]["api_key"] == MASK
    assert out["nested"]["items"][0]["token"] == MASK
    assert "p4ss" not in out["nested"]["items"][1]["note"]
    assert data["password"] == "hunter2", "input must not be modified"


def test_log_records_are_redacted():
    record = logging.LogRecord(
        "t", logging.INFO, __file__, 1, "dsn=%s", ("postgresql://u:topsecret@h/db",), None
    )
    RedactingFilter().filter(record)
    assert "topsecret" not in record.getMessage()
