"""How people write column names: abbreviations, case styles, prefixes."""

from __future__ import annotations

import numpy as np

ABBREVIATIONS = {
    "customer": ("cust", "cst"),
    "number": ("no", "num", "nbr"),
    "address": ("addr",),
    "amount": ("amt",),
    "quantity": ("qty",),
    "date": ("dt",),
    "product": ("prod",),
    "payment": ("pmt", "pay"),
    "identifier": ("id",),
    "description": ("desc",),
    "category": ("cat",),
    "postcode": ("pcode",),
    "telephone": ("tel",),
    "status": ("stat",),
    "total": ("tot",),
}

STYLES = ("snake", "upper_snake", "camel", "pascal", "lower_concat")


def abbreviate(words: tuple[str, ...], rng: np.random.Generator, p: float) -> tuple[str, ...]:
    out = []
    for w in words:
        options = ABBREVIATIONS.get(w)
        out.append(str(rng.choice(options)) if options and rng.random() < p else w)
    return tuple(out)


def style(words: tuple[str, ...], how: str) -> str:
    if how == "snake":
        return "_".join(words)
    if how == "upper_snake":
        return "_".join(words).upper()
    if how == "camel":
        return words[0] + "".join(w.capitalize() for w in words[1:])
    if how == "pascal":
        return "".join(w.capitalize() for w in words)
    if how == "lower_concat":
        return "".join(words)
    raise ValueError(f"unknown naming style {how!r}")


def source_name(
    words: tuple[str, ...], rng: np.random.Generator, *, prefix: str | None, abbrev_p: float
) -> str:
    words = abbreviate(words, rng, abbrev_p)
    if prefix:
        words = (prefix, *words)
    return style(words, str(rng.choice(STYLES)))


def target_name(words: tuple[str, ...]) -> str:
    """Warehouse convention: lower snake case, no abbreviations."""
    return style(words, "snake")
