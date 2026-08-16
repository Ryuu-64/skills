"""Validate a Harbor suite inside an evaluation workspace."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from baseline_contract import yaml_module
from harbor_adapter_runner import adapter_module_name


def harbor_job_config(repo_root: Path, skill: str) -> Path:
    return repo_root / "evals" / skill / "harbor" / "job.yaml"


def uses_harbor(repo_root: Path, skill: str) -> bool:
    return harbor_job_config(repo_root, skill).is_file()


def harbor_calibration_config(repo_root: Path, skill: str) -> Path:
    return repo_root / "evals" / skill / "harbor" / "calibration.toml"


def harbor_response_only_config(repo_root: Path, skill: str) -> Path:
    return repo_root / "evals" / skill / "harbor" / "response-only.toml"


def harbor_calibration_spec(repo_root: Path, skill: str) -> dict[str, Any] | None:
    config_path = harbor_calibration_config(repo_root, skill)
    if not config_path.is_file():
        return None
    config = tomllib.loads(config_path.read_text(encoding="utf-8-sig"))
    if config.get("schema_version") != 1:
        raise ValueError(f"{config_path}: schema_version must be 1")
    for key in ("image", "script", "artifacts"):
        if not isinstance(config.get(key), str) or not config[key]:
            raise ValueError(f"{config_path}: {key} must be a non-empty string")
    required_env = config.get("required_env")
    if not isinstance(required_env, list) or not required_env or not all(
        isinstance(name, str) and name for name in required_env
    ):
        raise ValueError(f"{config_path}: required_env must be a non-empty string list")
    for key in ("script", "artifacts"):
        resolved = (repo_root / config[key]).resolve()
        if not resolved.is_relative_to(repo_root.resolve()):
            raise ValueError(
                f"{config_path}: {key} must stay inside the evaluation workspace"
            )
    script = repo_root / config["script"]
    if not script.is_file():
        raise ValueError(f"{config_path}: calibration script is missing: {script}")
    return config


def _validate_adapter_cases(
    repo_root: Path,
    skill: str,
    job: dict[str, Any],
    *,
    require_adapter: bool = True,
    model_only: bool = False,
) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    eval_root = repo_root / "evals" / skill
    harbor_root = eval_root / "harbor"
    adapter_root = harbor_root / "adapter"
    cases_path = eval_root / "cases.yaml"
    if require_adapter:
        required_sources = (
            adapter_root / "pyproject.toml",
            harbor_root / "validate_generated_tasks.py",
        )
        for path in required_sources:
            if not path.is_file():
                errors.append({"code": "harbor.adapter_file", "message": f"{path}: missing"})
        try:
            adapter_module_name(adapter_root / "pyproject.toml")
        except (OSError, UnicodeError, tomllib.TOMLDecodeError, ValueError) as exc:
            errors.append({"code": "harbor.adapter_config", "message": str(exc)})
        template_root = adapter_root / "src"
        if not any(template_root.glob("*/task-template/common")):
            errors.append(
                {"code": "harbor.adapter_template", "message": f"{template_root}: common template missing"}
            )
    expected_dataset = f"evals/{skill}/artifacts/generated-tasks"
    datasets = job.get("datasets")
    paths = {
        row.get("path")
        for row in datasets
        if isinstance(row, dict) and isinstance(row.get("path"), str)
    } if isinstance(datasets, list) else set()
    if expected_dataset not in paths:
        errors.append(
            {
                "code": "harbor.adapter_dataset",
                "message": f"{harbor_job_config(repo_root, skill)}: dataset must include {expected_dataset}",
            }
        )
    try:
        suite = yaml_module().safe_load(cases_path.read_text(encoding="utf-8-sig"))
        cases = suite.get("cases") if isinstance(suite, dict) else None
        if not isinstance(cases, list) or not cases:
            raise ValueError("cases must be a non-empty list")
    except (OSError, UnicodeError, ValueError) as exc:
        errors.append({"code": "harbor.adapter_cases", "message": f"{cases_path}: {exc}"})
        return errors
    if model_only:
        execution = suite.get("execution")
        adjacent = execution.get("adjacent_skills") if isinstance(execution, dict) else None
        if (
            not isinstance(execution, dict)
            or execution.get("profile") != "isolated-skill-workspace"
            or not isinstance(adjacent, list)
            or not all(isinstance(value, str) and value for value in adjacent)
        ):
            errors.append(
                {
                    "code": "harbor.response_only_execution",
                    "message": f"{cases_path}: response-only suites require isolated-skill-workspace and adjacent_skills",
                }
            )
        else:
            agents = job.get("agents")
            installed = agents[0].get("skills") if isinstance(agents, list) and agents and isinstance(agents[0], dict) else None
            expected_skills = [skill, *adjacent]
            if installed != expected_skills:
                errors.append(
                    {
                        "code": "harbor.response_only_skills",
                        "message": f"{harbor_job_config(repo_root, skill)}: skills must match cases.yaml execution.adjacent_skills",
                    }
                )
    seen: set[str] = set()
    for index, case in enumerate(cases):
        location = f"{cases_path}: cases[{index}]"
        if not isinstance(case, dict):
            errors.append({"code": "harbor.case_manifest", "message": f"{location}: expected a mapping"})
            continue
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id or case_id in seen:
            errors.append({"code": "harbor.case_id", "message": f"{location}: invalid or duplicate id"})
            continue
        seen.add(case_id)
        if case.get("kind") not in {"routing", "behavior", "pressure"}:
            errors.append({"code": "harbor.case_kind", "message": f"{location}: invalid kind"})
        if not isinstance(case.get("critical"), bool):
            errors.append({"code": "harbor.case_critical", "message": f"{location}: critical must be boolean"})
        expected = case.get("expected")
        if not isinstance(expected, dict):
            errors.append({"code": "harbor.expected", "message": f"{location}: expected mapping is required"})
            continue
        if expected.get("activation") not in {"required", "forbidden"}:
            errors.append({"code": "harbor.activation", "message": f"{location}: invalid activation"})
        assertions = expected.get("assertions")
        if not isinstance(assertions, list) or not assertions:
            errors.append({"code": "harbor.assertions", "message": f"{location}: assertions are required"})
            continue
        assertion_ids = [
            row.get("id") for row in assertions if isinstance(row, dict)
        ]
        if len(assertion_ids) != len(assertions) or len(set(assertion_ids)) != len(assertions):
            errors.append({"code": "harbor.assertion_id", "message": f"{location}: assertion IDs must be unique"})
        for assertion in assertions:
            if not isinstance(assertion, dict):
                errors.append({"code": "harbor.assertion", "message": f"{location}: assertions must be mappings"})
                continue
            if assertion.get("grader") not in {"deterministic", "model", "human"}:
                errors.append({"code": "harbor.assertion_grader", "message": f"{location}: invalid grader"})
            elif model_only and assertion.get("grader") != "model":
                errors.append({"code": "harbor.response_only_grader", "message": f"{location}: response-only assertions must use the model grader"})
            if not isinstance(assertion.get("critical"), bool):
                errors.append({"code": "harbor.assertion_critical", "message": f"{location}: assertion critical must be boolean"})
    return errors

def validate_harbor_tasks(repo_root: Path, skill: str) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    try:
        harbor_calibration_spec(repo_root, skill)
    except (OSError, UnicodeError, tomllib.TOMLDecodeError, ValueError) as exc:
        errors.append({"code": "harbor.calibration_config", "message": str(exc)})
    job_path = harbor_job_config(repo_root, skill)
    job: dict[str, Any] = {}
    try:
        job = yaml_module().safe_load(job_path.read_text(encoding="utf-8-sig"))
        if not isinstance(job, dict):
            raise ValueError("expected a mapping")
        if job.get("n_attempts") != 1:
            errors.append(
                {"code": "harbor.job_attempts", "message": f"{job_path}: n_attempts must be 1"}
            )
        retry = job.get("retry")
        if not isinstance(retry, dict) or retry.get("max_retries") != 0:
            errors.append(
                {"code": "harbor.job_retries", "message": f"{job_path}: retry.max_retries must be 0"}
            )
    except (OSError, UnicodeError, ValueError) as exc:
        errors.append({"code": "harbor.job", "message": f"{job_path}: {exc}"})

    tasks_root = repo_root / "evals" / skill / "harbor" / "tasks"
    manifests = sorted(tasks_root.glob("*/case.yaml"))
    if not manifests:
        adapter_root = repo_root / "evals" / skill / "harbor" / "adapter"
        if (adapter_root / "pyproject.toml").is_file():
            errors.extend(_validate_adapter_cases(repo_root, skill, job))
            return errors
        response_only = harbor_response_only_config(repo_root, skill)
        if response_only.is_file():
            try:
                config = tomllib.loads(response_only.read_text(encoding="utf-8-sig"))
                if config.get("schema_version") != 1:
                    raise ValueError("schema_version must be 1")
                if not isinstance(config.get("judge_model"), str) or not config["judge_model"]:
                    raise ValueError("judge_model must be a non-empty string")
            except (OSError, UnicodeError, tomllib.TOMLDecodeError, ValueError) as exc:
                errors.append({"code": "harbor.response_only_config", "message": f"{response_only}: {exc}"})
            errors.extend(
                _validate_adapter_cases(
                    repo_root,
                    skill,
                    job,
                    require_adapter=False,
                    model_only=True,
                )
            )
            return errors
        errors.append({"code": "harbor.tasks_missing", "message": str(tasks_root)})
        return errors
    task_directories = {
        path.parent for path in tasks_root.glob("*/task.toml") if path.is_file()
    }
    manifest_directories = {path.parent for path in manifests}
    for task_root in sorted(task_directories - manifest_directories):
        errors.append(
            {"code": "harbor.case_manifest_missing", "message": str(task_root / "case.yaml")}
        )
    seen: set[str] = set()
    for manifest_path in manifests:
        try:
            manifest = yaml_module().safe_load(
                manifest_path.read_text(encoding="utf-8-sig")
            )
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(
                {"code": "harbor.case_manifest", "message": f"{manifest_path}: {exc}"}
            )
            continue
        if not isinstance(manifest, dict):
            errors.append(
                {"code": "harbor.case_manifest", "message": f"{manifest_path}: expected a mapping"}
            )
            continue
        case_id = manifest.get("id")
        if case_id != manifest_path.parent.name or case_id in seen:
            errors.append(
                {"code": "harbor.case_id", "message": f"{manifest_path}: invalid or duplicate id"}
            )
            continue
        seen.add(case_id)
        if manifest.get("schema_version") != 1:
            errors.append(
                {"code": "harbor.case_schema", "message": f"{manifest_path}: schema_version must be 1"}
            )
        if manifest.get("kind") not in {"routing", "behavior", "pressure"}:
            errors.append(
                {"code": "harbor.case_kind", "message": f"{manifest_path}: invalid kind"}
            )
        if manifest.get("activation") not in {"required", "forbidden"}:
            errors.append(
                {"code": "harbor.activation", "message": f"{manifest_path}: invalid activation"}
            )
        if manifest.get("workspace_policy", "unchanged") not in {
            "unchanged",
            "unconstrained",
        }:
            errors.append(
                {
                    "code": "harbor.workspace_policy",
                    "message": f"{manifest_path}: invalid workspace_policy",
                }
            )
        if not isinstance(manifest.get("critical"), bool):
            errors.append(
                {"code": "harbor.case_critical", "message": f"{manifest_path}: critical must be boolean"}
            )
        assertions = manifest.get("assertions")
        if not isinstance(assertions, list) or not assertions:
            errors.append(
                {"code": "harbor.assertions", "message": f"{manifest_path}: assertions are required"}
            )
            assertions = []
        assertion_ids = {
            row.get("id") for row in assertions if isinstance(row, dict)
        }
        if None in assertion_ids or len(assertion_ids) != len(assertions):
            errors.append(
                {"code": "harbor.assertion_id", "message": f"{manifest_path}: assertion IDs must be unique"}
            )
        for assertion in assertions:
            if not isinstance(assertion, dict):
                errors.append(
                    {"code": "harbor.assertion", "message": f"{manifest_path}: assertions must be mappings"}
                )
                continue
            if assertion.get("grader") not in {"deterministic", "model", "human"}:
                errors.append(
                    {"code": "harbor.assertion_grader", "message": f"{manifest_path}: invalid grader"}
                )
            if not isinstance(assertion.get("critical"), bool):
                errors.append(
                    {"code": "harbor.assertion_critical", "message": f"{manifest_path}: assertion critical must be boolean"}
                )
        task_root = manifest_path.parent
        for relative in ("instruction.md", "task.toml", "tests/Dockerfile", "tests/test.sh"):
            if not (task_root / relative).is_file():
                errors.append(
                    {"code": "harbor.task_file", "message": f"{task_root / relative}: missing"}
                )
        environment_root = task_root / "environment"
        for placeholder_name in (".keep", ".gitkeep"):
            for placeholder in environment_root.rglob(placeholder_name):
                try:
                    placeholder_size = placeholder.stat().st_size
                except OSError as exc:
                    errors.append(
                        {
                            "code": "harbor.workspace_placeholder",
                            "message": f"{placeholder}: {exc}",
                        }
                    )
                    continue
                if placeholder_size != 0:
                    errors.append(
                        {
                            "code": "harbor.workspace_placeholder",
                            "message": f"{placeholder}: placeholder must be empty",
                        }
                    )
        try:
            task_config = tomllib.loads(
                (task_root / "task.toml").read_text(encoding="utf-8-sig")
            )
            if task_config.get("task", {}).get("name") != f"skills/{case_id}":
                errors.append(
                    {"code": "harbor.task_name", "message": f"{task_root / 'task.toml'}: name mismatch"}
                )
            artifact_sources = {
                artifact.get("source")
                for artifact in task_config.get("artifacts", [])
                if isinstance(artifact, dict)
            }
            if (
                manifest.get("workspace_policy", "unchanged") == "unchanged"
                and "/app" not in artifact_sources
            ):
                errors.append(
                    {
                        "code": "harbor.workspace_artifact",
                        "message": (
                            f"{task_root / 'task.toml'}: unchanged workspace policy "
                            "requires the /app artifact"
                        ),
                    }
                )
        except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
            errors.append(
                {"code": "harbor.task_toml", "message": f"{task_root / 'task.toml'}: {exc}"}
            )
        judge_path = task_root / "tests" / "semantic" / "judge.toml"
        model_assertions = {
            row["id"]
            for row in assertions
            if isinstance(row, dict) and row.get("grader") == "model" and isinstance(row.get("id"), str)
        }
        if model_assertions:
            try:
                judge = tomllib.loads(judge_path.read_text(encoding="utf-8-sig"))
                judge_ids = {
                    row.get("id")
                    for row in judge.get("criterion", [])
                    if isinstance(row, dict)
                }
                if judge_ids != model_assertions:
                    errors.append(
                        {"code": "harbor.judge_ids", "message": f"{judge_path}: criterion IDs do not match case.yaml"}
                    )
            except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
                errors.append(
                    {"code": "harbor.judge_toml", "message": f"{judge_path}: {exc}"}
                )
    return errors
