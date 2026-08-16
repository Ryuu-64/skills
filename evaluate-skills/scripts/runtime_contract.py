"""Portable Python runtime contract for evaluate-skills entrypoints."""

from __future__ import annotations

import sys
from typing import Sequence


MINIMUM_PYTHON = (3, 11)


def require_python_runtime(observed: Sequence[int] | None = None) -> None:
    """Stop before validation when the interpreter is below the minimum release."""

    version = tuple((observed or sys.version_info)[:3])
    if version[:2] < MINIMUM_PYTHON:
        required = ".".join(map(str, MINIMUM_PYTHON))
        actual = ".".join(map(str, version))
        raise SystemExit(
            f"evaluate-skills requires Python {required}+; observed {actual}. "
            "Use a compatible interpreter without modifying the system runtime."
        )
