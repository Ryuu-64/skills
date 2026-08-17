"""Thin conversion from Agent Skills eval cases to a local Harbor dataset."""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Sequence

from process_execution import run_process
from skill_validation.eval_contract import safe_input_file


REWARDKIT_VERSION = "0.1.7"
TASK_SCHEMA_VERSION = "1.3"


def _toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _slug(value: object) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    return text[:48] or "case"


def select_cases(
    suite: dict[str, Any], case_ids: Sequence[str]
) -> list[dict[str, Any]]:
    cases = suite["evals"]
    if not case_ids:
        return list(cases)
    requested = list(dict.fromkeys(case_ids))
    by_id = {str(case["id"]): case for case in cases}
    unknown = [case_id for case_id in requested if case_id not in by_id]
    if unknown:
        raise ValueError("unknown eval IDs: " + ", ".join(unknown))
    return [by_id[case_id] for case_id in requested]


def _dockerfile() -> str:
    return f"""FROM ubuntu:24.04
RUN apt-get update \\
    && apt-get install -y --no-install-recommends ca-certificates curl git python3 python3-pip \\
    && pip3 install --break-system-packages --no-cache-dir harbor-rewardkit=={REWARDKIT_VERSION} \\
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY workspace/ /app/
"""


def _task_toml(task_name: str, network_mode: str, verifier_env: Sequence[str]) -> str:
    env_lines = "\n".join(
        f"{name} = {_toml_string('${' + name + '}')}" for name in verifier_env
    )
    return f"""schema_version = {_toml_string(TASK_SCHEMA_VERSION)}
artifacts = [{{ source = "/app" }}]

[task]
name = {_toml_string("evaluate-skills/" + task_name)}
description = {_toml_string("Agent Skill evaluation " + task_name)}
authors = []
keywords = ["agent-skills", "evaluation"]

[agent]
timeout_sec = 900.0

[verifier]
timeout_sec = 600.0

[verifier.env]
{env_lines}

[environment]
network_mode = {_toml_string(network_mode)}
"""


def _judge_toml(case: dict[str, Any], judge: str, judge_model: str | None) -> str:
    lines = [
        "[judge]",
        f"judge = {_toml_string(judge)}",
        'mode = "batched"',
        "timeout = 600",
        "isolated = true",
        'atif-trajectory = "/logs/agent/trajectory.json"',
        f"reference = {_toml_string(case['expected_output'])}",
    ]
    if judge_model:
        lines.append(f"model = {_toml_string(judge_model)}")
    criteria = list(case.get("assertions", []))
    if not criteria:
        criteria = [case["expected_output"]]
    for index, statement in enumerate(criteria, start=1):
        lines.extend(
            [
                "",
                "[[criterion]]",
                f'id = "assertion-{index}"',
                f"description = {_toml_string(statement)}",
                'type = "binary"',
            ]
        )
    lines.extend(["", "[scoring]", 'aggregation = "required_pass"', ""])
    return "\n".join(lines)


def _copy_inputs(skill_root: Path, case: dict[str, Any], workspace: Path) -> None:
    workspace.mkdir(parents=True)
    for relative in case.get("files", []):
        source = safe_input_file(skill_root, relative)
        if source is None or not source.is_file() or source.is_symlink():
            raise ValueError(f"invalid input file: {relative}")
        destination = workspace / Path(*Path(relative).parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def materialize_dataset(
    suite: dict[str, Any],
    skill_root: Path,
    artifact_dir: Path,
    *,
    judge: str,
    judge_model: str | None,
    case_ids: Sequence[str] = (),
    network_mode: str = "public",
    verifier_env: Sequence[str] = (),
) -> tuple[Path, dict[str, Any]]:
    skill_root = skill_root.resolve()
    artifacts = artifact_dir.resolve()
    if network_mode not in {"public", "no-network"}:
        raise ValueError("network mode must be public or no-network")
    invalid_env = [
        name
        for name in verifier_env
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name)
    ]
    if invalid_env:
        raise ValueError(
            "invalid verifier environment names: " + ", ".join(invalid_env)
        )
    if (
        artifacts == skill_root
        or artifacts.is_relative_to(skill_root)
        or skill_root.is_relative_to(artifacts)
    ):
        raise ValueError(
            "artifact directory and target skill must not contain each other"
        )
    dataset = artifacts / "dataset"
    if dataset.exists():
        raise ValueError(f"generated dataset already exists: {dataset}")
    artifacts.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".dataset-", dir=artifacts))
    selected = select_cases(suite, case_ids)
    manifest_cases: list[dict[str, Any]] = []
    try:
        for index, case in enumerate(selected, start=1):
            task_name = f"eval-{index:03d}-{_slug(case['id'])}"
            task = staging / task_name
            environment = task / "environment"
            tests = task / "tests"
            environment.mkdir(parents=True)
            tests.mkdir()
            _copy_inputs(skill_root, case, environment / "workspace")
            (environment / "Dockerfile").write_text(_dockerfile(), encoding="utf-8")
            (task / "instruction.md").write_text(
                case["prompt"].rstrip() + "\n", encoding="utf-8"
            )
            (task / "task.toml").write_text(
                _task_toml(task_name, network_mode, verifier_env), encoding="utf-8"
            )
            (tests / "judge.toml").write_text(
                _judge_toml(case, judge, judge_model), encoding="utf-8"
            )
            (tests / "reward.toml").write_text(
                '[[reward]]\nname = "reward"\naggregation = "all_pass"\n',
                encoding="utf-8",
            )
            test_script = tests / "test.sh"
            test_script.write_text(
                "#!/bin/sh\nset -eu\nrewardkit /tests --workspace /app "
                "--output /logs/verifier/reward.json\n",
                encoding="utf-8",
            )
            test_script.chmod(0o755)
            manifest_cases.append(
                {
                    "id": case["id"],
                    "task_name": task_name,
                    "assertion_count": len(case.get("assertions", [])) or 1,
                }
            )
        manifest = {
            "schema_version": 1,
            "skill_name": suite["skill_name"],
            "cases": manifest_cases,
        }
        (staging / "evaluation-manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        staging.rename(dataset)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return dataset, manifest


def harbor_command(
    dataset: Path,
    jobs_dir: Path,
    *,
    job_name: str,
    agent: str,
    model: str,
    skill: Path | None,
    environment: str | None = None,
    executable: str = "harbor",
) -> list[str]:
    command = [
        executable,
        "run",
        "-p",
        str(dataset.resolve()),
        "-a",
        agent,
        "-m",
        model,
        "--job-name",
        job_name,
        "-o",
        str(jobs_dir.resolve()),
        "--yes",
    ]
    if skill is not None:
        command.extend(["--skill", str(skill.resolve())])
    if environment is not None:
        command.extend(["--env", environment])
    return command


def run_condition(
    dataset: Path,
    jobs_dir: Path,
    *,
    condition: str,
    agent: str,
    model: str,
    skill: Path | None,
    environment: str | None,
    executable: str,
    timeout: float,
    run_id: str,
) -> dict[str, Any]:
    job_name = f"evaluate-skills-{condition}-{run_id}"
    command = harbor_command(
        dataset,
        jobs_dir,
        job_name=job_name,
        agent=agent,
        model=model,
        skill=skill,
        environment=environment,
        executable=executable,
    )
    result = run_process(
        command,
        dataset.parent,
        timeout=timeout,
        output_limit=20_000,
        output_encoding="utf-8",
    )
    return {
        "condition": condition,
        "job_name": job_name,
        "job_dir": str((jobs_dir / job_name).resolve()),
        "skill": str(skill.resolve()) if skill is not None else None,
        "execution": result,
    }
