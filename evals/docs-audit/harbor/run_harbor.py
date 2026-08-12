#!/usr/bin/env python3
"""Generate and statically validate docs-audit tasks, then delegate to Harbor."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parents[3]
JOB = REPO / "evals/docs-audit/harbor/job.yaml"
ADAPTER_SOURCE = REPO / "evals/docs-audit/harbor/adapter/src"
GENERATED_TASKS = REPO / "evals/docs-audit/artifacts/generated-tasks"
VALIDATOR = REPO / "evals/docs-audit/harbor/validate_generated_tasks.py"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harbor", default="harbor")
    parser.add_argument("harbor_args", nargs=argparse.REMAINDER)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not os.environ.get("DEEPSEEK_API_KEY"):
        raise SystemExit("DEEPSEEK_API_KEY is required")
    shutil.rmtree(GENERATED_TASKS, ignore_errors=True)
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(ADAPTER_SOURCE)
    generated = subprocess.run(
        [
            sys.executable,
            "-m",
            "docs_audit_harbor_adapter.main",
            "--output-dir",
            str(GENERATED_TASKS),
        ],
        env=environment,
        check=False,
    )
    if generated.returncode != 0:
        return generated.returncode
    harbor_executable = shutil.which(args.harbor) or args.harbor
    harbor_python = Path(harbor_executable).with_name(
        "python.exe" if os.name == "nt" else "python"
    )
    validated = subprocess.run(
        [str(harbor_python), str(VALIDATOR), str(GENERATED_TASKS)],
        check=False,
    )
    if validated.returncode != 0:
        return validated.returncode
    harbor_args = args.harbor_args[1:] if args.harbor_args[:1] == ["--"] else args.harbor_args
    environment["PYTHONUTF8"] = "1"
    completed = subprocess.run(
        [str(harbor_executable), "run", "-c", str(JOB), *harbor_args],
        env=environment,
        check=False,
    )
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
