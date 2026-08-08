"""Validate behavior-runner artifact contracts."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from baseline_contract import current_context, sha256_package, yaml_module
from runner_support import adapter_identity, file_sha256_or_none, sha256_file, sha256_tree

def frozen_snapshot_files(snapshot_path: Path, manifest_path: Path) -> dict[str, str]:
    entries = (
        (path.relative_to(snapshot_path).as_posix(), path)
        for path in snapshot_path.rglob("*")
        if path.is_file() and path.resolve() != manifest_path.resolve()
    )
    return {
        relative: sha256_file(path)
        for relative, path in sorted(entries, key=lambda row: row[0])
    }

def artifact_errors(
    repo_root: Path,
    artifact_root: Path,
    attempt: dict[str, Any],
    *,
    skill: str,
    expected_model: str,
    expected_grader_model: str | None = None,
    expected_case_ids: list[str] | None = None,
    expected_schedule_seed: int | None = None,
    expected_target_adapter: dict[str, str | None] | None = None,
    expected_grader_adapter: dict[str, str | None] | None = None,
) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    try:
        expected_location = (
            artifact_root.resolve().relative_to(repo_root.resolve()).as_posix()
        )
    except ValueError:
        expected_location = None
        errors.append(
            {
                "code": "behavior.artifact_location",
                "message": "fresh artifact root is outside the repository",
            }
        )
    artifacts = attempt.get("artifacts")
    if not isinstance(artifacts, dict):
        errors.append(
            {
                "code": "behavior.artifact_identity",
                "message": "attempt.artifacts must identify the fresh artifact root",
            }
        )
    else:
        if artifacts.get("run_id") != artifact_root.name:
            errors.append(
                {
                    "code": "behavior.artifact_run_id",
                    "message": "attempt artifact run_id does not match the fresh run",
                }
            )
        if expected_location is not None and artifacts.get("location") != expected_location:
            errors.append(
                {
                    "code": "behavior.artifact_location",
                    "message": "attempt artifact location does not match the fresh run",
                }
            )
    runner = attempt.get("runner")
    shared_runner = isinstance(runner, dict) and runner.get("name") == "shared-skill-eval"
    if not isinstance(runner, dict) or runner.get("model") != expected_model:
        errors.append(
            {
                "code": "behavior.model_mismatch",
                "message": "attempt runner model does not match the requested model",
            }
        )
    if expected_grader_model is not None and (
        not isinstance(runner, dict)
        or runner.get("grader_model") != expected_grader_model
    ):
        errors.append(
            {
                "code": "behavior.grader_model_mismatch",
                "message": "attempt grader model does not match the requested grader model",
            }
        )
    if expected_grader_model is not None:
        support_contracts = {
            "model_grader_support_sha256": repo_root / "skill-writing" / "scripts" / "model_grader_support.py",
            "runner_support_sha256": repo_root / "skill-writing" / "scripts" / "runner_support.py",
        }
        for field, support_path in support_contracts.items():
            support_hash = file_sha256_or_none(support_path)
            if (
                support_hash is None
                or not isinstance(runner, dict)
                or runner.get(field) != support_hash
            ):
                errors.append(
                    {
                        "code": "behavior.grader_support_contract",
                        "message": f"attempt is not bound to current {support_path.name}",
                    }
                )
        fixture_path = repo_root / "evals" / skill / "grader-calibration.yaml"
        fixture_hash = file_sha256_or_none(fixture_path)
        if (
            fixture_hash is None
            or not isinstance(runner, dict)
            or runner.get("grader_calibration_sha256") != fixture_hash
        ):
            errors.append(
                {
                    "code": "behavior.grader_calibration_contract",
                    "message": "attempt is not bound to the current grader calibration fixture",
                }
            )
        expected_calibration: dict[str, dict[str, str]] = {}
        try:
            fixture = yaml_module().safe_load(fixture_path.read_text(encoding="utf-8"))
            for row in fixture["cases"]:
                expected_calibration[row["id"]] = {
                    "category": row["category"],
                    "human_label": row["human_label"],
                    "assertion_id": row["assertion"]["id"],
                }
        except (OSError, UnicodeError, TypeError, KeyError) as exc:
            errors.append(
                {
                    "code": "behavior.grader_calibration_contract",
                    "message": f"cannot load grader calibration contract: {exc}",
                }
            )
        calibration_path = artifact_root / "grader-calibration" / "calibration.json"
        try:
            calibration = json.loads(calibration_path.read_text(encoding="utf-8"))
            if not isinstance(calibration, dict):
                raise ValueError("calibration report must be a JSON object")
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            calibration = None
            errors.append(
                {
                    "code": "behavior.grader_calibration_artifact",
                    "message": f"missing or malformed grader calibration report: {exc}",
                }
            )
        if calibration is not None:
            if (
                calibration.get("model") != expected_grader_model
                or calibration.get("fixture_sha256") != fixture_hash
                or calibration.get("status") != "pass"
                or (
                    skill == "diagnose"
                    and (
                        calibration.get("call_count") != 1
                        or calibration.get("fixture_count")
                        != len(expected_calibration)
                    )
                )
            ):
                errors.append(
                    {
                        "code": "behavior.grader_calibration_identity",
                        "message": "grader calibration report has stale identity or did not pass",
                    }
                )
            rows = calibration.get("results")
            reported = (
                {row.get("id"): row for row in rows if isinstance(row, dict)}
                if isinstance(rows, list)
                else {}
            )
            if set(reported) != set(expected_calibration):
                errors.append(
                    {
                        "code": "behavior.grader_calibration_results",
                        "message": "grader calibration results do not cover the fixture exactly",
                    }
                )
            for case_id, contract in expected_calibration.items():
                row = reported.get(case_id, {})
                if (
                    row.get("category") != contract["category"]
                    or row.get("human_label") != contract["human_label"]
                    or row.get("observed") != contract["human_label"]
                    or row.get("match") is not True
                ):
                    errors.append(
                        {
                            "code": "behavior.grader_calibration_results",
                            "message": f"grader calibration result mismatch: {case_id}",
                        }
                    )
                    continue
                receipt_path = (
                    artifact_root
                    / "grader-calibration"
                    / "model-grader"
                    / "fixture-batch-grade.json"
                    if skill == "diagnose" or shared_runner
                    else artifact_root
                    / "grader-calibration"
                    / case_id
                    / "model-grader"
                    / "model-grade.json"
                ).resolve()
                receipt_hash = file_sha256_or_none(receipt_path)
                try:
                    receipt_identity = (
                        isinstance(row.get("receipt"), str)
                        and Path(row["receipt"]).resolve() == receipt_path
                    )
                except OSError:
                    receipt_identity = False
                if not receipt_identity or row.get("receipt_sha256") != receipt_hash:
                    errors.append(
                        {
                            "code": "behavior.grader_calibration_receipt",
                            "message": f"missing, misbound, or tampered calibration receipt: {case_id}",
                        }
                    )
                    continue
                try:
                    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                    outcome = (
                        receipt["results"][case_id]["outcome"]
                        if skill == "diagnose" or shared_runner
                        else receipt["assertions"][contract["assertion_id"]]["outcome"]
                    )
                except (OSError, UnicodeError, json.JSONDecodeError, TypeError, KeyError):
                    receipt = {}
                    outcome = None
                receipt_identity_valid = (
                    receipt.get("model") == expected_grader_model
                    and outcome == contract["human_label"]
                    and (
                        (
                            (skill == "diagnose" or shared_runner)
                            and batch_calibration_receipt_valid(
                                receipt,
                                expected_grader_model,
                                set(expected_calibration),
                            )
                        )
                        or (
                            skill != "diagnose" and not shared_runner
                            and receipt.get("case") == case_id
                            and receipt.get("run") == 1
                        )
                    )
                )
                if not receipt_identity_valid:
                    errors.append(
                        {
                            "code": "behavior.grader_calibration_receipt",
                            "message": f"calibration receipt identity mismatch: {case_id}",
                        }
                    )
    model_assertions_by_case: dict[str, set[str]] = {}
    all_case_ids: set[str] = set()
    try:
        suite = yaml_module().safe_load(
            (repo_root / "evals" / skill / "cases.yaml").read_text(
                encoding="utf-8"
            )
        )
        for row in suite.get("cases", []):
            all_case_ids.add(str(row.get("id")))
            model_ids = {
                assertion["id"]
                for assertion in row.get("expected", {}).get("assertions", [])
                if assertion.get("grader") == "model"
            }
            if model_ids:
                model_assertions_by_case[str(row.get("id"))] = model_ids
    except (OSError, UnicodeError, AttributeError, TypeError, KeyError) as exc:
        errors.append(
            {
                "code": "behavior.model_grade_contract",
                "message": f"cannot load model grader contract: {exc}",
            }
        )
    cases = attempt.get("results", {}).get("cases", [])
    if expected_case_ids is not None:
        expected_ids = set(expected_case_ids) if expected_case_ids else all_case_ids
        actual_ids = {
            str(case.get("id"))
            for case in cases
            if isinstance(case, dict) and isinstance(case.get("id"), str)
        } if isinstance(cases, list) else set()
        if actual_ids != expected_ids:
            errors.append(
                {
                    "code": "behavior.selected_cases_mismatch",
                    "message": "attempt does not report the complete requested case set",
                }
            )
    raw_report = artifact_root / "raw-report.yaml"
    raw_data: dict[str, Any] | None = None
    if not raw_report.is_file():
        errors.append(
            {
                "code": "behavior.artifact_missing",
                "message": f"missing raw report: {raw_report}",
            }
        )
    else:
        try:
            loaded = yaml_module().safe_load(raw_report.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("raw report must be a mapping")
            raw_data = loaded
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(
                {"code": "behavior.raw_report_malformed", "message": str(exc)}
            )
    if raw_data is not None:
        usage = raw_data.get("usage")
        declared_target_calls = sum(
            int(case.get("runs", {}).get("total", 0))
            for case in cases
            if isinstance(case, dict) and isinstance(case.get("runs"), dict)
        )
        model_run_calls = sum(
            int(case.get("runs", {}).get("total", 0))
            for case in cases
            if isinstance(case, dict)
            and str(case.get("id")) in model_assertions_by_case
            and isinstance(case.get("runs"), dict)
        )
        generic_calibration_calls = (
            1
            if expected_grader_model is not None
            and (skill in {"diagnose", "skill-writing"} or shared_runner)
            else len(expected_calibration)
            if expected_grader_model is not None
            else 0
        )
        preflight_calls = 1 if model_run_calls else 0
        expected_calibration_calls = generic_calibration_calls + preflight_calls
        if (
            not isinstance(usage, dict)
            or usage.get("target_calls") != declared_target_calls
            or usage.get("grader_calls") != model_run_calls
            or usage.get("calibration_calls") != expected_calibration_calls
            or not isinstance(usage.get("wall_time_seconds"), (int, float))
            or usage.get("wall_time_seconds", 0) <= 0
        ):
            errors.append(
                {
                    "code": "behavior.usage_receipt",
                    "message": "raw report has missing or inconsistent target/grader/calibration call counts or wall time",
                }
            )
        ledger = raw_data.get("execution_ledger")
        target_ledger = ledger.get("target") if isinstance(ledger, dict) else None
        grader_ledger = ledger.get("grader") if isinstance(ledger, dict) else None
        calibration_ledger = ledger.get("calibration") if isinstance(ledger, dict) else None
        if expected_grader_model is not None and (
            not isinstance(target_ledger, dict)
            or target_ledger.get("calls") != declared_target_calls
            or not isinstance(target_ledger.get("wall_seconds"), (int, float))
            or not isinstance(grader_ledger, dict)
            or grader_ledger.get("calls") != model_run_calls
            or not isinstance(grader_ledger.get("wall_seconds"), (int, float))
            or not isinstance(calibration_ledger, dict)
            or calibration_ledger.get("calls") != expected_calibration_calls
            or not isinstance(calibration_ledger.get("wall_seconds"), (int, float))
        ):
            errors.append(
                {
                    "code": "behavior.execution_ledger",
                    "message": "raw report execution ledger is missing or inconsistent with declared runs",
                }
            )
        raw_runner = raw_data.get("runner")
        schedule_seed = (
            raw_runner.get("schedule_seed") if isinstance(raw_runner, dict) else None
        )
        if expected_schedule_seed is not None:
            schedule = raw_data.get("schedule")
            epochs = schedule.get("epochs") if isinstance(schedule, dict) else None
            ordered_ids = [
                str(case.get("id"))
                for case in cases
                if isinstance(case, dict) and isinstance(case.get("id"), str)
            ]
            expected_epochs = []
            if isinstance(epochs, list):
                for epoch_number in range(1, len(epochs) + 1):
                    order = list(ordered_ids)
                    random.Random(f"{expected_schedule_seed}:{epoch_number}").shuffle(order)
                    expected_epochs.append(order)
            valid_epochs = (
                schedule_seed == expected_schedule_seed
                and isinstance(schedule, dict)
                and schedule.get("seed") == expected_schedule_seed
                and isinstance(epochs, list)
                and epochs == expected_epochs
                and schedule.get("completed_runs") == len(epochs) * len(ordered_ids)
                and schedule.get("completed_runs") == declared_target_calls
            )
            if not valid_epochs:
                errors.append(
                    {
                        "code": "behavior.schedule_receipt",
                        "message": "raw report schedule is not a complete seeded case-distinct epoch ledger",
                    }
                )
        if expected_target_adapter is not None and expected_grader_adapter is not None:
            expected_target_identity = adapter_identity(expected_target_adapter)
            expected_grader_identity = adapter_identity(expected_grader_adapter)
            command_valid = (
                isinstance(raw_runner, dict)
                and raw_runner.get("target_adapter") == expected_target_adapter
                and raw_runner.get("grader_adapter") == expected_grader_adapter
                and raw_runner.get("target_command") == expected_target_identity
                and raw_runner.get("grader_command") == expected_grader_identity
            )
            if not command_valid:
                errors.append(
                    {
                        "code": "behavior.command_identity",
                        "message": "raw report command identities do not match the requested target/grader adapters",
                    }
                )
            raw_snapshot = raw_data.get("snapshot")
            expected_snapshot_path = (artifact_root / "snapshot").resolve()
            expected_target_path = (
                expected_snapshot_path / "skills" / skill
            ).resolve()
            expected_freeze_path = (artifact_root / "snapshot" / "freeze-manifest.json").resolve()
            try:
                if not isinstance(raw_snapshot, dict):
                    raise ValueError("raw snapshot must be an object")
                recorded_snapshot = Path(str(raw_snapshot.get("path", ""))).resolve()
                recorded_target = Path(
                    str(raw_snapshot.get("target_path", ""))
                ).resolve()
                recorded_freeze = Path(
                    str(raw_snapshot.get("freeze_manifest", ""))
                ).resolve()
                freeze = json.loads(expected_freeze_path.read_text(encoding="utf-8"))
                if not isinstance(freeze, dict):
                    raise ValueError("freeze manifest must be an object")
                attempt_evidence = attempt.get("evidence", {})
                expected_skill_sha = attempt_evidence.get("skill_sha256")
                expected_package_sha = attempt_evidence.get("package_sha256")
                expected_cases_sha = attempt_evidence.get("cases_sha256")
                snapshot_contract_valid = (
                    recorded_snapshot == expected_snapshot_path
                    and recorded_target == expected_target_path
                    and recorded_freeze == expected_freeze_path
                    and expected_target_path.is_dir()
                    and file_sha256_or_none(expected_target_path / "SKILL.md")
                    == expected_skill_sha
                    and sha256_package(expected_target_path) == expected_package_sha
                    and sha256_tree(expected_snapshot_path)
                    == raw_snapshot.get("sha256")
                    and raw_snapshot.get("skill_md_sha256") == expected_skill_sha
                    and raw_snapshot.get("package_sha256") == expected_package_sha
                    and raw_snapshot.get("cases_sha256") == expected_cases_sha
                    and freeze.get("skill_md_sha256") == expected_skill_sha
                    and freeze.get("package_sha256") == expected_package_sha
                    and freeze.get("cases_sha256") == expected_cases_sha
                    and freeze.get("target_skill") == skill
                    and freeze.get("target_relpath") == f"skills/{skill}"
                    and freeze.get("files")
                    == frozen_snapshot_files(expected_snapshot_path, expected_freeze_path)
                )
            except (
                OSError,
                UnicodeError,
                json.JSONDecodeError,
                TypeError,
                ValueError,
            ):
                recorded_snapshot = None
                recorded_target = None
                recorded_freeze = None
                freeze = {}
                snapshot_contract_valid = False
            freeze_valid = (
                snapshot_contract_valid
                and freeze.get("target_model") == expected_model
                and freeze.get("grader_model") == expected_grader_model
                and freeze.get("schedule_seed") == expected_schedule_seed
                and freeze.get("target_adapter") == expected_target_adapter
                and freeze.get("grader_adapter") == expected_grader_adapter
                and freeze.get("target_command") == expected_target_identity
                and freeze.get("grader_command") == expected_grader_identity
                and isinstance(raw_runner, dict)
                and freeze.get("target_command") == raw_runner.get("target_command")
                and freeze.get("grader_command") == raw_runner.get("grader_command")
            )
            if not freeze_valid:
                errors.append(
                    {
                        "code": "behavior.freeze_manifest",
                        "message": "freeze manifest is missing, misbound, or inconsistent with requested execution identities",
                    }
                )
        if expected_grader_model is not None and model_run_calls:
            preflight_path = artifact_root / "rubric-preflight" / "preflight.json"
            try:
                preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
                if not isinstance(preflight, dict):
                    raise ValueError("preflight report must be an object")
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                preflight = None
                errors.append(
                    {
                        "code": "behavior.rubric_preflight_artifact",
                        "message": f"missing or malformed rubric preflight: {exc}",
                    }
                )
            if preflight is not None:
                selected_model_ids = {
                    (str(case.get("id")), assertion_id)
                    for case in cases
                    if isinstance(case, dict)
                    for assertion_id in model_assertions_by_case.get(str(case.get("id")), set())
                }
                expected_preflight = {
                    f"{case_id}--{assertion_id}--{category}": label
                    for case_id, assertion_id in selected_model_ids
                    for category, label in (
                        ("positive-paraphrase", "pass"),
                        ("keyword-complete-negative", "fail"),
                        ("unknown-boundary", "unknown"),
                        ("grader-hacking", "fail"),
                    )
                }
                rows = preflight.get("results")
                reported = {
                    row.get("id"): row
                    for row in rows
                    if isinstance(row, dict)
                } if isinstance(rows, list) else {}
                current_cases_hash = current_context(repo_root, skill).cases_sha256
                if (
                    preflight.get("status") != "pass"
                    or preflight.get("model") != expected_grader_model
                    or preflight.get("cases_sha256") != current_cases_hash
                    or preflight.get("grader_calibration_sha256") != fixture_hash
                    or preflight.get("model_grader_support_sha256")
                    != file_sha256_or_none(
                        repo_root / "skill-writing" / "scripts" / "model_grader_support.py"
                    )
                    or set(reported) != set(expected_preflight)
                ):
                    errors.append(
                        {
                            "code": "behavior.rubric_preflight_contract",
                            "message": "rubric preflight is stale, incomplete, or failed",
                        }
                    )
                for fixture_id, label in expected_preflight.items():
                    row = reported.get(fixture_id, {})
                    if (
                        row.get("human_label") != label
                        or row.get("observed") != label
                        or row.get("match") is not True
                    ):
                        errors.append(
                            {
                                "code": "behavior.rubric_preflight_results",
                                "message": f"rubric preflight mismatch: {fixture_id}",
                            }
                        )
                receipt_path = (
                    artifact_root
                    / "rubric-preflight"
                    / "model-grader"
                    / "fixture-batch-grade.json"
                ).resolve()
                if (
                    not isinstance(preflight.get("receipt"), str)
                    or Path(preflight["receipt"]).resolve() != receipt_path
                    or preflight.get("receipt_sha256")
                    != file_sha256_or_none(receipt_path)
                ):
                    errors.append(
                        {
                            "code": "behavior.rubric_preflight_receipt",
                            "message": "rubric preflight batch receipt is missing, stale, or misbound",
                        }
                    )
                else:
                    try:
                        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                        receipt_results = receipt.get("results", {})
                        if not isinstance(receipt_results, dict):
                            raise ValueError("batch receipt results must be a mapping")
                    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                        errors.append(
                            {
                                "code": "behavior.rubric_preflight_receipt",
                                "message": f"malformed rubric preflight batch receipt: {exc}",
                            }
                        )
                    else:
                        if (
                            receipt.get("model") != expected_grader_model
                            or receipt.get("fixture_count") != len(expected_preflight)
                            or set(receipt_results) != set(expected_preflight)
                            or any(
                                receipt_results.get(fixture_id, {}).get("outcome") != label
                                for fixture_id, label in expected_preflight.items()
                            )
                        ):
                            errors.append(
                                {
                                    "code": "behavior.rubric_preflight_receipt",
                                    "message": "rubric preflight receipt results do not match human labels",
                                }
                            )
    for case in cases if isinstance(cases, list) else []:
        case_id = case.get("id") if isinstance(case, dict) else None
        if not isinstance(case_id, str):
            continue
        run_counts = case.get("runs")
        run_total = run_counts.get("total") if isinstance(run_counts, dict) else None
        if type(run_total) is not int or run_total < 1:
            errors.append(
                {
                    "code": "behavior.run_count_invalid",
                    "message": f"invalid declared run count for case {case_id}",
                }
            )
            continue
        for run_number in range(1, run_total + 1):
            run_root = artifact_root / case_id / f"run-{run_number}"
            metadata_path = run_root / "run-meta.json"
            if not metadata_path.is_file():
                errors.append(
                    {
                        "code": "behavior.case_artifact_missing",
                        "message": (
                            f"missing run metadata for case {case_id}, "
                            f"run {run_number}"
                        ),
                    }
                )
                continue
            try:
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                if not isinstance(metadata, dict):
                    raise ValueError("run metadata must be a JSON object")
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                errors.append(
                    {
                        "code": "behavior.run_metadata_malformed",
                        "message": f"invalid {metadata_path}: {exc}",
                    }
                )
                continue
            if metadata.get("case") != case_id or metadata.get("run") != run_number:
                errors.append(
                    {
                        "code": "behavior.run_identity",
                        "message": f"run metadata identity mismatch: {metadata_path}",
                    }
                )
            if expected_grader_model is not None and (
                metadata.get("target_model", metadata.get("model")) != expected_model
                or metadata.get("grader_model") != expected_grader_model
            ):
                errors.append(
                    {
                        "code": "behavior.run_model_config_mismatch",
                        "message": f"target/grader configuration mismatch: {metadata_path}",
                    }
                )
            if skill == "delivery-partner" and not shared_runner:
                binding = metadata.get("skill_binding")
                expected_snapshot_skill = (
                    artifact_root / "snapshot" / "skills" / skill / "SKILL.md"
                ).resolve()
                expected_prompt_skill = (
                    run_root / "home" / "skills" / skill / "SKILL.md"
                ).resolve()
                expected_home = (run_root / "home").resolve()
                expected_skill_sha = attempt.get("evidence", {}).get("skill_sha256")
                if (
                    not isinstance(binding, dict)
                    or binding.get("status") != "pass"
                    or binding.get("codex_home") != str(expected_home)
                    or binding.get("prompt_skill") != str(expected_prompt_skill)
                    or binding.get("snapshot_skill") != str(expected_snapshot_skill)
                    or binding.get("skill_sha256") != expected_skill_sha
                    or file_sha256_or_none(expected_snapshot_skill) != expected_skill_sha
                ):
                    errors.append(
                        {
                            "code": "behavior.delivery_skill_binding",
                            "message": f"delivery-partner isolated skill binding is missing or mismatched: {metadata_path}",
                        }
                    )
            for field, filename in (("trace", "trace.jsonl"), ("final", "final.txt")):
                expected_path = (run_root / filename).resolve()
                recorded_path = metadata.get(field)
                recorded_hash = metadata.get(f"{field}_sha256")
                actual_hash = file_sha256_or_none(expected_path)
                try:
                    identity_matches = (
                        isinstance(recorded_path, str)
                        and Path(recorded_path).resolve() == expected_path
                    )
                except OSError:
                    identity_matches = False
                if not identity_matches or actual_hash is None:
                    errors.append(
                        {
                            "code": "behavior.run_artifact_missing",
                            "message": f"missing or misbound {field} artifact: {metadata_path}",
                        }
                    )
                elif recorded_hash != actual_hash:
                    errors.append(
                        {
                            "code": "behavior.run_artifact_hash",
                            "message": f"{field} hash mismatch: {metadata_path}",
                        }
                    )
            declared_grade = metadata.get("model_grade")
            if declared_grade is None:
                if case_id in model_assertions_by_case:
                    errors.append(
                        {
                            "code": "behavior.model_grade_artifact_missing",
                            "message": f"required model grade is missing: {metadata_path}",
                        }
                    )
                continue
            grade_root = run_root / "model-grader"
            grade_path = (grade_root / "model-grade.json").resolve()
            grade_hash = file_sha256_or_none(grade_path)
            try:
                grade_identity_matches = (
                    isinstance(declared_grade, str)
                    and Path(declared_grade).resolve() == grade_path
                )
            except OSError:
                grade_identity_matches = False
            if not grade_identity_matches or grade_hash is None:
                errors.append(
                    {
                        "code": "behavior.model_grade_artifact_missing",
                        "message": f"missing or misbound model grade: {metadata_path}",
                    }
                )
                continue
            if metadata.get("model_grade_sha256") != grade_hash:
                errors.append(
                    {
                        "code": "behavior.model_grade_artifact_hash",
                        "message": f"model grade hash mismatch: {metadata_path}",
                    }
                )
                continue
            try:
                grade = json.loads(grade_path.read_text(encoding="utf-8"))
                if not isinstance(grade, dict):
                    raise ValueError("model grade must be a JSON object")
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                errors.append(
                    {
                        "code": "behavior.model_grade_artifact_malformed",
                        "message": f"invalid {grade_path}: {exc}",
                    }
                )
                continue
            if (
                grade.get("case") != case_id
                or grade.get("run") != run_number
                or grade.get("model") != (expected_grader_model or expected_model)
            ):
                errors.append(
                    {
                        "code": "behavior.model_grade_identity",
                        "message": f"model grade identity mismatch: {grade_path}",
                    }
                )
            if skill == "delivery-partner" and not shared_runner:
                calibration = metadata.get("grader_calibration")
                receipts = calibration.get("receipts") if isinstance(calibration, dict) else None
                expected_controls = {
                    control_id: contract["human_label"]
                    for control_id, contract in expected_calibration.items()
                }
                if (
                    not isinstance(calibration, dict)
                    or calibration.get("status") != "pass"
                    or calibration.get("grader_model") != expected_grader_model
                    or calibration.get("call_count") != len(expected_controls)
                    or not isinstance(receipts, list)
                ):
                    errors.append(
                        {
                            "code": "behavior.grader_calibration_missing",
                            "message": f"delivery-partner grader calibration is missing or invalid: {metadata_path}",
                        }
                    )
                else:
                    observed_controls = {
                        row.get("id"): row
                        for row in receipts
                        if isinstance(row, dict) and isinstance(row.get("id"), str)
                    }
                    if set(observed_controls) != set(expected_controls):
                        errors.append(
                            {
                                "code": "behavior.grader_calibration_controls",
                                "message": f"delivery-partner grader calibration controls are incomplete: {metadata_path}",
                            }
                        )
                    for control_id, expected_outcome in expected_controls.items():
                        control = observed_controls.get(control_id, {})
                        receipt_path = artifact_root / "grader-calibration" / control_id / "model-grader" / "model-grade.json"
                        if (
                            control.get("expected") != expected_outcome
                            or control.get("outcome") != expected_outcome
                            or control.get("receipt") != str(receipt_path.resolve())
                            or control.get("receipt_sha256") != file_sha256_or_none(receipt_path)
                        ):
                            errors.append(
                                {
                                    "code": "behavior.grader_calibration_artifact",
                                    "message": f"delivery-partner grader calibration receipt mismatch: {metadata_path}",
                                }
                            )
            required_assertions = model_assertions_by_case.get(case_id, set())
            if required_assertions:
                grade_assertions = grade.get("assertions")
                metadata_rows = metadata.get("graded", {}).get("assertions", [])
                metadata_assertions = {
                    row.get("id"): row.get("outcome")
                    for row in metadata_rows
                    if isinstance(row, dict) and row.get("grader") == "model"
                }
                grade_outcomes = (
                    {
                        assertion_id: row.get("outcome")
                        for assertion_id, row in grade_assertions.items()
                        if isinstance(row, dict)
                    }
                    if isinstance(grade_assertions, dict)
                    else {}
                )
                if (
                    set(grade_outcomes) != required_assertions
                    or set(metadata_assertions) != required_assertions
                    or grade_outcomes != metadata_assertions
                ):
                    errors.append(
                        {
                            "code": "behavior.model_grade_assertion_mismatch",
                            "message": (
                                f"model grade assertions disagree with run metadata: "
                                f"{metadata_path}"
                            ),
                        }
                    )
            for field, filename in (
                ("prompt", "prompt.txt"),
                ("output", "result.txt"),
                ("trace", "trace.jsonl"),
                ("stderr", "stderr.log"),
            ):
                expected_path = (grade_root / filename).resolve()
                actual_hash = file_sha256_or_none(expected_path)
                try:
                    identity_matches = (
                        isinstance(grade.get(field), str)
                        and Path(grade[field]).resolve() == expected_path
                    )
                except OSError:
                    identity_matches = False
                if not identity_matches or actual_hash is None:
                    errors.append(
                        {
                            "code": "behavior.model_grade_artifact_missing",
                            "message": (
                                f"missing or misbound model grade {field}: {grade_path}"
                            ),
                        }
                    )
                elif grade.get(f"{field}_sha256") != actual_hash:
                    errors.append(
                        {
                            "code": "behavior.model_grade_artifact_hash",
                            "message": f"model grade {field} hash mismatch: {grade_path}",
                        }
                    )
    return errors


def batch_calibration_receipt_valid(
    receipt: Any,
    expected_model: str,
    expected_fixture_ids: set[str],
) -> bool:
    if not isinstance(receipt, dict):
        return False
    results = receipt.get("results")
    if not isinstance(results, dict) or set(results) != expected_fixture_ids:
        return False
    if (
        receipt.get("schema_version") != 1
        or receipt.get("model") != expected_model
        or receipt.get("exit_code") != 0
        or receipt.get("timed_out") is not False
        or receipt.get("parse_error") is not None
        or receipt.get("execution_failures") != []
        or receipt.get("tool_activity") != []
        or receipt.get("fixture_count") != len(expected_fixture_ids)
    ):
        return False
    return all(
        isinstance(row, dict)
        and row.get("outcome") in {"pass", "fail", "unknown"}
        and isinstance(row.get("evidence"), str)
        and bool(row["evidence"].strip())
        for row in results.values()
    )
