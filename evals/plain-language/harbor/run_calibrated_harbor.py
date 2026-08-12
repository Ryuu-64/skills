#!/usr/bin/env python3
"""Run the plain-language RewardKit calibration gate, then its Harbor job."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parents[3]
CALIBRATION_SCRIPT = "/repo/evals/plain-language/harbor/calibration/run_rewardkit_calibration.py"
ARTIFACTS = REPO / "evals/plain-language/artifacts/calibration"
JOB = REPO / "evals/plain-language/harbor/job.yaml"
ADAPTER_SOURCE = REPO / "evals/plain-language/harbor/adapter/src"
GENERATED_TASKS = REPO / "evals/plain-language/artifacts/generated-tasks"
VALIDATOR = REPO / "evals/plain-language/harbor/validate_generated_tasks.py"
REWARDKIT_IMAGE = "local/skills-harbor-rewardkit:0.1.7"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docker", default="docker")
    parser.add_argument("--harbor", default="harbor")
    parser.add_argument("harbor_args", nargs=argparse.REMAINDER)
    return parser.parse_args()


def completed_without_trial_errors(job_dir: Path) -> bool:
    result_path = job_dir / "result.json"
    if not result_path.is_file():
        return False
    result = json.loads(result_path.read_text(encoding="utf-8"))
    stats = result.get("stats", {})
    return (
        stats.get("n_total_trials", result.get("n_total_trials"))
        == stats.get("n_completed_trials")
        and stats.get("n_errored_trials") == 0
        and stats.get("n_cancelled_trials") == 0
    )


def main() -> int:
    args = parse_args()
    if not os.environ.get("DEEPSEEK_API_KEY"):
        raise SystemExit("DEEPSEEK_API_KEY is required")
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    calibration = [
        args.docker,
        "run",
        "--rm",
        "--env",
        "DEEPSEEK_API_KEY",
        "--mount",
        f"type=bind,source={REPO},target=/repo,readonly",
        "--mount",
        f"type=bind,source={ARTIFACTS},target=/artifacts",
        REWARDKIT_IMAGE,
        "python",
        str(CALIBRATION_SCRIPT),
    ]
    calibration_result = subprocess.run(calibration, check=False)
    if calibration_result.returncode != 0:
        return calibration_result.returncode
    shutil.rmtree(GENERATED_TASKS, ignore_errors=True)
    adapter_environment = os.environ.copy()
    adapter_environment["PYTHONPATH"] = str(ADAPTER_SOURCE)
    generation_result = subprocess.run(
        [
            sys.executable,
            "-m",
            "plain_language_harbor_adapter.main",
            "--output-dir",
            str(GENERATED_TASKS),
        ],
        env=adapter_environment,
        check=False,
    )
    if generation_result.returncode != 0:
        return generation_result.returncode
    harbor_executable = shutil.which(args.harbor) or args.harbor
    harbor_python = Path(harbor_executable).with_name(
        "python.exe" if os.name == "nt" else "python"
    )
    validation_result = subprocess.run(
        [str(harbor_python), str(VALIDATOR), str(GENERATED_TASKS)],
        check=False,
    )
    if validation_result.returncode != 0:
        return validation_result.returncode
    harbor_args = args.harbor_args
    if harbor_args[:1] == ["--"]:
        harbor_args = harbor_args[1:]
    harbor_environment = os.environ.copy()
    harbor_environment["PYTHONUTF8"] = "1"
    jobs_dir = REPO / "evals/plain-language/artifacts/harbor"
    existing_jobs = {path.resolve() for path in jobs_dir.iterdir()} if jobs_dir.is_dir() else set()
    harbor_result = subprocess.run(
        [str(harbor_executable), "run", "-c", str(JOB), *harbor_args],
        env=harbor_environment,
        check=False,
    )
    if harbor_result.returncode != 0:
        return harbor_result.returncode
    created_jobs = sorted(
        (
            path
            for path in jobs_dir.iterdir()
            if path.is_dir() and path.resolve() not in existing_jobs
        ),
        key=lambda path: path.stat().st_mtime_ns,
    )
    if len(created_jobs) != 1 or not completed_without_trial_errors(created_jobs[0]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
