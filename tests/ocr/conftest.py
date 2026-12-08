"""Fake documents for the OCR tests, generated here: no real documents are used."""

from __future__ import annotations

import io
import random

import pytest
from PIL import Image, ImageDraw, ImageFont

INVOICE_LINES = ["ACME TRADERS (FAKE)", "Invoice No: INV-1042", "Date: 2026-11-30", "Total: 1204.50"]


def make_invoice(skew: float = 2.0, noise: int = 400, seed: int = 7) -> Image.Image:
    img = Image.new("L", (1400, 700), 255)
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=48)
    for i, line in enumerate(INVOICE_LINES):
        draw.text((80, 80 + i * 130), line, fill=0, font=font)
    rnd = random.Random(seed)
    for _ in range(noise):  # salt-and-pepper specks, like a cheap scanner
        img.putpixel((rnd.randrange(1400), rnd.randrange(700)), rnd.choice((0, 255)))
    return img.rotate(skew, expand=True, fillcolor=255)


def png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def text_pdf(lines: list[str]) -> bytes:
    """A minimal born-digital PDF with a real text layer (Helvetica), built by hand."""
    content = "BT /F1 14 Tf 72 720 Td 18 TL " + " ".join(f"({ln}) Tj T*" for ln in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


@pytest.fixture()
def tesseract():
    from edaip_ocr.engines import TesseractEngine

    if not TesseractEngine.available():
        pytest.skip("Tesseract not installed (run via scripts/check_in_docker.sh)")
    return TesseractEngine()
