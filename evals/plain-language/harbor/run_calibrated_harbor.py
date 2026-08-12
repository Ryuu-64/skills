#!/usr/bin/env python3
"""Run the plain-language RewardKit calibration gate, then its Harbor job."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parents[3]
CALIBRATION_SCRIPT = Path("/repo/evals/plain-language/harbor/calibration/run_rewardkit_calibration.py")
ARTIFACTS = REPO / "evals/plain-language/artifacts/calibration"
JOB = REPO / "evals/plain-language/harbor/job.yaml"
REWARDKIT_IMAGE = "local/skills-harbor-rewardkit:0.1.7"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docker", default="docker")
    parser.add_argument("--harbor", default="harbor")
    parser.add_argument("harbor_args", nargs=argparse.REMAINDER)
    return parser.parse_args()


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
    harbor_args = args.harbor_args
    if harbor_args[:1] == ["--"]:
        harbor_args = harbor_args[1:]
    return subprocess.run(
        [args.harbor, "run", "-c", str(JOB), *harbor_args],
        check=False,
    ).returncode


if __name__ == "__main__":
    sys.exit(main())
