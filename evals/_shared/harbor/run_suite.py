"""Prepare, validate, build, and run one repository-owned Harbor suite."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parents[3]
SHARED = REPO / "evals/_shared/harbor"
GENERATED_SUITES = {
    "delivery-partner": "delivery_partner_harbor_adapter",
    "docs-audit": "docs_audit_harbor_adapter",
    "durable-context-placement": "durable_context_placement_harbor_adapter",
    "durable-docs-writing": "durable_docs_writing_harbor_adapter",
    "plain-language": "plain_language_harbor_adapter",
    "research": "research_harbor_adapter",
    "skill-writing": "skill_writing_harbor_adapter",
}
IMAGE_BUILDS = (
    (
        REPO / "evals/_shared/harbor/codex-agent/Dockerfile",
        "local/skills-harbor-codex:0.147.0",
    ),
    (
        REPO / "evals/_shared/harbor/rewardkit/Dockerfile",
        "local/skills-harbor-rewardkit:0.1.7",
    ),
)


def run(command: list[str], *, env: dict[str, str] | None = None) -> None:
    print("+", subprocess.list2cmdline(command), flush=True)
    subprocess.run(command, cwd=REPO, env=env, check=True)


def suite_root(name: str) -> Path:
    root = REPO / "evals" / name
    if not (root / "harbor/job.yaml").is_file():
        raise ValueError(f"unknown Harbor suite: {name}")
    return root


def adapter_environment(root: Path) -> dict[str, str]:
    source = root / "harbor/adapter/src"
    env = os.environ.copy()
    existing = env.get("PYTHONPATH")
    entries = [str(source), str(SHARED)]
    if existing:
        entries.append(existing)
    env["PYTHONPATH"] = os.pathsep.join(entries)
    return env


def prepare_generated_suite(name: str, root: Path) -> None:
    package = GENERATED_SUITES.get(name)
    if package is None:
        return
    env = adapter_environment(root)
    output = root / "artifacts/generated-tasks"
    run([sys.executable, "-m", f"{package}.main", "--overwrite"], env=env)
    run(
        [
            sys.executable,
            str(root / "harbor/validate_generated_tasks.py"),
            str(output),
        ],
        env=env,
    )


def build_images() -> None:
    docker = shutil.which("docker")
    if docker is None:
        raise RuntimeError("docker is required to build the Harbor images")
    for dockerfile, tag in IMAGE_BUILDS:
        run(
            [
                docker,
                "build",
                "--file",
                str(dockerfile),
                "--tag",
                tag,
                str(REPO),
            ]
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", help="directory name below evals/")
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="materialize and validate generated tasks without Docker or model calls",
    )
    args, harbor_args = parser.parse_known_args()
    if harbor_args[:1] == ["--"]:
        harbor_args = harbor_args[1:]
    args.harbor_args = harbor_args
    return args


def main() -> int:
    args = parse_args()
    root = suite_root(args.suite)
    prepare_generated_suite(args.suite, root)
    if args.prepare_only:
        return 0
    build_images()
    harbor = shutil.which("harbor")
    if harbor is None:
        raise RuntimeError("harbor is required to run the suite")
    run(
        [
            harbor,
            "run",
            "--config",
            str(root / "harbor/job.yaml"),
            *args.harbor_args,
        ]
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
