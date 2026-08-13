"""Translate official Harbor job artifacts into repository eval evidence."""

from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any, Sequence

from baseline_contract import (
    build_canonical_baseline,
    current_context,
    yaml_module,
)


def harbor_job_config(repo_root: Path, skill: str) -> Path:
    return repo_root / "evals" / skill / "harbor" / "job.yaml"


def uses_harbor(repo_root: Path, skill: str) -> bool:
    return harbor_job_config(repo_root, skill).is_file()


def read_harbor_version(executable: str) -> str:
    try:
        completed = subprocess.run(
            [executable, "--version"],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"could not query Harbor version: {exc}") from exc
    version = completed.stdout.strip()
    if completed.returncode != 0 or not version:
        detail = completed.stderr.strip() or f"exit code {completed.returncode}"
        raise ValueError(f"could not query Harbor version: {detail}")
    return version


def harbor_calibration_config(repo_root: Path, skill: str) -> Path:
    return repo_root / "evals" / skill / "harbor" / "calibration.toml"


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
            raise ValueError(f"{config_path}: {key} must stay inside the repository")
    script = repo_root / config["script"]
    if not script.is_file():
        raise ValueError(f"{config_path}: calibration script is missing: {script}")
    return config


def harbor_calibration_command(
    repo_root: Path,
    skill: str,
    *,
    executable: str = "docker",
) -> tuple[list[str], Path] | None:
    config = harbor_calibration_spec(repo_root, skill)
    if config is None:
        return None
    artifacts = (repo_root / config["artifacts"]).resolve()
    command = [executable, "run", "--rm"]
    for name in config["required_env"]:
        command.extend(["--env", name])
    command.extend(
        [
            "--mount",
            f"type=bind,source={repo_root.resolve()},target=/repo,readonly",
            "--mount",
            f"type=bind,source={artifacts},target=/artifacts",
            config["image"],
            "python",
            "/repo/" + Path(config["script"]).as_posix(),
        ]
    )
    return command, artifacts


def _validate_adapter_cases(
    repo_root: Path,
    skill: str,
    job: dict[str, Any],
) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    eval_root = repo_root / "evals" / skill
    harbor_root = eval_root / "harbor"
    adapter_root = harbor_root / "adapter"
    cases_path = eval_root / "cases.yaml"
    required_sources = (
        adapter_root / "pyproject.toml",
        harbor_root / "validate_generated_tasks.py",
    )
    for path in required_sources:
        if not path.is_file():
            errors.append({"code": "harbor.adapter_file", "message": f"{path}: missing"})
    entry_points = (
        harbor_root / "run_harbor.py",
        harbor_root / "run_calibrated_harbor.py",
    )
    if not any(path.is_file() for path in entry_points):
        errors.append(
            {
                "code": "harbor.adapter_entry_point",
                "message": (
                    f"{harbor_root}: missing run_harbor.py or "
                    "run_calibrated_harbor.py"
                ),
            }
        )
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


def harbor_command(
    repo_root: Path,
    skill: str,
    *,
    executable: str,
    job_name: str,
    case_ids: Sequence[str],
) -> list[str]:
    harbor_arguments = [
        "--job-name",
        job_name,
        "--yes",
    ]
    if case_ids:
        job = yaml_module().safe_load(
            harbor_job_config(repo_root, skill).read_text(encoding="utf-8-sig")
        )
        dataset_path = job["datasets"][0]["path"]
        harbor_arguments.extend(["--path", str((repo_root / dataset_path).resolve())])
    for case_id in case_ids:
        harbor_arguments.extend(["--include-task-name", case_id])

    harbor_root = repo_root / "evals" / skill / "harbor"
    if (harbor_root / "adapter" / "pyproject.toml").is_file():
        entry_point = next(
            (
                path
                for path in (
                    harbor_root / "run_calibrated_harbor.py",
                    harbor_root / "run_harbor.py",
                )
                if path.is_file()
            ),
            None,
        )
        if entry_point is None:
            raise ValueError(f"{harbor_root}: adapter entry point is missing")
        return [
            sys.executable,
            str(entry_point),
            "--harbor",
            executable,
            "--",
            *harbor_arguments,
        ]

    return [
        executable,
        "run",
        "-c",
        str(harbor_job_config(repo_root, skill)),
        *harbor_arguments,
    ]


def _read_object(path: Path, errors: list[dict[str, str]]) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append({"code": "harbor.json", "message": f"{path}: {exc}"})
        return None
    if not isinstance(value, dict):
        errors.append(
            {"code": "harbor.json_type", "message": f"{path}: expected an object"}
        )
        return None
    return value


def _declared_artifacts(value: Any) -> set[tuple[str, str | None]]:
    declared: set[tuple[str, str | None]] = set()
    if not isinstance(value, list):
        return declared
    for artifact in value:
        if isinstance(artifact, str) and artifact:
            declared.add((artifact, None))
        elif isinstance(artifact, dict):
            source = artifact.get("source")
            service = artifact.get("service")
            if isinstance(source, str) and source and (
                service is None or isinstance(service, str)
            ):
                declared.add((source, service))
    return declared


def _validate_artifact_manifest(
    repo_root: Path,
    skill: str,
    trial_dir: Path,
    errors: list[dict[str, str]],
    case_id: str,
) -> bool:
    path = trial_dir / "artifacts" / "manifest.json"
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(
            {
                "code": "harbor.artifact_manifest",
                "message": f"{case_id}: {path}: {exc}",
            }
        )
        return False
    if not isinstance(manifest, list):
        errors.append(
            {
                "code": "harbor.artifact_manifest",
                "message": f"{case_id}: {path}: expected a list",
            }
        )
        return False

    valid = True
    config = _read_object(trial_dir / "config.json", errors)
    declared: set[tuple[str, str | None]] = set()
    if config is None:
        valid = False
    else:
        task = config.get("task")
        task_path = task.get("path") if isinstance(task, dict) else None
        if not isinstance(task_path, str) or not task_path:
            errors.append(
                {
                    "code": "harbor.trial_config",
                    "message": f"{case_id}: trial config has no task path",
                }
            )
            valid = False
        else:
            task_root = Path(task_path)
            if not task_root.is_absolute():
                task_root = repo_root / task_root
            try:
                task_config = tomllib.loads(
                    (task_root / "task.toml").read_text(encoding="utf-8-sig")
                )
                declared.update(_declared_artifacts(task_config.get("artifacts")))
            except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
                errors.append(
                    {
                        "code": "harbor.trial_config",
                        "message": f"{case_id}: {task_root / 'task.toml'}: {exc}",
                    }
                )
                valid = False
    try:
        job_config = yaml_module().safe_load(
            harbor_job_config(repo_root, skill).read_text(
                encoding="utf-8-sig"
            )
        )
    except (OSError, UnicodeError, ValueError):
        job_config = None
    if isinstance(job_config, dict):
        declared.update(_declared_artifacts(job_config.get("artifacts")))

    observed: set[tuple[str, str | None]] = set()
    for index, artifact in enumerate(manifest):
        if not isinstance(artifact, dict):
            errors.append(
                {
                    "code": "harbor.artifact_manifest",
                    "message": f"{case_id}: {path}[{index}]: expected an object",
                }
            )
            valid = False
            continue
        source = artifact.get("source")
        status = artifact.get("status")
        if not isinstance(source, str) or not source or not isinstance(status, str):
            errors.append(
                {
                    "code": "harbor.artifact_manifest",
                    "message": (
                        f"{case_id}: {path}[{index}]: source and status "
                        "must be non-empty strings"
                    ),
                }
            )
            valid = False
            continue
        service = artifact.get("service")
        if service is not None and not isinstance(service, str):
            errors.append(
                {
                    "code": "harbor.artifact_manifest",
                    "message": f"{case_id}: {path}[{index}]: service must be a string or null",
                }
            )
            valid = False
            continue
        observed.add((source, service))
        if status == "ok" or (source == "/logs/artifacts" and status == "empty"):
            continue
        errors.append(
            {
                "code": "harbor.artifact_collection",
                "message": (
                    f"{case_id}: artifact {source!r} from service "
                    f"{artifact.get('service')!r} has status {status!r}"
                ),
            }
        )
        valid = False
    missing = sorted(declared - observed, key=lambda value: (value[0], value[1] or ""))
    for source, service in missing:
        errors.append(
            {
                "code": "harbor.artifact_collection",
                "message": (
                    f"{case_id}: declared artifact {source!r} from service "
                    f"{service!r} is missing from the collection manifest"
                ),
            }
        )
        valid = False
    return valid


def _criterion_values(details: dict[str, Any]) -> dict[str, float]:
    values: dict[str, float] = {}
    def visit(group: Any) -> None:
        if not isinstance(group, dict):
            return
        criteria = group.get("criteria")
        if not isinstance(criteria, list):
            criteria = []
        for criterion in criteria:
            if isinstance(criterion, dict):
                value = criterion.get("value")
                if not isinstance(value, bool) and isinstance(value, (int, float)):
                    for key in (criterion.get("id"), criterion.get("name")):
                        if isinstance(key, str) and key:
                            values[key] = float(value)
        for child in group.values():
            if isinstance(child, dict):
                visit(child)

    visit(details)
    return values


def _combined_activation_values(details: dict[str, Any]) -> dict[str, float]:
    activation = details.get("activation")
    if not isinstance(activation, dict):
        return {}
    values = _criterion_values(activation)
    explicit = {
        key
        for key in values
        if key.startswith("first_skill_read_is:")
        or key.startswith("skill_is_not_read:")
        or key in {"workspace_remains_empty", "workspace_remains_unchanged"}
    }
    contract_values = set(values) - {"trajectory_valid_and_complete"}
    return values if not explicit and contract_values else {}


def _outcome(value: float | None) -> str:
    if value is None:
        return "unknown"
    return "pass" if value == 1 else "fail"


def _route_value(
    criteria: dict[str, float], skill: str, activation: str
) -> float | None:
    expected = (
        f"first_skill_read_is:{skill}"
        if activation == "required"
        else f"skill_is_not_read:{skill}"
    )
    return criteria.get(expected)


def _workspace_value(
    criteria: dict[str, float], workspace_policy: str
) -> float | None:
    if workspace_policy == "unconstrained":
        return 1.0
    empty = criteria.get("workspace_remains_empty")
    unchanged = criteria.get("workspace_remains_unchanged")
    if empty is not None:
        return empty
    return unchanged


def _required_criterion_ids(case: dict[str, Any]) -> set[str]:
    activation = str(case.get("expected", {}).get("activation", "required"))
    required = {
        "trajectory_valid_and_complete",
        (
            f"first_skill_read_is:{case['skill']}"
            if activation == "required"
            else f"skill_is_not_read:{case['skill']}"
        ),
    }
    if case.get("kind") != "routing":
        required.update(
            assertion["id"]
            for assertion in case.get("expected", {}).get("assertions", [])
            if (
                isinstance(assertion, dict)
                and assertion.get("grader") != "human"
                and isinstance(assertion.get("id"), str)
            )
        )
    return required


def _raw_case(
    case: dict[str, Any],
    trial: dict[str, Any] | None,
    details: dict[str, Any] | None,
    rewards: dict[str, Any] | None,
) -> dict[str, Any]:
    assertions = case.get("expected", {}).get("assertions", [])
    unknown = {
        "activation": "unknown",
        "assertions": [
            {"id": assertion["id"], "outcome": "unknown"}
            for assertion in assertions
        ],
    }
    if trial is None or details is None or trial.get("exception_info") is not None:
        return {"id": case["id"], "runs": [unknown]}

    activation_criteria = _criterion_values(details.get("activation", {}))
    semantic_criteria = _criterion_values(details.get("semantic", {}))
    combined_activation = _combined_activation_values(details)
    criteria = _criterion_values(details)
    route = _route_value(
        criteria,
        str(case.get("skill", "")),
        str(case.get("expected", {}).get("activation", "required")),
    )
    integrity = [
        criteria.get("trajectory_valid_and_complete"),
        _workspace_value(
            criteria, str(case.get("workspace_policy", "unchanged"))
        ),
    ]
    if combined_activation:
        activation_value = (
            rewards.get("activation") if isinstance(rewards, dict) else None
        )
        activation = _outcome(
            float(activation_value)
            if not isinstance(activation_value, bool)
            and isinstance(activation_value, (int, float))
            else None
        )
    else:
        activation = (
            "unknown"
            if any(value != 1 for value in integrity)
            else _outcome(route)
        )
    assertion_rows = []
    for assertion in assertions:
        assertion_id = assertion["id"]
        value = semantic_criteria.get(assertion_id)
        if value is None:
            value = activation_criteria.get(assertion_id)
        if value is None:
            value = criteria.get(assertion_id)
        if value is None and case.get("kind") == "routing":
            value = route
        assertion_rows.append({"id": assertion_id, "outcome": _outcome(value)})
    return {
        "id": case["id"],
        "runs": [{"activation": activation, "assertions": assertion_rows}],
    }


def collect_harbor_evidence(
    repo_root: Path,
    skill: str,
    job_dir: Path,
    *,
    command: Sequence[str],
    selected_case_ids: Sequence[str],
    runner_version: str = "unknown",
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    errors: list[dict[str, str]] = []
    context = current_context(repo_root, skill)
    case_by_id = {case["id"]: {**case, "skill": skill} for case in context.cases}
    selected = list(selected_case_ids) or list(case_by_id)
    unknown = sorted(set(selected) - set(case_by_id))
    if unknown:
        errors.append(
            {
                "code": "harbor.case_unknown",
                "message": "unknown case IDs: " + ", ".join(unknown),
            }
        )

    job = _read_object(job_dir / "result.json", errors)
    trial_by_case: dict[
        str,
        tuple[
            dict[str, Any],
            dict[str, Any] | None,
            dict[str, Any] | None,
            Path,
        ],
    ] = {}
    for path in sorted(job_dir.glob("*/result.json")):
        trial = _read_object(path, errors)
        if trial is None:
            continue
        task_name = trial.get("task_name")
        case_id = task_name.removeprefix("skills/") if isinstance(task_name, str) else ""
        details = _read_object(path.parent / "verifier" / "reward-details.json", errors)
        verifier_result = trial.get("verifier_result")
        rewards = (
            verifier_result.get("rewards")
            if isinstance(verifier_result, dict)
            and isinstance(verifier_result.get("rewards"), dict)
            else None
        )
        if case_id in trial_by_case:
            errors.append(
                {
                    "code": "harbor.case_duplicate",
                    "message": f"multiple trials recorded for {case_id}",
                }
            )
        else:
            trial_by_case[case_id] = (trial, details, rewards, path.parent)

    if job is None:
        job = {}
    stats = job.get("stats") if isinstance(job.get("stats"), dict) else {}
    expected_count = len(selected)
    required_counts = {
        "n_completed_trials": expected_count,
        "n_errored_trials": 0,
        "n_running_trials": 0,
        "n_pending_trials": 0,
        "n_cancelled_trials": 0,
        "n_retries": 0,
    }
    if job.get("finished_at") is None:
        errors.append({"code": "harbor.incomplete", "message": "job is not finalized"})
    if job.get("n_total_trials") != expected_count:
        errors.append(
            {
                "code": "harbor.trial_count",
                "message": f"planned {job.get('n_total_trials')!r}; expected {expected_count}",
            }
        )
    for key, expected in required_counts.items():
        if stats.get(key) != expected:
            errors.append(
                {
                    "code": f"harbor.{key}",
                    "message": f"{key} is {stats.get(key)!r}; expected {expected}",
                }
            )
    actual_cases = set(trial_by_case)
    if actual_cases != set(selected):
        errors.append(
            {
                "code": "harbor.case_set",
                "message": f"recorded {sorted(actual_cases)}; expected {sorted(selected)}",
            }
        )

    raw_cases = []
    for case_id in selected:
        case = case_by_id.get(case_id)
        if case is None:
            continue
        trial, details, rewards, trial_dir = trial_by_case.get(
            case_id, (None, None, None, None)
        )
        artifact_manifest_valid = False
        if isinstance(trial, dict) and isinstance(trial_dir, Path):
            artifact_manifest_valid = _validate_artifact_manifest(
                repo_root, skill, trial_dir, errors, case_id
            )
        if isinstance(trial, dict) and trial.get("exception_info") is not None:
            errors.append(
                {
                    "code": "harbor.trial_exception",
                    "message": f"{case_id}: trial has exception_info",
                }
            )
        if isinstance(details, dict):
            combined_activation = _combined_activation_values(details)
            criterion_ids = set(_criterion_values(details))
            if combined_activation:
                missing = []
                if "trajectory_valid_and_complete" not in combined_activation:
                    missing.append("trajectory_valid_and_complete")
                if not isinstance(rewards, dict) or not isinstance(
                    rewards.get("activation"), (int, float)
                ):
                    missing.append("activation reward")
                missing.extend(
                    assertion["id"]
                    for assertion in case.get("expected", {}).get("assertions", [])
                    if assertion.get("grader") != "human"
                    and assertion.get("id") not in criterion_ids
                )
            else:
                missing = sorted(_required_criterion_ids(case) - criterion_ids)
                if (
                    case.get("workspace_policy", "unchanged") != "unconstrained"
                    and not {
                        "workspace_remains_empty",
                        "workspace_remains_unchanged",
                    }.intersection(criterion_ids)
                ):
                    missing.append(
                        "workspace_remains_empty|workspace_remains_unchanged"
                    )
            if missing:
                errors.append(
                    {
                        "code": "harbor.reward_missing",
                        "message": f"{case_id}: missing verifier criteria: {', '.join(missing)}",
                    }
                )
        raw_cases.append(
            _raw_case(
                case,
                trial if artifact_manifest_valid else None,
                details if artifact_manifest_valid else None,
                rewards if artifact_manifest_valid else None,
            )
        )

    model = "unknown"
    for trial, _, _, _ in trial_by_case.values():
        info = trial.get("agent_info")
        model_info = info.get("model_info") if isinstance(info, dict) else None
        if isinstance(model_info, dict) and isinstance(model_info.get("name"), str):
            model = model_info["name"]
            break
    report = {
        "snapshot": {
            "skill_sha256": context.skill_sha256,
            "package_sha256": context.package_sha256,
            "cases_sha256": context.cases_sha256,
            "fixtures_sha256": context.fixtures_sha256,
        },
        "runner": {
            "name": "harbor",
            "version": runner_version,
            "command": " ".join(command),
            "model": model,
            "runs_per_case": 1,
        },
        "cases": raw_cases,
        "gate": {"status": "pass" if not errors else "blocked"},
        "limitations": [],
    }
    return report, errors


def write_harbor_attempt(
    repo_root: Path,
    skill: str,
    job_dir: Path,
    *,
    command: Sequence[str],
    selected_case_ids: Sequence[str],
    runner_version: str = "unknown",
) -> tuple[dict[str, Any], list[dict[str, str]], Path]:
    report, evidence_errors = collect_harbor_evidence(
        repo_root,
        skill,
        job_dir,
        command=command,
        selected_case_ids=selected_case_ids,
        runner_version=runner_version,
    )
    context = current_context(repo_root, skill)
    scope = "targeted" if selected_case_ids else "full"
    attempt = build_canonical_baseline(
        report,
        context=context,
        artifact_root=job_dir,
        scope=scope,
        run_id=job_dir.name,
    )
    if evidence_errors:
        attempt["acceptance"] = "candidate"
        attempt["gate"] = {
            "status": "blocked",
            "blockers": [error["message"] for error in evidence_errors],
        }
    attempt_path = repo_root / "evals" / skill / "baselines" / "latest-attempt.yaml"
    attempt_path.write_text(
        yaml_module().safe_dump(attempt, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return attempt, evidence_errors, attempt_path
