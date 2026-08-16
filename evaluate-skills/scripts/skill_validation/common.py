"""Small shared primitives for skill validation modules."""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any


DEPENDENCY_MESSAGE = (
    "PyYAML is required. Install the dependencies declared in "
    "evaluate-skills/scripts/requirements.txt with the interpreter used to run "
    "this command."
)
IDENTIFIER_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def issue(target: list[dict[str, str]], code: str, message: str) -> None:
    target.append({"code": code, "message": message})


def yaml_module() -> Any:
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise RuntimeError(DEPENDENCY_MESSAGE) from exc
    return yaml


def load_yaml(path: Path, yaml: Any, label: str) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise ValueError(f"Cannot read {label} {path}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid {label} YAML in {path}: {exc}") from exc


def safe_relative_path(value: str, field: str, root_only: bool = False) -> None:
    path = Path(value)
    windows = PureWindowsPath(value)
    if (
        path.is_absolute()
        or PurePosixPath(value).is_absolute()
        or windows.is_absolute()
        or bool(windows.drive)
        or ".." in path.parts
        or "\\" in value
    ):
        raise ValueError(f"{field} contains unsafe path: {value}")
    if root_only and len(path.parts) != 1:
        raise ValueError(f"{field} entries must be root names: {value}")
