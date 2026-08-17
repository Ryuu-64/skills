"""Shared primitives for Agent Skills validation."""

from __future__ import annotations

import re
from typing import Any


IDENTIFIER_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def issue(target: list[dict[str, str]], code: str, message: str) -> None:
    target.append({"code": code, "message": message})


def yaml_module() -> Any:
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "PyYAML is required by evaluate-skills; install scripts/requirements.txt "
            "with the interpreter used to run the evaluator"
        ) from exc
    return yaml
