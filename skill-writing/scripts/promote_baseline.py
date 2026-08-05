#!/usr/bin/env python3
"""Promote a validated accepted attempt to the canonical current baseline."""

from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path
from typing import Any

from baseline_contract import current_context, validate_baseline, yaml_module
from runtime_contract import require_python_runtime


def load_baseline(path: Path) -> dict[str, Any]:
    value = yaml_module().safe_load(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"Baseline must be a mapping: {path}")
    return value


def promote_baseline(
    repo_root: Path,
    skill_name: str,
    *,
    source: Path | None = None,
) -> dict[str, Any]:
    repo_root = repo_root.resolve()
    baseline_dir = repo_root / "evals" / skill_name / "baselines"
    source = (
        source.resolve()
        if source is not None
        else baseline_dir / "latest-attempt.yaml"
    )
    baseline = load_baseline(source)
    context = current_context(repo_root, skill_name)
    errors = validate_baseline(baseline, context=context)
    if errors:
        formatted = "; ".join(
            f"{error['code']}: {error['message']}" for error in errors
        )
        raise ValueError(f"Baseline validation failed: {formatted}")
    if baseline.get("acceptance") != "accepted":
        raise ValueError(
            f"Baseline is not accepted: {baseline.get('acceptance', 'invalid')}"
        )

    baseline_dir.mkdir(parents=True, exist_ok=True)
    current = baseline_dir / "current.yaml"
    rendered = yaml_module().safe_dump(
        baseline,
        allow_unicode=True,
        sort_keys=False,
    )
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".current-",
        suffix=".yaml",
        dir=baseline_dir,
        text=True,
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(rendered)
            handle.flush()
            os.fsync(handle.fileno())
        Path(temporary_name).replace(current)
    except Exception:
        Path(temporary_name).unlink(missing_ok=True)
        raise
    return baseline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--skill", required=True)
    parser.add_argument("--source", type=Path)
    return parser.parse_args()


def main() -> int:
    require_python_runtime()
    args = parse_args()
    baseline = promote_baseline(
        args.repo_root,
        args.skill,
        source=args.source,
    )
    print(
        f"{args.skill}: promoted {baseline['artifacts']['run_id']} "
        "to baselines/current.yaml"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
