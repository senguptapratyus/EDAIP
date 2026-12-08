"""Stage 3 pipeline: classify, render pages, preprocess, read, then extract key-value fields.

- A born-digital PDF (every page has a text layer) is read from that layer: no OCR, confidence 1.0.
- Scanned PDFs and images are rendered/cleaned and read by the first available engine. If Paddle
  fails on a page, Tesseract reads it instead and the fallback is recorded.
- Fields are "Label: value" lines. Each field's confidence is the lowest word confidence in its
  value, so one doubtful character is enough to send the field to a person.
Tables are not reconstructed yet: lines are kept with their boxes so a later step can.
"""

from __future__ import annotations

import io
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from PIL import Image

from edaip_ocr.engines import Engine, Line, available_engines
from edaip_ocr.preprocess import preprocess

RENDER_DPI = 300
MIN_TEXT_CHARS_PER_PAGE = 20
_FIELD = re.compile(r"^\s*(?P<name>[A-Za-z][A-Za-z0-9 #./&()'-]{0,39}?)\s*[:=]\s*(?P<value>\S.*?)\s*$")


class OcrUnavailableError(RuntimeError):
    """No OCR engine is installed here."""


@dataclass
class Field:
    page: int
    name: str
    value: str
    confidence: float
    bbox: list[int]


@dataclass
class Page:
    page: int
    engine: str
    lines: list[dict[str, Any]]
    preprocessing: dict[str, Any] = field(default_factory=dict)


@dataclass
class OcrResult:
    method: Literal["text_layer", "ocr"]
    engine: str
    engine_version: str
    pages: list[Page]
    fields: list[Field]
    fallbacks: list[str] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


def extract_fields(page_no: int, lines: list[Line]) -> list[Field]:
    out = []
    for ln in lines:
        m = _FIELD.match(ln.text)
        if not m:
            continue
        name, value = m.group("name").strip(), m.group("value").strip()
        value_words = value.split()
        confs = [c for w, c in ln.words if w in value_words] or [ln.confidence]
        out.append(Field(page_no, name, value, round(min(confs), 4), list(ln.bbox)))
    return out


def _pdf_pages_text(data: bytes) -> list[str]:
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(data)
    try:
        texts = []
        for i in range(len(pdf)):
            tp = pdf[i].get_textpage()
            texts.append(tp.get_text_range())
            tp.close()
        return texts
    finally:
        pdf.close()


def classify(data: bytes, kind: str) -> Literal["text_layer", "ocr"]:
    if kind != "pdf":
        return "ocr"
    texts = _pdf_pages_text(data)
    has_layer = bool(texts) and all(len(t.strip()) >= MIN_TEXT_CHARS_PER_PAGE for t in texts)
    return "text_layer" if has_layer else "ocr"


def _page_images(data: bytes, kind: str) -> list[Image.Image]:
    if kind == "pdf":
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(data)
        try:
            return [pdf[i].render(scale=RENDER_DPI / 72).to_pil() for i in range(len(pdf))]
        finally:
            pdf.close()
    img = Image.open(io.BytesIO(data))
    frames = []
    for i in range(getattr(img, "n_frames", 1)):  # multi-page TIFF
        img.seek(i)
        frames.append(img.copy())
    return frames


def read_page(
    engines: list[Engine], image: Image.Image, fallbacks: list[str], page_no: int
) -> tuple[str, list[Line]]:
    last_error: Exception | None = None
    for engine in engines:
        try:
            return engine.name, engine.read(image)
        except Exception as exc:
            last_error = exc
            fallbacks.append(f"page {page_no}: {engine.name} failed ({type(exc).__name__}); trying the next")
    raise OcrUnavailableError(f"every OCR engine failed on page {page_no}: {last_error}")


def run(data: bytes, kind: str, engines: list[Engine] | None = None) -> OcrResult:
    pages: list[Page] = []
    fields: list[Field] = []
    if classify(data, kind) == "text_layer":
        for i, text in enumerate(_pdf_pages_text(data), start=1):
            lines = [
                Line(t.strip(), 1.0, (0, 0, 0, 0), tuple((w, 1.0) for w in t.split()))
                for t in text.splitlines()
                if t.strip()
            ]
            pages.append(Page(i, "text_layer", [asdict(ln) for ln in lines]))
            fields += extract_fields(i, lines)
        return OcrResult("text_layer", "text_layer", "pypdfium2", pages, fields)

    engines = available_engines() if engines is None else engines
    if not engines:
        raise OcrUnavailableError("no OCR engine installed (install Tesseract, or the paddle extra)")
    fallbacks: list[str] = []
    used: list[str] = []
    for i, image in enumerate(_page_images(data, kind), start=1):
        clean, steps = preprocess(image)
        name, lines = read_page(engines, clean, fallbacks, i)
        used.append(name)
        pages.append(Page(i, name, [asdict(ln) for ln in lines], steps))
        fields += extract_fields(i, lines)
    main = max(set(used), key=used.count) if used else engines[0].name
    engine = next(e for e in engines if e.name == main)
    return OcrResult("ocr", main, engine.version(), pages, fields, fallbacks)
