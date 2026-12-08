"""PII flags: column, kind and counts only, never the values. Fake values only."""

from __future__ import annotations

from edaip_ingestion.pii import _D, _P, detect_pii, verhoeff_ok


def _with_check_digit(first11: str) -> str:
    """Make a fake 12-digit number that passes the Verhoeff check (not a real Aadhaar)."""
    inv = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]
    c = 0
    for i, ch in enumerate(reversed(first11)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return first11 + str(inv[c])


def test_verhoeff():
    fake = _with_check_digit("23456789012")
    assert verhoeff_ok(fake)
    assert not verhoeff_ok(fake[:-1] + str((int(fake[-1]) + 1) % 10))


def test_flags_each_kind_without_values():
    aadhaar = _with_check_digit("98765432101")
    rows = [
        ["asha@example.com", "+91 98765 43210", "ABCDE1234F", aadhaar, "Asha K", "Pune"],
        ["ravi@example.org", "9123456789", "PQRSX6789Z", aadhaar, "Ravi M", "Kochi"],
    ]
    cols = ["contact", "mobile", "pan_no", "uid", "customer_name", "city"]
    flags = {(f.column, f.kind) for f in detect_pii(cols, rows)}
    assert flags == {
        ("contact", "email"),
        ("mobile", "phone"),
        ("pan_no", "pan"),
        ("uid", "aadhaar"),
        ("customer_name", "person_name"),
    }
    dumped = str([f.as_dict() for f in detect_pii(cols, rows)])
    assert "asha@example.com" not in dumped and "ABCDE1234F" not in dumped


def test_twelve_digit_ids_that_fail_the_check_are_not_aadhaar():
    valid = _with_check_digit("23456789012")
    invalid = valid[:-1] + str((int(valid[-1]) + 1) % 10)
    assert not verhoeff_ok(invalid)
    assert detect_pii(["id"], [[invalid]] * 5) == []
    assert [f.kind for f in detect_pii(["id"], [[valid]] * 5)] == ["aadhaar"]


def test_country_name_is_not_a_person_name():
    assert detect_pii(["country_name", "indicator_name"], [["India", "GDP"]]) == []


def test_rare_matches_below_the_share_are_not_flagged():
    rows = [["note"]] * 9 + [["a@b.co"]]
    assert detect_pii(["comment"], rows) == []
