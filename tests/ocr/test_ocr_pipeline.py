"""Stage 3 pipeline on fake documents."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from edaip_ocr.engines import Line
from edaip_ocr.pipeline import OcrUnavailableError, classify, extract_fields, run
from edaip_ocr.preprocess import estimate_skew, otsu_threshold, preprocess

from .conftest import make_invoice, png_bytes, text_pdf


class FakeEngine:
    def __init__(self, name: str, lines: list[Line] | None = None, fail: bool = False) -> None:
        self.name = name
        self.lines = lines or []
        self.fail = fail
        self.calls = 0

    def version(self) -> str:
        return "fake-1"

    def read(self, image: Image.Image) -> list[Line]:
        self.calls += 1
        if self.fail:
            raise RuntimeError("model crashed")
        return self.lines


def test_born_digital_pdf_skips_ocr():
    pdf = text_pdf(["Invoice No: INV-7", "Total: 99.00"])
    assert classify(pdf, "pdf") == "text_layer"
    engine = FakeEngine("tesseract")
    result = run(pdf, "pdf", engines=[engine])
    assert engine.calls == 0 and result.method == "text_layer"
    assert {(f.name, f.value, f.confidence) for f in result.fields} == {
        ("Invoice No", "INV-7", 1.0),
        ("Total", "99.00", 1.0),
    }


def test_scanned_pdf_is_classified_for_ocr():
    buf = io.BytesIO()
    make_invoice().convert("RGB").save(buf, "PDF")
    assert classify(buf.getvalue(), "pdf") == "ocr"


def test_paddle_failure_falls_back_to_tesseract():
    line = Line("Total: 10.00", 0.9, (0, 0, 10, 10), (("Total:", 0.95), ("10.00", 0.9)))
    paddle, tess = FakeEngine("paddle", fail=True), FakeEngine("tesseract", [line])
    result = run(png_bytes(make_invoice(skew=0, noise=0)), "png", engines=[paddle, tess])
    assert result.engine == "tesseract" and paddle.calls == 1 and tess.calls == 1
    assert result.fallbacks and "paddle failed" in result.fallbacks[0]
    assert [(f.name, f.value) for f in result.fields] == [("Total", "10.00")]


def test_no_engine_means_ocr_unavailable():
    with pytest.raises(OcrUnavailableError):
        run(png_bytes(make_invoice()), "png", engines=[])


def test_field_confidence_is_the_weakest_word_in_the_value():
    ln = Line("Total: 1,2O4.50 INR", 0.9, (0, 0, 1, 1), (("Total:", 0.99), ("1,2O4.50", 0.41), ("INR", 0.97)))
    (f,) = extract_fields(2, [ln])
    assert (f.page, f.name, f.value, f.confidence) == (2, "Total", "1,2O4.50 INR", 0.41)


def test_lines_without_a_label_are_not_fields():
    assert extract_fields(1, [Line("ACME TRADERS", 0.9, (0, 0, 1, 1))]) == []


def test_preprocessing_straightens_and_records_steps():
    img = make_invoice(skew=3.0)
    _, info = preprocess(img)
    names = [s["step"] for s in info["steps"]]
    assert names == ["greyscale", "denoise", "deskew", "binarise"]
    assert abs(abs(info["steps"][2]["angle_degrees"]) - 3.0) <= 1.0


def test_skew_of_a_straight_page_is_zero():
    img = make_invoice(skew=0, noise=0)
    t = otsu_threshold(__import__("numpy").asarray(img))
    assert estimate_skew(img.point(lambda v: 255 if v > t else 0)) == 0.0


def test_real_tesseract_reads_the_fake_invoice(tesseract):
    result = run(png_bytes(make_invoice()), "png", engines=[tesseract])
    fields = {f.name.lower(): f for f in result.fields}
    assert fields["invoice no"].value == "INV-1042"
    assert fields["date"].value == "2026-11-30"
    assert fields["total"].value == "1204.50"
    assert all(0 <= f.confidence <= 1 for f in result.fields)
    assert result.engine == "tesseract" and result.pages[0].preprocessing["steps"]
