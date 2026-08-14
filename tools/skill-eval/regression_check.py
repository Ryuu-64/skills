"""Run explicit check-and-run regression slices and validate their evidence."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Sequence

import repository_checks
from baseline_contract import current_context, yaml_module
from harbor_behavior import behavior_report
from harbor_contract import uses_harbor
from receipt_context import candidate_sha, platform_receipt
from validation_levels import validation_metadata


RECEIPT_SCHEMA_VERSION = 1


def _regression_failure(
    repo_root: Path,
    skill: str,
    *,
    code: str,
    message: str,
    affected_case_ids: list[str],
    adjacent_case_ids: list[str],
    program_check: dict[str, Any] | None = None,
    required_level: str = "regression-checked",
) -> dict[str, Any]:
    validation = validation_metadata(
        "regression", passed=False, required_level=required_level
    )
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": "fail",
        "mode": "check-and-run",
        "tool_execution": {"status": "not_run"},
        "gate": {"status": "blocked", "blockers": [message]},
        "scope": "regression",
        "repo_root": str(repo_root.resolve()),
        "skill": skill,
        "candidate_sha": candidate_sha(repo_root.resolve()),
        "platform": platform_receipt(),
        "model": None,
        "artifact": None,
        "baseline": {"status": "not_written", "acceptance": "none"},
        "program_check": program_check or {"status": "not_run"},
        "fast": program_check or {"status": "not_run"},
        "regression": {
            "affected_case_ids": affected_case_ids,
            "adjacent_case_ids": adjacent_case_ids,
            "case_results": [],
            "targeted_behavior": "not_run",
        },
        "behavior": {"status": "not_run"},
        "regression_checked": False,
        "errors": [{"code": code, "message": message}],
        "validation_scope": "regression",
        "validation_level": validation["level"],
        "attained_validation_level": validation["attained_level"],
        "validation_conclusion": validation["conclusion"],
        "validation_label": validation["label"],
        "acceptance_status": "blocked",
        "full_validation": False,
        "next_action": message,
    }


def _regression_case_sets(
    repo_root: Path,
    skill: str,
    affected_case_ids: Sequence[str],
    adjacent_case_ids: Sequence[str],
) -> tuple[dict[str, list[str]], list[dict[str, str]]]:
    """Validate caller-declared regression coverage without inferring impact."""

    errors: list[dict[str, str]] = []
    affected = list(affected_case_ids)
    adjacent = list(adjacent_case_ids)
    if not affected and not adjacent:
        errors.append(
            {
                "code": "regression.case_set_empty",
                "message": "provide explicit --affected-case-id and/or --adjacent-case-id values",
            }
        )
    all_ids = affected + adjacent
    duplicates = sorted({case_id for case_id in all_ids if all_ids.count(case_id) > 1})
    if duplicates:
        errors.append(
            {
                "code": "regression.case_duplicate",
                "message": "case IDs must occur once across affected and adjacent sets: "
                + ", ".join(duplicates),
            }
        )
    try:
        known = {row.get("id") for row in current_context(repo_root, skill).cases}
    except (OSError, UnicodeError, ValueError, AttributeError, TypeError) as exc:
        errors.append(
            {
                "code": "regression.case_schema",
                "message": f"cannot load declared regression cases: {exc}",
            }
        )
        known = set()
    unknown = sorted(case_id for case_id in set(all_ids) if case_id not in known)
    if unknown:
        errors.append(
            {
                "code": "regression.case_unknown",
                "message": "unknown explicit regression case IDs: " + ", ".join(unknown),
            }
        )
    return {"affected": affected, "adjacent": adjacent}, errors


def regression_report(args: argparse.Namespace) -> dict[str, Any]:
    """Run a declared Harbor regression slice; it is intentionally never a full gate."""

    repo_root = args.repo_root.resolve()
    skill = args.skill
    declared, case_errors = _regression_case_sets(
        repo_root,
        skill,
        args.affected_case_id,
        args.adjacent_case_id,
    )
    if not args.allow_llm:
        return _regression_failure(
            repo_root,
            skill,
            code="regression.authorization_required",
            message="pass --allow-llm only after confirming the declared regression scope and cost",
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if not uses_harbor(repo_root, skill):
        return _regression_failure(
            repo_root,
            skill,
            code="harbor.required",
            message="this repository runs skill behavior only through Harbor",
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if case_errors:
        required_level = (
            "full-validated"
            if any(error["code"] == "regression.case_set_empty" for error in case_errors)
            else "regression-checked"
        )
        return _regression_failure(
            repo_root,
            skill,
            code=case_errors[0]["code"],
            message=case_errors[0]["message"],
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
            required_level=required_level,
        )
    program_check = repository_checks.program_check_report(
        repo_root,
        unit_timeout=300.0,
    )
    if program_check["status"] != "pass":
        return _regression_failure(
            repo_root,
            skill,
            code="regression.fast_failed",
            message=(
                "check must pass before check-and-run runs "
                "the selected LLM cases"
            ),
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
            program_check=program_check,
        )

    selected = declared["affected"] + declared["adjacent"]
    behavior_args = argparse.Namespace(**vars(args), case_id=selected, full=False)
    behavior = behavior_report(behavior_args)
    attempt: dict[str, Any] | None = None
    attempt_path_text = behavior.get("baseline", {}).get("attempt")
    if isinstance(attempt_path_text, str):
        try:
            loaded = yaml_module().safe_load(
                Path(attempt_path_text).read_text(encoding="utf-8")
            )
            if isinstance(loaded, dict):
                attempt = loaded
        except (OSError, UnicodeError):
            pass

    evidence = behavior.get("evidence", {})
    contract_errors: list[dict[str, str]] = []
    if evidence.get("status") != "pass":
        contract_errors.extend(evidence.get("errors", []))
        if not contract_errors:
            contract_errors.append(
                {
                    "code": "regression.harbor_evidence",
                    "message": "Harbor evidence is incomplete",
                }
            )
    behavior_errors = behavior.get("errors", [])
    errors = [
        *(
            [
                {
                    "code": "regression.targeted_behavior_failed",
                    "message": "declared targeted behavior gate did not pass",
                }
            ]
            if behavior.get("status") != "pass"
            else []
        ),
        *contract_errors,
    ]
    results = (
        attempt.get("results", {}).get("cases", []) if isinstance(attempt, dict) else []
    )
    checked = not errors and bool(results)
    validation = validation_metadata("regression", passed=checked)
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": "pass" if checked else "fail",
        "mode": "check-and-run",
        "tool_execution": behavior.get("tool_execution", {"status": "not_run"}),
        "gate": {
            "status": "pass" if checked else "blocked",
            "blockers": [error["message"] for error in errors],
        },
        "scope": "regression",
        "repo_root": str(repo_root),
        "skill": skill,
        "candidate_sha": candidate_sha(repo_root),
        "platform": platform_receipt(),
        "model": behavior.get("model"),
        "artifact": behavior.get("artifact"),
        "baseline": {
            "status": "provenance_only",
            "acceptance": behavior.get("baseline", {}).get("acceptance", "invalid"),
            "attempt": attempt_path_text,
        },
        "program_check": program_check,
        "fast": program_check,
        "regression": {
            "affected_case_ids": declared["affected"],
            "adjacent_case_ids": declared["adjacent"],
            "case_results": results,
            "targeted_behavior": behavior.get("behavior", {}).get("status", "unknown"),
        },
        "behavior": behavior.get("behavior", {"status": "unknown"}),
        "evidence": behavior.get("evidence", {"status": "unknown"}),
        "regression_checked": checked,
        "errors": errors,
        "upstream_behavior_errors": behavior_errors,
        "validation_scope": "regression",
        "validation_level": validation["level"],
        "attained_validation_level": validation["attained_level"],
        "validation_conclusion": validation["conclusion"],
        "validation_label": validation["label"],
        "acceptance_status": "passed" if validation["passed"] else "blocked",
        "full_validation": False,
        "next_action": "promote is forbidden for check-and-run; run a fresh full gate for current acceptance"
        if checked
        else "resolve every check-and-run blocker and create a fresh targeted artifact",
    }
