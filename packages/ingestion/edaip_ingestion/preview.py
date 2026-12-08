"""Read-only previews of tabular content: encoding, delimiter, sheets, columns, first rows, counts.

Parsing here is a preview only. Bronze keeps the raw bytes; nothing is converted or cleaned.
Every value is read as text (no type guessing) so the preview shows exactly what is in the file.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
from charset_normalizer import from_bytes

from edaip_ingestion.detect import TABULAR, Kind

_DELIMITERS = ",;\t|"
PII_SAMPLE_ROWS = 1000


@dataclass
class TablePreview:
    name: str
    columns: list[str]
    rows: list[list[str]]
    row_count: int
    column_count: int
    # Larger in-memory sample for PII checks. Never stored.
    sample: list[list[str]] = field(default_factory=list, repr=False)


@dataclass
class Preview:
    tables: list[TablePreview] = field(default_factory=list)
    encoding: str | None = None
    delimiter: str | None = None
    sheet_names: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def row_count(self) -> int | None:
        return sum(t.row_count for t in self.tables) if self.tables else None

    @property
    def column_count(self) -> int | None:
        return max((t.column_count for t in self.tables), default=None)


def detect_encoding(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8"):
        try:
            data.decode(enc)
            return "utf-8-sig" if enc == "utf-8-sig" and data.startswith(b"\xef\xbb\xbf") else "utf-8"
        except UnicodeDecodeError:
            continue
    best = from_bytes(data[:1_000_000]).best()
    return best.encoding if best is not None else "latin-1"


def detect_delimiter(text: str) -> str:
    sample = "\n".join(text.splitlines()[:50])
    try:
        return csv.Sniffer().sniff(sample, delimiters=_DELIMITERS).delimiter
    except csv.Error:
        # Sniffer gives up on one-column files and some quoted files: pick the most consistent one.
        lines = [ln for ln in sample.splitlines() if ln.strip()][:20]
        best, best_score = ",", 0.0
        for d in _DELIMITERS:
            counts = [ln.count(d) for ln in lines]
            if counts and min(counts) > 0:
                score = min(counts) / (max(counts) or 1) * min(counts)
                if score > best_score:
                    best, best_score = d, score
        return best


def _frame_preview(name: str, df: pd.DataFrame, n: int) -> TablePreview:
    # pandas 3: astype(str) gives the str dtype, which keeps missing values as NaN (not the text "nan").
    df = df.astype(str).fillna("")
    return TablePreview(
        name=name,
        columns=[str(c) for c in df.columns],
        rows=df.head(n).values.tolist(),
        row_count=len(df),
        column_count=len(df.columns),
        sample=df.head(PII_SAMPLE_ROWS).values.tolist(),
    )


def preview(data: bytes, kind: Kind, n: int = 50) -> Preview:
    if kind not in TABULAR:
        return Preview(notes=[f"{kind} is a document; its text comes from the OCR stage"])
    p = Preview()
    if kind == "csv":
        p.encoding = detect_encoding(data)
        text = data.decode(p.encoding, errors="replace")
        p.delimiter = detect_delimiter(text)
        df = pd.read_csv(
            io.StringIO(text), sep=p.delimiter, dtype=str, keep_default_na=False, on_bad_lines="warn"
        )
        p.tables.append(_frame_preview("data", df, n))
    elif kind in ("json", "jsonl"):
        p.encoding = detect_encoding(data)
        text = data.decode(p.encoding, errors="replace")
        records: Any = (
            [json.loads(ln) for ln in text.splitlines() if ln.strip()]
            if kind == "jsonl"
            else json.loads(text)
        )
        if isinstance(records, dict):
            # Common API shape: one key holding the list of records.
            lists = [k for k, v in records.items() if isinstance(v, list)]
            if len(lists) == 1:
                p.notes.append(f"records read from key '{lists[0]}'")
                records = records[lists[0]]
            else:
                records = [records]
        if isinstance(records, list) and len(records) == 2 and isinstance(records[1], list):
            # World Bank API shape: [paging metadata, records].
            p.notes.append("records read from the second element (API paging metadata first)")
            records = records[1]
        df = pd.json_normalize(records, sep=".") if isinstance(records, list) else pd.DataFrame()
        if any("." in str(c) for c in df.columns):
            p.notes.append("nested keys flattened with '.' (preview only; Bronze keeps the original JSON)")
        p.tables.append(_frame_preview("data", df, n))
    elif kind in ("xlsx", "xls"):
        engine = "openpyxl" if kind == "xlsx" else "xlrd"
        sheets = pd.read_excel(
            io.BytesIO(data), sheet_name=None, dtype=str, keep_default_na=False, engine=engine
        )
        p.sheet_names = [str(s) for s in sheets]
        for name, df in sheets.items():
            p.tables.append(_frame_preview(str(name), df, n))
    elif kind == "parquet":
        df = pd.read_parquet(io.BytesIO(data))
        p.tables.append(_frame_preview("data", df, n))
    return p
