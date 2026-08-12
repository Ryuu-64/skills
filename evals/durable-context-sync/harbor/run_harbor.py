#!/usr/bin/env python3
"""Generate and statically validate durable-context-sync tasks, then run Harbor."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parents[3]
ADAPTER_SOURCE = REPO / "evals/durable-context-sync/harbor/adapter/src"
GENERATED_TASKS = REPO / "evals/durable-context-sync/artifacts/generated-tasks"
VALIDATOR = REPO / "evals/durable-context-sync/harbor/validate_generated_tasks.py"
JOB = REPO / "evals/durable-context-sync/harbor/job.yaml"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harbor", default="harbor")
    parser.add_argument("harbor_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not os.environ.get("DEEPSEEK_API_KEY"):
        raise SystemExit("DEEPSEEK_API_KEY is required")
    shutil.rmtree(GENERATED_TASKS, ignore_errors=True)
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(ADAPTER_SOURCE)
    generated = subprocess.run(
        [
            sys.executable,
            "-m",
            "durable_context_sync_harbor_adapter.main",
            "--output-dir",
            str(GENERATED_TASKS),
        ],
        env=environment,
        check=False,
    )
    if generated.returncode:
        return generated.returncode
    harbor = shutil.which(args.harbor) or args.harbor
    harbor_python = Path(harbor).with_name("python.exe" if os.name == "nt" else "python")
    validated = subprocess.run(
        [str(harbor_python), str(VALIDATOR), str(GENERATED_TASKS)], check=False
    )
    if validated.returncode:
        return validated.returncode
    environment["PYTHONUTF8"] = "1"
    extra = args.harbor_args[1:] if args.harbor_args[:1] == ["--"] else args.harbor_args
    return subprocess.run(
        [str(harbor), "run", "-c", str(JOB), *extra], env=environment, check=False
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
