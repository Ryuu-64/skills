"""Resolve and enforce the repository's Harbor CLI runtime."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


HARBOR_VERSION = "0.22.0"


def _resolve_executable(command: str) -> str | None:
    if command == "harbor":
        sibling_name = "harbor.exe" if os.name == "nt" else "harbor"
        sibling = Path(sys.executable).with_name(sibling_name)
        if sibling.is_file():
            return str(sibling)
    return shutil.which(command)


def require_harbor_runtime(command: str = "harbor") -> str:
    """Return a Harbor 0.22.0 executable or fail before evaluation side effects."""

    executable = _resolve_executable(command)
    if executable is None:
        raise RuntimeError(
            f"Harbor {HARBOR_VERSION} is required; executable not found: {command}"
        )
    try:
        result = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(
            f"failed to query Harbor version from {executable}: {exc}"
        ) from exc
    output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    if result.returncode != 0:
        raise RuntimeError(
            f"failed to query Harbor version from {executable}: {output or 'no output'}"
        )
    match = re.fullmatch(r"(?:harbor\s+)?v?(\d+\.\d+\.\d+)", output, re.IGNORECASE)
    if match is None:
        raise RuntimeError(
            f"could not determine Harbor version from {executable}: {output or 'no output'}"
        )
    observed = match.group(1)
    if observed != HARBOR_VERSION:
        raise RuntimeError(
            f"Harbor {HARBOR_VERSION} is required; observed {observed} at {executable}"
        )
    return executable
