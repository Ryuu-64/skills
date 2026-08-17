"""Build a small paired index from Harbor's own result files."""

from __future__ import annotations

import json
from pathlib import Path
from statistics import mean
from typing import Any


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _case_evidence(job_dir: Path, task_name: str) -> dict[str, Any]:
    result_path = job_dir / "result.json"
    result = _read_json(result_path)
    trials = result.get("trial_results", []) if isinstance(result, dict) else []
    trial = next(
        (
            item
            for item in trials
            if isinstance(item, dict)
            and str(item.get("task_name", "")).removeprefix("evaluate-skills/")
            == task_name
        ),
        None,
    )
    if trial is None:
        return {"status": "unknown", "score": None, "result": None}
    verifier = trial.get("verifier_result")
    rewards = verifier.get("rewards") if isinstance(verifier, dict) else None
    score = rewards.get("reward") if isinstance(rewards, dict) else None
    if not isinstance(score, (int, float)) or isinstance(score, bool):
        score = None
    trial_dir = job_dir / str(trial.get("trial_name", ""))
    trial_result = trial_dir / "result.json"
    evidence = trial_result if trial_result.is_file() else result_path
    details = trial_dir / "verifier" / "reward-details.json"
    return {
        "status": "pass"
        if score == 1.0
        else ("fail" if score is not None else "unknown"),
        "score": float(score) if score is not None else None,
        "result": str(evidence.resolve()),
        "details": str(details.resolve()) if details.is_file() else None,
    }


def benchmark_report(
    manifest: dict[str, Any],
    with_skill_job: Path,
    comparison_job: Path,
    *,
    comparison_label: str,
) -> dict[str, Any]:
    cases = []
    for case in manifest["cases"]:
        with_skill = _case_evidence(with_skill_job, case["task_name"])
        comparison = _case_evidence(comparison_job, case["task_name"])
        delta = None
        if with_skill["score"] is not None and comparison["score"] is not None:
            delta = with_skill["score"] - comparison["score"]
        cases.append(
            {
                "id": case["id"],
                "task_name": case["task_name"],
                "with_skill": with_skill,
                comparison_label: comparison,
                "delta": delta,
            }
        )
    statuses = [case["with_skill"]["status"] for case in cases]
    status = (
        "unknown"
        if "unknown" in statuses
        else (
            "pass"
            if statuses and all(value == "pass" for value in statuses)
            else "fail"
        )
    )
    known = [
        case["with_skill"]["score"]
        for case in cases
        if case["with_skill"]["score"] is not None
    ]
    return {
        "schema_version": 1,
        "status": status,
        "comparison": comparison_label,
        "summary": {
            "cases": len(cases),
            "with_skill_mean": mean(known) if known else None,
        },
        "cases": cases,
    }
