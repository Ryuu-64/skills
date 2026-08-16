#!/usr/bin/env python3
"""Generate and validate generated tasks, then run Harbor."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Sequence

from runtime_contract import require_python_runtime

require_python_runtime()

import tomllib


def adapter_module_name(pyproject_path: Path) -> str:
    config = tomllib.loads(pyproject_path.read_text(encoding="utf-8-sig"))
    project = config.get("project")
    scripts = project.get("scripts") if isinstance(project, dict) else None
    if not isinstance(scripts, dict) or len(scripts) != 1:
        raise ValueError(f"{pyproject_path}: expected exactly one project script")
    target = next(iter(scripts.values()))
    if not isinstance(target, str):
        raise ValueError(f"{pyproject_path}: project script must be a string")
    module_name, separator, function_name = target.partition(":")
    if not separator or not module_name or not function_name:
        raise ValueError(
            f"{pyproject_path}: project script must use module:function syntax"
        )
    return module_name


def run_harbor_adapter(
    repo_root: Path,
    skill: str,
    *,
    harbor_executable: str,
    harbor_arguments: Sequence[str],
) -> int:
    harbor_root = repo_root / "evals" / skill / "harbor"
    adapter_root = harbor_root / "adapter"
    generated_tasks = repo_root / "evals" / skill / "artifacts" / "generated-tasks"
    validator = harbor_root / "validate_generated_tasks.py"
    job_config = harbor_root / "job.yaml"
    response_only = harbor_root / "response-only.toml"

    shutil.rmtree(generated_tasks, ignore_errors=True)
    environment = os.environ.copy()
    if response_only.is_file():
        generator = Path(__file__).with_name("harbor_response_only.py")
        generated_command = [
            sys.executable,
            str(generator),
            "--repo-root",
            str(repo_root),
            "--skill",
            skill,
            "--output-dir",
            str(generated_tasks),
        ]
    else:
        module_name = adapter_module_name(adapter_root / "pyproject.toml")
        environment["PYTHONPATH"] = os.pathsep.join(
            (str(adapter_root / "src"), str(Path(__file__).resolve().parent))
        )
        generated_command = [
            sys.executable,
            "-m",
            module_name,
            "--output-dir",
            str(generated_tasks),
        ]
    generated = subprocess.run(
        generated_command, cwd=repo_root, env=environment, check=False
    )
    if generated.returncode:
        return generated.returncode

    harbor = shutil.which(harbor_executable) or harbor_executable
    harbor_python = Path(harbor).with_name(
        "python.exe" if os.name == "nt" else "python"
    )
    if response_only.is_file():
        validation_command = [*generated_command, "--validate"]
        validation_command[0] = str(harbor_python)
    else:
        validation_command = [str(harbor_python), str(validator), str(generated_tasks)]
    validated = subprocess.run(validation_command, cwd=repo_root, check=False)
    if validated.returncode:
        return validated.returncode

    arguments = list(harbor_arguments)
    if arguments[:1] == ["--"]:
        arguments = arguments[1:]
    environment["PYTHONUTF8"] = "1"
    return subprocess.run(
        [str(harbor), "run", "-c", str(job_config), *arguments],
        cwd=repo_root,
        env=environment,
        check=False,
    ).returncode


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--skill", required=True)
    parser.add_argument("--harbor", default="harbor")
    parser.add_argument("harbor_args", nargs=argparse.REMAINDER)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    return run_harbor_adapter(
        args.repo_root.resolve(),
        args.skill,
        harbor_executable=args.harbor,
        harbor_arguments=args.harbor_args,
    )


if __name__ == "__main__":
    raise SystemExit(main())
