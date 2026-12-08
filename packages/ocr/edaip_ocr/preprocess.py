"""Image clean-up before OCR: greyscale, denoise, deskew, binarise. Every step is recorded.

Pillow and numpy only (no OpenCV). The original image in Bronze is never changed; this works on
an in-memory copy.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image, ImageFilter, ImageOps

MAX_SKEW_DEGREES = 5.0


def otsu_threshold(gray: np.ndarray) -> int:
    hist = np.bincount(gray.ravel(), minlength=256).astype(float)
    total = gray.size
    sum_all = float(np.dot(np.arange(256), hist))
    best_t, best_var, w_b, sum_b = 0, -1.0, 0.0, 0.0
    for t in range(256):
        w_b += hist[t]
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += t * hist[t]
        m_b, m_f = sum_b / w_b, (sum_all - sum_b) / w_f
        var = w_b * w_f * (m_b - m_f) ** 2
        if var > best_var:
            best_var, best_t = var, t
    return best_t


def estimate_skew(binary: Image.Image, step: float = 0.5) -> float:
    """Angle (degrees) that makes text rows most horizontal: the sharpest row-sum profile wins."""
    small = binary.copy()
    small.thumbnail((800, 800))
    ink = Image.fromarray(255 - np.asarray(small, dtype=np.uint8))
    best_angle, best_score = 0.0, -1.0
    for angle in np.arange(-MAX_SKEW_DEGREES, MAX_SKEW_DEGREES + step / 2, step):
        rows = np.asarray(ink.rotate(float(angle), expand=False, fillcolor=0), dtype=float).sum(axis=1)
        score = float(np.sum(np.diff(rows) ** 2))
        if score > best_score:
            best_angle, best_score = float(angle), score
    return round(best_angle, 2)


def preprocess(image: Image.Image) -> tuple[Image.Image, dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    img = ImageOps.exif_transpose(image) or image
    gray = ImageOps.grayscale(img)
    steps.append({"step": "greyscale"})
    gray = gray.filter(ImageFilter.MedianFilter(3))
    steps.append({"step": "denoise", "filter": "median", "size": 3})
    t = otsu_threshold(np.asarray(gray, dtype=np.uint8))
    binary = gray.point(lambda v: 255 if v > t else 0, mode="L")
    angle = estimate_skew(binary)
    if angle:
        binary = binary.rotate(angle, expand=True, fillcolor=255, resample=Image.Resampling.BICUBIC)
        binary = binary.point(lambda v: 255 if v > 127 else 0, mode="L")
    steps.append({"step": "deskew", "angle_degrees": angle})
    steps.append({"step": "binarise", "method": "otsu", "threshold": t})
    return binary, {"steps": steps, "size": list(binary.size)}
