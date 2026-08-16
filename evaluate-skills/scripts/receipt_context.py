"""Capture candidate and platform context shared by validation receipts."""

from __future__ import annotations

import platform
from pathlib import Path
from typing import Any

from baseline_contract import sha256_package, sha256_tree
from file_hashing import sha256_file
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


def target_receipt(target: Path) -> dict[str, Any]:
    """Describe a target folder without requiring it to belong to Git."""

    target = target.resolve()
    return {
        "path": str(target),
        "tree_sha256": sha256_tree(target),
        "package_sha256": sha256_package(target),
        "git_commit": candidate_sha(target),
    }


def suite_receipt(suite: Path) -> dict[str, str]:
    """Describe a suite file or directory without requiring repository metadata."""

    suite = suite.resolve()
    return {
        "path": str(suite),
        "sha256": sha256_tree(suite) if suite.is_dir() else sha256_file(suite),
    }


def platform_receipt() -> dict[str, str]:
    return {
        "os": platform.system().lower(),
        "release": platform.release(),
        "runtime": f"python-{platform.python_version()}",
    }
