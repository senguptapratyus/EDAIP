"""Read-only views of Bronze objects for the UI.

- Previews re-read the raw bytes (hash-checked) and mask columns flagged as personal data by
  default (plan section 11). Nothing is written.
- OCR page images are the cleaned pages the engine actually read, so field boxes line up.
"""

from __future__ import annotations

import io
from typing import Any

from PIL import Image

from app.models import BronzeObject
from app.repositories.bronze_store import BronzeStore, sha256_hex
from edaip_ingestion.preview import preview
from edaip_ocr.pipeline import _page_images, classify
from edaip_ocr.preprocess import preprocess

MASK = "•••"
PAGE_IMAGE_MAX_SIDE = 1800


def masked_columns(obj: BronzeObject, table: str) -> set[str]:
    cols = set()
    for flag in obj.pii_flags:
        col = str(flag.get("column", ""))
        if table == "data" or "." not in col:
            cols.add(col)
        elif col.startswith(f"{table}."):
            cols.add(col[len(table) + 1 :])
    return cols


def preview_object(store: BronzeStore, obj: BronzeObject, n: int, unmask: bool = False) -> dict[str, Any]:
    data = store.get(obj.object_key)
    verified = sha256_hex(data) == obj.sha256
    kind = str(obj.meta.get("kind", ""))
    p = preview(data, kind, n=n)  # type: ignore[arg-type]
    tables = []
    for t in p.tables:
        hide = set() if unmask else masked_columns(obj, t.name)
        idx = {i for i, c in enumerate(t.columns) if c in hide}
        rows = [[MASK if i in idx else v for i, v in enumerate(r)] for r in t.rows]
        tables.append(
            {
                "name": t.name,
                "columns": t.columns,
                "rows": rows,
                "row_count": t.row_count,
                "column_count": t.column_count,
                "masked_columns": sorted(hide & set(t.columns)),
            }
        )
    return {
        "object_id": obj.id,
        "kind": kind,
        "encoding": p.encoding,
        "delimiter": p.delimiter,
        "sheet_names": p.sheet_names,
        "notes": p.notes,
        "tables": tables,
        "sha256_verified": verified,
    }


def page_png(store: BronzeStore, obj: BronzeObject, page: int, method: str) -> bytes:
    """PNG of one page as the OCR engine saw it (cleaned), or as rendered for text-layer PDFs."""
    data = store.get(obj.object_key)
    kind = str(obj.meta.get("kind", ""))
    pages = _page_images(data, kind)
    if not 1 <= page <= len(pages):
        raise IndexError("no such page")
    img = pages[page - 1]
    if method != "text_layer" and classify(data, kind) == "ocr":
        img, _ = preprocess(img)
    scale = PAGE_IMAGE_MAX_SIDE / max(img.size)
    out = io.BytesIO()
    if scale < 1:
        # Field boxes stay in full-size pixels (preprocessing.pages[].size); the UI uses percentages.
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.Resampling.LANCZOS)
    img.convert("L").save(out, "PNG", optimize=True)
    return out.getvalue()
