"""Capture candidate and platform context shared by validation receipts."""

from __future__ import annotations

import platform
from pathlib import Path

from process_execution import run_process


def candidate_sha(repo_root: Path) -> str:
    process = run_process(
        ["git", "rev-parse", "HEAD"],
        repo_root,
        timeout=10,
    )
    if process["status"] != "pass":
        return "unknown"
    value = process["stdout"].strip()
    return value if len(value) == 40 else "unknown"


def platform_receipt() -> dict[str, str]:
    return {
        "os": platform.system().lower(),
        "release": platform.release(),
        "runtime": f"python-{platform.python_version()}",
    }
