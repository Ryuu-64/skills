#!/usr/bin/env python3
"""Fail unless a completed Harbor job has only successful trial rewards."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from runtime_contract import require_python_runtime


def read_json(path: Path, errors: list[str]) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{path}: {exc}")
        return None
    if not isinstance(value, dict):
        errors.append(f"{path}: expected a JSON object")
        return None
    return value


def check_job(job_dir: Path, expected_trials: int | None = None) -> list[str]:
    errors: list[str] = []
    job_path = job_dir / "result.json"
    job = read_json(job_path, errors)
    if job is None:
        return errors

    planned = job.get("n_total_trials")
    expected = expected_trials if expected_trials is not None else planned
    if not isinstance(expected, int) or isinstance(expected, bool) or expected < 1:
        errors.append("expected trial count must be a positive integer")
        return errors
    if planned != expected:
        errors.append(f"job planned {planned!r} trials; expected {expected}")
    if job.get("finished_at") is None:
        errors.append("job is not finalized")

    stats = job.get("stats")
    if not isinstance(stats, dict):
        errors.append("job result has no stats object")
    else:
        required_counts = {
            "n_completed_trials": expected,
            "n_errored_trials": 0,
            "n_running_trials": 0,
            "n_pending_trials": 0,
            "n_cancelled_trials": 0,
            "n_retries": 0,
        }
        for key, required in required_counts.items():
            if stats.get(key) != required:
                errors.append(f"{key} is {stats.get(key)!r}; expected {required}")

    trial_paths = sorted(path for path in job_dir.glob("*/result.json") if path.is_file())
    if len(trial_paths) != expected:
        errors.append(f"found {len(trial_paths)} trial results; expected {expected}")

    for path in trial_paths:
        trial = read_json(path, errors)
        if trial is None:
            continue
        if trial.get("exception_info") is not None:
            errors.append(f"{path.parent.name}: trial has exception_info")
        verifier = trial.get("verifier_result")
        rewards = verifier.get("rewards") if isinstance(verifier, dict) else None
        if not isinstance(rewards, dict) or not rewards:
            errors.append(f"{path.parent.name}: verifier rewards are missing")
            continue
        for name, value in rewards.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value != 1:
                errors.append(f"{path.parent.name}: reward {name!r} is {value!r}; expected 1")

    return errors


def main() -> int:
    require_python_runtime()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job_dir", type=Path)
    parser.add_argument("--expected-trials", type=int)
    args = parser.parse_args()
    errors = check_job(args.job_dir.resolve(), args.expected_trials)
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print("PASS: every Harbor trial completed once with all rewards equal to 1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
