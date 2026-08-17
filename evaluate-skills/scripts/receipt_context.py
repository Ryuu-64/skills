"""Portable receipts for evaluator inputs and host context."""

from __future__ import annotations

import platform
from pathlib import Path
from typing import Any

from file_hashing import sha256_file, sha256_tree


def target_receipt(target: Path, *, tree_sha256: str | None = None) -> dict[str, Any]:
    target = target.resolve()
    return {
        "path": str(target),
        "tree_sha256": tree_sha256 or sha256_tree(target),
        "skill_md_sha256": sha256_file(target / "SKILL.md"),
    }


def evals_receipt(path: Path) -> dict[str, str]:
    path = path.resolve()
    return {"path": str(path), "sha256": sha256_file(path)}


def platform_receipt() -> dict[str, str]:
    return {
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
    }
