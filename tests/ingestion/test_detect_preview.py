"""File type by content, sniffing and read-only previews. Fake data only."""

from __future__ import annotations

import io
import json
import zipfile

import openpyxl
import pandas as pd
import pytest

from edaip_ingestion.detect import UnsupportedFileError, detect
from edaip_ingestion.preview import detect_delimiter, detect_encoding, preview

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 20


def _xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Customers"
    ws.append(["id", "city"])
    ws.append([1, "Pune"])
    ws2 = wb.create_sheet("Orders")
    ws2.append(["order", "amount"])
    for i in range(3):
        ws2.append([i, i * 10])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _parquet() -> bytes:
    buf = io.BytesIO()
    pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}).to_parquet(buf)
    return buf.getvalue()


@pytest.mark.parametrize(
    ("data", "name", "kind"),
    [
        (b"id,name\n1,Asha\n", "a.csv", "csv"),
        (b'[{"id": 1}]', "a.json", "json"),
        (b'{"id": 1}\n{"id": 2}\n', "a.jsonl", "jsonl"),
        (b"%PDF-1.7\n...", "a.pdf", "pdf"),
        (PNG, "a.png", "png"),
        (JPEG, "a.jpg", "jpeg"),
        (b"II*\x00" + b"\x00" * 10, "a.tif", "tiff"),
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 10, "a.xls", "xls"),
    ],
)
def test_kind_comes_from_content(data, name, kind):
    d = detect(data, name)
    assert d.kind == kind and d.name_mismatch is None


def test_xlsx_and_parquet_are_recognised():
    assert detect(_xlsx(), "book.xlsx").kind == "xlsx"
    assert detect(_parquet(), "t.parquet").kind == "parquet"


def test_extension_mismatch_is_reported_and_content_wins():
    d = detect(PNG, "totally_a_table.csv")
    assert d.kind == "png"
    assert d.name_mismatch and "png" in d.name_mismatch


@pytest.mark.parametrize(
    "data",
    [
        b"MZ\x90\x00" + b"\x00" * 50,  # Windows executable renamed .csv
        b"\x7fELF" + b"\x00" * 50,
        b"#!/bin/sh\nrm -rf /\n",
        b"<!DOCTYPE html><html></html>",
        b"",
    ],
)
def test_refused_content(data):
    with pytest.raises(UnsupportedFileError):
        detect(data, "data.csv")


def test_plain_zip_is_refused():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("x.txt", "hello")
    with pytest.raises(UnsupportedFileError, match="ZIP"):
        detect(buf.getvalue(), "x.xlsx")


@pytest.mark.parametrize("sep", [",", ";", "\t", "|"])
def test_delimiter_sniffing(sep):
    text = "\n".join(
        sep.join(r) for r in [["id", "name", "city"], ["1", "Asha", "Pune"], ["2", "Ravi", "Kochi"]]
    )
    assert detect_delimiter(text) == sep


def test_encoding_sniffing():
    assert detect_encoding(b"id,city\n1,Pune\n") == "utf-8"
    assert detect_encoding(b"\xef\xbb\xbfid\n1\n") == "utf-8-sig"
    latin = "id;ville\n1;Saint-Étienne\n2;Besançon\n3;Orléans\n".encode("cp1252") * 20
    enc = detect_encoding(latin)
    assert latin.decode(enc).count("é") == 20


def test_csv_preview_reads_text_as_is():
    p = preview(b"id;zip\n001;0400\n002;0500\n", "csv")
    t = p.tables[0]
    assert (p.delimiter, t.columns, t.rows[0], t.row_count) == (";", ["id", "zip"], ["001", "0400"], 2)


def test_excel_preview_reads_every_sheet():
    p = preview(_xlsx(), "xlsx")
    assert p.sheet_names == ["Customers", "Orders"]
    assert [t.row_count for t in p.tables] == [1, 3]
    assert p.row_count == 4


def test_json_nested_keys_are_flattened_in_preview_only():
    data = json.dumps([{"id": 1, "geo": {"city": "Pune"}}]).encode()
    p = preview(data, "json")
    assert p.tables[0].columns == ["id", "geo.city"]
    assert any("flattened" in n for n in p.notes)


def test_worldbank_shape_preview():
    data = json.dumps([{"page": 1, "pages": 1}, [{"date": "2021", "value": 1.5}]]).encode()
    p = preview(data, "json")
    assert p.tables[0].columns == ["date", "value"]


def test_missing_values_preview_as_empty_text():
    """World Bank returns null for years with no figure; every preview cell must still be text."""
    data = json.dumps(
        [{"page": 1}, [{"date": "2021", "value": 1.5}, {"date": "2022", "value": None}]]
    ).encode()
    p = preview(data, "json")
    assert p.tables[0].rows == [["2021", "1.5"], ["2022", ""]]
    assert all(isinstance(v, str) for r in p.tables[0].sample for v in r)


def test_parquet_preview():
    p = preview(_parquet(), "parquet")
    assert p.tables[0].rows == [["1", "x"], ["2", "y"]]


def test_documents_have_no_table_preview():
    p = preview(b"%PDF-1.7", "pdf")
    assert p.tables == [] and p.row_count is None
