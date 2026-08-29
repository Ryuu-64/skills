"""Implementation for repository-owned Harbor suites."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[2]
SHARED = REPO / "evaluate-skills/assets/harbor"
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
        SHARED / "codex-agent/Dockerfile",
        "local/skills-harbor-codex:0.147.0",
    ),
    (
        SHARED / "rewardkit/Dockerfile",
        "local/skills-harbor-rewardkit:0.1.7",
    ),
)


def run(command: list[str], *, env: dict[str, str] | None = None) -> None:
    print("+", subprocess.list2cmdline(command), flush=True)
    subprocess.run(command, cwd=REPO, env=env, check=True)


def suite_root(name: str) -> Path:
    root = REPO / name / "evals"
    if not (root.parent / "SKILL.md").is_file():
        raise ValueError(f"unknown repository Skill: {name}")
    if not (root / "harbor/job.yaml").is_file():
        raise ValueError(f"unknown Harbor suite: {name}")
    return root


def materialize_runtime_job(root: Path, runtime_root: Path) -> Path:
    job = yaml.safe_load((root / "harbor/job.yaml").read_text(encoding="utf-8"))
    skills_root = runtime_root / "skills"
    for agent in job["agents"]:
        runtime_skills: list[str] = []
        for value in agent["skills"]:
            source = (REPO / value).resolve()
            if source.parent != REPO or not (source / "SKILL.md").is_file():
                raise ValueError(f"not a repository Skill directory: {value}")
            target = skills_root / source.name
            shutil.copytree(
                source,
                target,
                ignore=shutil.ignore_patterns(
                    "evals",
                    "tests",
                    "__pycache__",
                    "*.pyc",
                ),
                dirs_exist_ok=True,
            )
            runtime_skills.append(str(target))
        agent["skills"] = runtime_skills

    runtime_job = runtime_root / "job.yaml"
    runtime_job.write_text(
        yaml.safe_dump(job, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return runtime_job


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


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("suite", help="repository Skill name")
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="materialize and validate generated tasks without Docker or model calls",
    )


def run_repository_suite(args: argparse.Namespace) -> int:
    root = suite_root(args.suite)
    prepare_generated_suite(args.suite, root)
    if args.prepare_only:
        return 0
    build_images()
    harbor = shutil.which("harbor")
    if harbor is None:
        raise RuntimeError("harbor is required to run the suite")
    with tempfile.TemporaryDirectory(prefix=f"skills-harbor-{args.suite}-") as temp:
        runtime_job = materialize_runtime_job(root, Path(temp))
        run(
            [
                harbor,
                "run",
                "--config",
                str(runtime_job),
                *args.harbor_args,
            ]
        )
    return 0
