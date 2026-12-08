"""Decide what a file really is from its bytes (magic numbers), never from its name alone.

Unknown or dangerous content (executables, archives that aren't spreadsheets) is refused. When the
name's extension disagrees with the content, the content wins and the mismatch is reported so a
person sees it at G2.
"""

from __future__ import annotations

import io
import json
import zipfile
from dataclasses import dataclass
from typing import Literal

Kind = Literal["csv", "json", "jsonl", "xlsx", "xls", "parquet", "pdf", "png", "jpeg", "tiff"]

MIME: dict[str, str] = {
    "csv": "text/csv",
    "json": "application/json",
    "jsonl": "application/x-ndjson",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "xls": "application/vnd.ms-excel",
    "parquet": "application/vnd.apache.parquet",
    "pdf": "application/pdf",
    "png": "image/png",
    "jpeg": "image/jpeg",
    "tiff": "image/tiff",
}
TABULAR: frozenset[str] = frozenset({"csv", "json", "jsonl", "xlsx", "xls", "parquet"})
DOCUMENT: frozenset[str] = frozenset({"pdf", "png", "jpeg", "tiff"})

_EXT_ALIASES = {"jpg": "jpeg", "tif": "tiff", "ndjson": "jsonl", "tsv": "csv", "txt": "csv"}
_REFUSED = (
    (b"MZ", "Windows executable"),
    (b"\x7fELF", "Linux executable"),
    (b"\xcf\xfa\xed\xfe", "macOS executable"),
    (b"#!", "script"),
)


class UnsupportedFileError(ValueError):
    """The content is not a supported type or is refused."""


@dataclass(frozen=True)
class Detected:
    kind: Kind
    mime: str
    ext: str
    # Set when the file name's extension disagrees with the content.
    name_mismatch: str | None = None


def _ext_of(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return _EXT_ALIASES.get(ext, ext)


def _zip_kind(data: bytes) -> Kind:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = set(zf.namelist())
    except zipfile.BadZipFile as exc:
        raise UnsupportedFileError("damaged ZIP container") from exc
    if "[Content_Types].xml" in names and any(n.startswith("xl/") for n in names):
        return "xlsx"
    raise UnsupportedFileError("ZIP archives are not accepted (only .xlsx spreadsheets)")


def _text_kind(data: bytes) -> Kind:
    sample = data[:65536]
    if b"\x00" in sample:
        raise UnsupportedFileError("binary content of an unsupported type")
    text = sample.decode("utf-8", errors="replace").lstrip("﻿").strip()
    if not text:
        raise UnsupportedFileError("empty file")
    if text[0] in "[{":
        try:
            json.loads(data.decode("utf-8-sig"))
            return "json"
        except (ValueError, UnicodeDecodeError):
            pass
        lines = [ln for ln in data.decode("utf-8-sig", errors="replace").splitlines() if ln.strip()]
        try:
            if lines and all(isinstance(json.loads(ln), dict) for ln in lines[:1000]):
                return "jsonl"
        except ValueError:
            pass
    if text.lstrip().lower().startswith(("<!doctype html", "<html", "<?xml", "<svg")):
        raise UnsupportedFileError("HTML/XML documents are not accepted as data files")
    return "csv"


def detect(data: bytes, filename: str = "") -> Detected:
    if not data:
        raise UnsupportedFileError("empty file")
    for magic, label in _REFUSED:
        if data.startswith(magic):
            raise UnsupportedFileError(f"{label} content is refused")

    kind: Kind
    if data.startswith(b"%PDF-"):
        kind = "pdf"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        kind = "png"
    elif data.startswith(b"\xff\xd8\xff"):
        kind = "jpeg"
    elif data.startswith((b"II*\x00", b"MM\x00*")):
        kind = "tiff"
    elif data.startswith(b"PAR1") and data.endswith(b"PAR1"):
        kind = "parquet"
    elif data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        kind = "xls"
    elif data.startswith(b"PK\x03\x04"):
        kind = _zip_kind(data)
    else:
        kind = _text_kind(data)

    ext = "jpg" if kind == "jpeg" else "tif" if kind == "tiff" else kind
    named = _ext_of(filename)
    mismatch = None
    if named and named != kind and not (kind == "csv" and named in ("csv",)):
        mismatch = f"named .{filename.rsplit('.', 1)[-1]} but the content is {kind}"
    return Detected(kind=kind, mime=MIME[kind], ext=ext, name_mismatch=mismatch)
