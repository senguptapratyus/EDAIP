"""OCR engines behind one interface. PaddleOCR first, Tesseract as the fallback; both optional.

`available_engines()` lists what can run here. If none can, the caller reports "OCR unavailable"
instead of failing. Paddle failures at run time fall back to Tesseract (see pipeline.read_page).
"""

from __future__ import annotations

import importlib.util
import shutil
from dataclasses import dataclass
from typing import Any, Protocol

from PIL import Image


@dataclass(frozen=True)
class Line:
    text: str
    confidence: float  # 0..1
    bbox: tuple[int, int, int, int]  # x0, y0, x1, y1
    words: tuple[tuple[str, float], ...] = ()


class Engine(Protocol):
    name: str

    def version(self) -> str: ...

    def read(self, image: Image.Image) -> list[Line]: ...


class TesseractEngine:
    name = "tesseract"

    def __init__(self, lang: str = "eng") -> None:
        self.lang = lang

    @staticmethod
    def available() -> bool:
        return importlib.util.find_spec("pytesseract") is not None and shutil.which("tesseract") is not None

    def version(self) -> str:
        import pytesseract

        return str(pytesseract.get_tesseract_version())

    def read(self, image: Image.Image) -> list[Line]:
        import pytesseract

        data: dict[str, list[Any]] = pytesseract.image_to_data(
            image, lang=self.lang, config="--psm 6", output_type=pytesseract.Output.DICT
        )
        groups: dict[tuple[int, int, int], list[int]] = {}
        for i, word in enumerate(data["text"]):
            if str(word).strip() and float(data["conf"][i]) >= 0:
                key = (int(data["block_num"][i]), int(data["par_num"][i]), int(data["line_num"][i]))
                groups.setdefault(key, []).append(i)
        lines = []
        for idx in groups.values():
            words = tuple((str(data["text"][i]), float(data["conf"][i]) / 100.0) for i in idx)
            x0 = min(int(data["left"][i]) for i in idx)
            y0 = min(int(data["top"][i]) for i in idx)
            x1 = max(int(data["left"][i]) + int(data["width"][i]) for i in idx)
            y1 = max(int(data["top"][i]) + int(data["height"][i]) for i in idx)
            conf = sum(c for _, c in words) / len(words)
            lines.append(Line(" ".join(w for w, _ in words), round(conf, 4), (x0, y0, x1, y1), words))
        lines.sort(key=lambda ln: (ln.bbox[1], ln.bbox[0]))
        return lines


class PaddleEngine:
    name = "paddle"

    def __init__(self, lang: str = "en") -> None:
        self.lang = lang
        self._ocr: Any = None

    @staticmethod
    def available() -> bool:
        return importlib.util.find_spec("paddleocr") is not None

    def version(self) -> str:
        import paddleocr

        return str(getattr(paddleocr, "__version__", "unknown"))

    def read(self, image: Image.Image) -> list[Line]:
        import numpy as np

        if self._ocr is None:
            from paddleocr import PaddleOCR

            self._ocr = PaddleOCR(lang=self.lang, use_angle_cls=False, show_log=False)
        result = self._ocr.ocr(np.asarray(image.convert("RGB")), cls=False) or [[]]
        lines = []
        for box, (text, conf) in result[0] or []:
            xs, ys = [int(p[0]) for p in box], [int(p[1]) for p in box]
            words = tuple((w, float(conf)) for w in str(text).split())
            lines.append(Line(str(text), round(float(conf), 4), (min(xs), min(ys), max(xs), max(ys)), words))
        lines.sort(key=lambda ln: (ln.bbox[1], ln.bbox[0]))
        return lines


def available_engines() -> list[Engine]:
    engines: list[Engine] = []
    if PaddleEngine.available():
        engines.append(PaddleEngine())
    if TesseractEngine.available():
        engines.append(TesseractEngine())
    return engines
