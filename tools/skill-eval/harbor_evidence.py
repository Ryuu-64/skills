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
from harbor_adapter_runner import adapter_module_name
from harbor_contract import harbor_calibration_spec, harbor_job_config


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
    if (harbor_root / "adapter" / "pyproject.toml").is_file() or (
        harbor_root / "response-only.toml"
    ).is_file():
        runner = Path(__file__).with_name("harbor_adapter_runner.py")
        return [
            sys.executable,
            str(runner),
            "--repo-root",
            str(repo_root.resolve()),
            "--skill",
            skill,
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
        or key in {
            "workspace_remains_empty",
            "workspace_remains_unchanged",
            "fixture_and_access_boundaries_preserved",
        }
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
    boundary = criteria.get("fixture_and_access_boundaries_preserved")
    if empty is not None:
        return empty
    if unchanged is not None:
        return unchanged
    return boundary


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
                        "fixture_and_access_boundaries_preserved",
                    }.intersection(criterion_ids)
                ):
                    missing.append(
                        "workspace_remains_empty|workspace_remains_unchanged|"
                        "fixture_and_access_boundaries_preserved"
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
