"""Helpers shared by the report writer."""

from __future__ import annotations

import hashlib
import math
import platform
from pathlib import Path

import numpy as np
import pandas as pd

import synclaims

LF = {"lineterminator": "\n"}


def table(headers: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def environment() -> dict:
    return {
        "synthetic-healthcare-claims-generator": synclaims.__version__,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
    }


def clean_json(value):
    """Convert NaN to null and NumPy scalars to plain Python for JSON output."""
    if isinstance(value, dict):
        return {key: clean_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean_json(item) for item in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def file_sha256(path: str | Path) -> str:
    """SHA-256 of a file's bytes, used to record exactly which data was analysed."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()
