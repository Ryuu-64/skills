#!/usr/bin/env python3
"""Move heterogeneous baselines to legacy/ and create canonical current records."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from baseline_contract import (
    GATE_RESULTS,
    RESULTS,
    current_context,
    validate_baseline,
    yaml_module,
)
from runtime_contract import require_python_runtime


SHA_RE = re.compile(r"\b[0-9a-f]{64}\b")
RUN_FRACTION_RE = re.compile(r"(\d+)\s*/\s*(\d+)")


def normalized_gate(value: Any) -> str:
    if isinstance(value, str):
        return value if value in GATE_RESULTS else "unknown"
    if isinstance(value, dict):
        for key in ("status", "result", "current_result"):
            status = value.get(key)
            if isinstance(status, str):
                return status if status in GATE_RESULTS else "unknown"
    return "unknown"


def recursive_skill_hash(value: Any, path: str = "") -> str | None:
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else key
            if (
                isinstance(child, str)
                and SHA_RE.fullmatch(child)
                and "skill" in child_path.lower()
                and ("sha" in child_path.lower() or "hash" in child_path.lower())
            ):
                return child
            found = recursive_skill_hash(child, child_path)
            if found:
                return found
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found = recursive_skill_hash(child, f"{path}[{index}]")
            if found:
                return found
    return None


def counts_for_case(case: dict[str, Any], default_runs: int) -> dict[str, int]:
    result = case.get("result", case.get("status", "unknown"))
    if result not in RESULTS:
        result = "unknown"
    runs = case.get("runs")
    if isinstance(runs, int):
        total = max(0, runs)
        return {
            "total": total,
            "pass": total if result == "pass" else 0,
            "fail": total if result == "fail" else 0,
            "unknown": total if result in {"unknown", "not_run"} else 0,
        }
    if isinstance(runs, str):
        match = RUN_FRACTION_RE.search(runs)
        if match:
            passed, total = (int(part) for part in match.groups())
            return {
                "total": total,
                "pass": passed,
                "fail": max(0, total - passed) if result == "fail" else 0,
                "unknown": max(0, total - passed) if result == "unknown" else 0,
            }
    if isinstance(runs, list):
        outcomes = []
        for run in runs:
            if not isinstance(run, dict):
                outcomes.append("unknown")
                continue
            run_result = run.get("result")
            if run_result in {"pass", "fail", "unknown"}:
                outcomes.append(run_result)
                continue
            activation = run.get("activation")
            assertions = [
                assertion.get("outcome", assertion.get("result", "unknown"))
                for assertion in run.get("assertions", [])
                if isinstance(assertion, dict)
            ]
            if activation == "pass" and assertions and all(
                outcome == "pass" for outcome in assertions
            ):
                outcomes.append("pass")
            elif activation == "unknown" or "unknown" in assertions:
                outcomes.append("unknown")
            else:
                outcomes.append("fail")
        return {
            "total": len(outcomes),
            "pass": outcomes.count("pass"),
            "fail": outcomes.count("fail"),
            "unknown": outcomes.count("unknown"),
        }
    for key in ("pass_runs", "passing_runs"):
        value = case.get(key)
        if isinstance(value, int):
            return {
                "total": max(default_runs, value),
                "pass": value,
                "fail": max(0, default_runs - value) if result == "fail" else 0,
                "unknown": max(0, default_runs - value) if result == "unknown" else 0,
            }
        if isinstance(value, str):
            match = RUN_FRACTION_RE.search(value)
            if match:
                passed, total = (int(part) for part in match.groups())
                return {
                    "total": total,
                    "pass": passed,
                    "fail": max(0, total - passed) if result == "fail" else 0,
                    "unknown": max(0, total - passed) if result == "unknown" else 0,
                }
    total = default_runs if result in {"pass", "fail", "unknown"} else 0
    return {
        "total": total,
        "pass": total if result == "pass" else 0,
        "fail": total if result == "fail" else 0,
        "unknown": total if result == "unknown" else 0,
    }


def merge_case_record(
    records: dict[str, dict[str, Any]],
    case_id: str,
    result: str,
    counts: dict[str, int],
) -> None:
    candidate = {
        "result": result if result in RESULTS else "unknown",
        "runs": counts,
    }
    previous = records.get(case_id)
    if previous is None or counts["total"] > previous["runs"]["total"]:
        records[case_id] = candidate


def extract_case_records(value: Any, default_runs: int = 0) -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    if isinstance(value, dict):
        runner = value.get("runner")
        local_default = default_runs
        if isinstance(runner, dict) and type(runner.get("runs_per_case")) is int:
            local_default = runner["runs_per_case"]
        cases = value.get("cases")
        if isinstance(cases, list):
            for case in cases:
                if not isinstance(case, dict) or not isinstance(case.get("id"), str):
                    continue
                merge_case_record(
                    records,
                    case["id"],
                    case.get("result", case.get("status", "unknown")),
                    counts_for_case(case, local_default),
                )
        elif isinstance(cases, dict):
            for case_id, case_value in cases.items():
                if not isinstance(case_id, str):
                    continue
                if isinstance(case_value, list):
                    outcomes = [item for item in case_value if item in {"pass", "fail", "unknown"}]
                    counts = {
                        "total": len(outcomes),
                        "pass": outcomes.count("pass"),
                        "fail": outcomes.count("fail"),
                        "unknown": outcomes.count("unknown"),
                    }
                    result = "pass" if outcomes and counts["fail"] == counts["unknown"] == 0 else (
                        "fail" if counts["fail"] else "unknown"
                    )
                    merge_case_record(records, case_id, result, counts)
                elif isinstance(case_value, dict):
                    merge_case_record(
                        records,
                        case_id,
                        case_value.get("result", case_value.get("status", "unknown")),
                        counts_for_case(case_value, local_default),
                    )
        for child in value.values():
            for case_id, record in extract_case_records(child, local_default).items():
                merge_case_record(
                    records,
                    case_id,
                    record["result"],
                    record["runs"],
                )
    elif isinstance(value, list):
        for child in value:
            for case_id, record in extract_case_records(child, default_runs).items():
                merge_case_record(
                    records,
                    case_id,
                    record["result"],
                    record["runs"],
                )
    return records


def markdown_source(path: Path) -> tuple[str, str | None, dict[str, dict[str, Any]]]:
    text = path.read_text(encoding="utf-8-sig")
    gate = "pass" if re.search(r"Gate:\s*\**pass", text, re.IGNORECASE) else "unknown"
    hash_match = re.search(r"Skill(?: snapshot)? SHA-256:\s*`?([0-9a-f]{64})", text)
    records: dict[str, dict[str, Any]] = {}
    for line in text.splitlines():
        if not line.startswith("|") or "`" not in line:
            continue
        id_match = re.search(r"`([a-z0-9]+(?:-[a-z0-9]+)*)`", line)
        runs_match = RUN_FRACTION_RE.search(line)
        if not id_match or not runs_match:
            continue
        passed, total = (int(part) for part in runs_match.groups())
        records[id_match.group(1)] = {
            "result": "pass" if passed == total else "fail",
            "runs": {
                "total": total,
                "pass": passed,
                "fail": total - passed,
                "unknown": 0,
            },
        }
    return gate, hash_match.group(1) if hash_match else None, records


def load_legacy(path: Path) -> dict[str, Any]:
    if path.suffix.lower() in {".yaml", ".yml"}:
        try:
            data = yaml_module().safe_load(path.read_text(encoding="utf-8-sig"))
        except Exception:
            return {"gate": "unknown", "skill_sha256": None, "cases": {}}
        if not isinstance(data, dict):
            return {"gate": "unknown", "skill_sha256": None, "cases": {}}
        return {
            "gate": normalized_gate(data.get("gate", data.get("status", data.get("result")))),
            "skill_sha256": recursive_skill_hash(data),
            "cases": extract_case_records(data),
        }
    if path.suffix.lower() == ".md":
        gate, skill_hash, cases = markdown_source(path)
        return {"gate": gate, "skill_sha256": skill_hash, "cases": cases}
    return {"gate": "unknown", "skill_sha256": None, "cases": {}}


def source_score(path: Path) -> tuple[int, int, str]:
    source = load_legacy(path)
    return (
        1 if source["gate"] == "pass" else 0,
        len(source["cases"]),
        path.name,
    )


def empty_case_result(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": case["id"],
        "kind": case["kind"],
        "critical": bool(case["critical"]),
        "result": "not_run",
        "runs": {"total": 0, "pass": 0, "fail": 0, "unknown": 0},
        "assertions": [
            {
                "id": assertion["id"],
                "critical": bool(assertion["critical"]),
                "pass": 0,
                "fail": 0,
                "unknown": 0,
            }
            for assertion in case["expected"]["assertions"]
        ],
    }


def migrated_case_result(
    case: dict[str, Any],
    record: dict[str, Any] | None,
) -> dict[str, Any]:
    result = empty_case_result(case)
    if record is None:
        return result
    result["result"] = record["result"]
    result["runs"] = record["runs"]
    total = record["runs"]["total"]
    for assertion in result["assertions"]:
        assertion["unknown"] = total
    return result


def move_to_legacy(baseline_dir: Path) -> list[Path]:
    legacy_dir = baseline_dir / "legacy"
    legacy_dir.mkdir(parents=True, exist_ok=True)
    moved = []
    for path in sorted(baseline_dir.iterdir()):
        if path.name in {"legacy", "current.yaml"} or not path.is_file():
            continue
        destination = legacy_dir / path.name
        if destination.exists():
            stem = path.stem
            suffix = path.suffix
            counter = 2
            while destination.exists():
                destination = legacy_dir / f"{stem}-{counter}{suffix}"
                counter += 1
        path.replace(destination)
        moved.append(destination)
    return moved


def migrate_skill(
    repo_root: Path,
    skill_name: str,
    *,
    move_legacy: bool,
) -> dict[str, Any]:
    context = current_context(repo_root, skill_name)
    baseline_dir = repo_root / "evals" / skill_name / "baselines"
    baseline_dir.mkdir(parents=True, exist_ok=True)
    if move_legacy:
        move_to_legacy(baseline_dir)
    legacy_dir = baseline_dir / "legacy"
    sources = sorted(path for path in legacy_dir.glob("*") if path.is_file())
    source_path = max(sources, key=source_score) if sources else None
    source = load_legacy(source_path) if source_path else {
        "gate": "unknown",
        "skill_sha256": None,
        "cases": {},
    }
    has_source = source_path is not None
    acceptance = "candidate" if has_source else "none"
    blocker = (
        "legacy evidence is not promoted without canonical current proof"
        if has_source
        else "no accepted behavior baseline exists"
    )
    relative_source = (
        source_path.relative_to(repo_root).as_posix() if source_path else None
    )
    baseline = {
        "schema_version": 1,
        "baseline_kind": "full",
        "acceptance": acceptance,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "skill": {
            "name": skill_name,
            "version": context.skill_version,
        },
        "current": {
            "skill_sha256": context.skill_sha256,
            "package_sha256": context.package_sha256,
            "cases_sha256": context.cases_sha256,
            "case_count": len(context.cases),
        },
        "evidence": {
            "skill_sha256": source["skill_sha256"],
            "package_sha256": None,
            "cases_sha256": None,
        },
        "runner": {
            "name": "legacy-migration",
            "version": "1",
            "command": "not rerun",
            "platform": "unknown",
            "runtime": "unknown",
            "model": "unknown",
            "runs_per_case": max(
                [record["runs"]["total"] for record in source["cases"].values()]
                or [0]
            ),
        },
        "artifacts": {
            "run_id": source_path.stem if source_path else "none",
            "location": None,
            "retention": "unavailable",
        },
        "results": {
            "cases": [
                migrated_case_result(case, source["cases"].get(case["id"]))
                for case in context.cases
            ]
        },
        "gate": {
            "status": "blocked",
            "blockers": [blocker],
        },
        "limitations": [
            "Migration preserves legacy status but does not recreate per-assertion trace evidence."
        ]
        if has_source
        else ["No legacy behavior evidence was selected."],
        "legacy_source": relative_source,
    }
    errors = validate_baseline(baseline, context=context)
    if errors:
        formatted = "; ".join(f"{error['code']}: {error['message']}" for error in errors)
        raise ValueError(f"Generated invalid baseline for {skill_name}: {formatted}")
    (baseline_dir / "current.yaml").write_text(
        yaml_module().safe_dump(baseline, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return baseline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--skill", action="append", default=[])
    parser.add_argument("--move-legacy", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def skill_names(repo_root: Path) -> list[str]:
    return sorted(path.parent.name for path in repo_root.glob("*/SKILL.md"))


def main() -> int:
    require_python_runtime()
    args = parse_args()
    repo_root = args.repo_root.resolve()
    selected = skill_names(repo_root) if args.all else sorted(set(args.skill))
    if not selected:
        raise SystemExit("pass --all or at least one --skill")
    records = {}
    for skill_name in selected:
        records[skill_name] = migrate_skill(
            repo_root,
            skill_name,
            move_legacy=args.move_legacy,
        )
    if args.json:
        print(json.dumps(records, ensure_ascii=False, indent=2))
    else:
        for skill_name, record in records.items():
            print(
                f"{skill_name}: {record['acceptance']} "
                f"({record['gate']['status']})"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
