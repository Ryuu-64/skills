"""Pinned Python runtime contract for skill-eval public entrypoints."""

from __future__ import annotations

import sys
from typing import Sequence


REQUIRED_PYTHON = (3, 14, 6)


def require_python_runtime(observed: Sequence[int] | None = None) -> None:
    """Stop before validation when the interpreter is not the pinned release."""

    version = tuple((observed or sys.version_info)[:3])
    if version != REQUIRED_PYTHON:
        required = ".".join(map(str, REQUIRED_PYTHON))
        actual = ".".join(map(str, version))
        raise SystemExit(
            f"skill-eval tooling requires exactly Python {required}; observed {actual}. "
            "Run the command with the pinned interpreter."
        )
