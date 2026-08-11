#!/usr/bin/env python3
"""Build and validate the canonical skill behavior-baseline contract."""

from __future__ import annotations

import hashlib
import platform
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Iterable
from urllib.parse import urlsplit

from file_hashing import sha256_file


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
RESULTS = {"pass", "fail", "unknown", "not_run"}
GATE_RESULTS = {"pass", "fail", "blocked"}
ACCEPTANCE_RESULTS = {"accepted", "candidate", "superseded", "none"}
BASELINE_KINDS = {"full", "targeted", "static"}
CASE_KINDS = {"routing", "behavior", "pressure"}

TOP_LEVEL_KEYS = {
    "schema_version",
    "baseline_kind",
    "acceptance",
    "generated_at",
    "skill",
    "current",
    "evidence",
    "runner",
    "artifacts",
    "results",
    "gate",
    "limitations",
    "legacy_source",
}
SKILL_KEYS = {"name", "version"}
CURRENT_KEYS = {"skill_sha256", "package_sha256", "cases_sha256", "case_count"}
EVIDENCE_KEYS = {
    "skill_sha256",
    "package_sha256",
    "cases_sha256",
    "fixtures_sha256",
    "runner_sha256",
}
RUNNER_KEYS = {
    "name",
    "version",
    "command",
    "platform",
    "runtime",
    "model",
    "runs_per_case",
    "grader_calibration_sha256",
    "model_grader_support_sha256",
    "runner_support_sha256",
    "target_model",
    "grader_model",
    "grader_calibration_status",
    "target_calls",
    "grader_calls",
    "grader_calibration_calls",
}
OPTIONAL_RUNNER_SHA_KEYS = {
    "grader_calibration_sha256",
    "model_grader_support_sha256",
    "runner_support_sha256",
}
OPTIONAL_RUNNER_VALUE_KEYS = {
    "target_model",
    "grader_model",
    "grader_calibration_status",
}
OPTIONAL_RUNNER_COUNT_KEYS = {
    "target_calls",
    "grader_calls",
    "grader_calibration_calls",
}
ARTIFACT_KEYS = {"run_id", "location", "retention"}
RESULT_CONTAINER_KEYS = {"cases"}
CASE_RESULT_KEYS = {"id", "kind", "critical", "result", "runs", "assertions"}
RUN_COUNT_KEYS = {"total", "pass", "fail", "unknown"}
ASSERTION_RESULT_KEYS = {"id", "critical", "pass", "fail", "unknown"}
GATE_KEYS = {"status", "blockers"}


@dataclass(frozen=True)
class CurrentContext:
    repo_root: Path
    skill_name: str
    skill_version: str
    skill_root: Path
    eval_path: Path
    suite: dict[str, Any]
    skill_sha256: str
    package_sha256: str
    cases_sha256: str
    fixtures_sha256: str | None
    runner_sha256: str | None

    @property
    def cases(self) -> list[dict[str, Any]]:
        return self.suite["cases"]


def yaml_module() -> Any:
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "PyYAML is required. Install skill-writing/scripts/requirements.txt."
        ) from exc
    return yaml


def canonical_file_entries(root: Path, paths: Iterable[Path]) -> list[tuple[str, Path]]:
    """Return files keyed and sorted by canonical POSIX relative-path strings."""
    entries = [(path.relative_to(root).as_posix(), path) for path in paths]
    return sorted(entries, key=lambda entry: entry[0])


def sha256_package(root: Path) -> str:
    digest = hashlib.sha256()
    ignored_names = {
        ".git",
        "__pycache__",
        "artifacts",
        "baselines",
        "rubrics",
        "tests",
    }
    files = (candidate for candidate in root.rglob("*") if candidate.is_file())
    for relative_text, path in canonical_file_entries(root, files):
        relative_parts = path.relative_to(root).parts
        if any(part in ignored_names for part in relative_parts):
            continue
        if path.suffix in {".pyc", ".pyo"}:
            continue
        digest.update(relative_text.encode("utf-8"))
        digest.update(b"\0")
        digest.update(sha256_file(path).encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def sha256_tree(root: Path) -> str:
    """Hash files while excluding only exact Python cache names."""
    digest = hashlib.sha256()
    if root.is_symlink():
        raise ValueError(f"fixture symlinks are forbidden: {root}")
    if not root.exists():
        return digest.hexdigest()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"fixture symlinks are forbidden: {path}")
    files = (candidate for candidate in root.rglob("*") if candidate.is_file())
    for relative, path in canonical_file_entries(root, files):
        if "__pycache__" in path.relative_to(root).parts or relative.endswith(".pyc"):
            continue
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(sha256_file(path).encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def parse_skill_version(skill_path: Path) -> str:
    text = skill_path.read_text(encoding="utf-8-sig")
    match = re.match(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", text, re.DOTALL)
    if not match:
        return "unknown"
    frontmatter = yaml_module().safe_load(match.group(1))
    if not isinstance(frontmatter, dict):
        return "unknown"
    metadata = frontmatter.get("metadata")
    if not isinstance(metadata, dict):
        return "unknown"
    version = metadata.get("version")
    return version if isinstance(version, str) and version else "unknown"


def behavior_runner_path(
    repo_root: Path,
    skill_name: str,
    suite: dict[str, Any] | None = None,
) -> Path:
    """Resolve a Harbor job, legacy local runner, or declarative shared runner."""

    repo_root = repo_root.resolve()
    harbor_job = repo_root / "evals" / skill_name / "harbor" / "job.yaml"
    if harbor_job.is_file():
        return harbor_job
    if suite is None:
        eval_path = repo_root / "evals" / skill_name / "cases.yaml"
        try:
            loaded = yaml_module().safe_load(eval_path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError):
            loaded = None
        suite = loaded if isinstance(loaded, dict) else {}
    execution = suite.get("execution")
    if isinstance(execution, dict) and execution.get("engine") == "shared":
        return repo_root / "skill-writing" / "scripts" / "run_skill_eval.py"
    return repo_root / "evals" / skill_name / "runner.py"


def harbor_suite(repo_root: Path, skill_name: str) -> tuple[Path, dict[str, Any]] | None:
    tasks_root = repo_root / "evals" / skill_name / "harbor" / "tasks"
    if not tasks_root.is_dir():
        return None
    cases = []
    for case_path in sorted(tasks_root.glob("*/case.yaml")):
        manifest = yaml_module().safe_load(case_path.read_text(encoding="utf-8-sig"))
        if not isinstance(manifest, dict):
            raise ValueError(f"Invalid Harbor case manifest: {case_path}")
        case_id = manifest.get("id")
        if case_id != case_path.parent.name:
            raise ValueError(f"Harbor case ID must match its directory: {case_path}")
        assertions = manifest.get("assertions")
        if not isinstance(assertions, list):
            raise ValueError(f"Harbor case assertions must be a list: {case_path}")
        cases.append(
            {
                "id": case_id,
                "kind": manifest.get("kind"),
                "critical": bool(manifest.get("critical")),
                "workspace_policy": manifest.get("workspace_policy", "unchanged"),
                "prompt": (case_path.parent / "instruction.md").read_text(
                    encoding="utf-8-sig"
                ).strip(),
                "expected": {
                    "activation": manifest.get("activation"),
                    "assertions": assertions,
                },
            }
        )
    if not cases:
        raise ValueError(f"Harbor task set has no case manifests: {tasks_root}")
    return tasks_root, {
        "schema_version": 1,
        "suite": f"{skill_name}-harbor",
        "skill": skill_name,
        "visibility": "hidden",
        "execution": {"engine": "harbor"},
        "cases": cases,
    }


def current_context(repo_root: Path, skill_name: str) -> CurrentContext:
    repo_root = repo_root.resolve()
    skill_root = repo_root / skill_name
    skill_path = skill_root / "SKILL.md"
    harbor = harbor_suite(repo_root, skill_name)
    if harbor is None:
        eval_path = repo_root / "evals" / skill_name / "cases.yaml"
        fixtures_path = eval_path.parent / "fixtures"
        yaml = yaml_module()
        suite = yaml.safe_load(eval_path.read_text(encoding="utf-8-sig"))
        cases_sha256 = sha256_file(eval_path)
    else:
        eval_path, suite = harbor
        fixtures_path = eval_path.parent / ".no-shared-fixtures"
        cases_sha256 = sha256_tree(eval_path)
    if not isinstance(suite, dict) or not isinstance(suite.get("cases"), list):
        raise ValueError(f"Invalid eval suite: {eval_path}")
    if suite.get("skill") != skill_name:
        raise ValueError(f"Eval skill must equal {skill_name!r}: {eval_path}")
    runner_path = behavior_runner_path(repo_root, skill_name, suite)
    return CurrentContext(
        repo_root=repo_root,
        skill_name=skill_name,
        skill_version=parse_skill_version(skill_path),
        skill_root=skill_root,
        eval_path=eval_path,
        suite=suite,
        skill_sha256=sha256_file(skill_path),
        package_sha256=sha256_package(skill_root),
        cases_sha256=cases_sha256,
        fixtures_sha256=sha256_tree(fixtures_path) if fixtures_path.is_dir() else None,
        runner_sha256=sha256_file(runner_path) if runner_path.is_file() else None,
    )


def issue(errors: list[dict[str, str]], code: str, message: str) -> None:
    errors.append({"code": code, "message": message})


def unknown_keys(
    value: Any,
    allowed: set[str],
    *,
    code: str,
    label: str,
    errors: list[dict[str, str]],
) -> None:
    if not isinstance(value, dict):
        issue(errors, f"{code}.type", f"{label} must be a mapping")
        return
    for key in sorted(set(value) - allowed):
        issue(errors, code, f"Unknown key {key!r}: {label}")


def valid_sha(value: Any, *, nullable: bool = False) -> bool:
    return (nullable and value is None) or (
        isinstance(value, str) and SHA256_RE.fullmatch(value) is not None
    )


def normalize_gate(report: dict[str, Any]) -> str:
    gate = report.get("gate")
    if isinstance(gate, str):
        return gate if gate in GATE_RESULTS else "unknown"
    if isinstance(gate, dict):
        status = gate.get("status")
        return status if status in GATE_RESULTS else "unknown"
    return "unknown"


def raw_assertion_outcome(assertion: Any) -> str:
    if isinstance(assertion, str) and assertion in {"pass", "fail", "unknown"}:
        return assertion
    if not isinstance(assertion, dict):
        return "unknown"
    value = assertion.get("outcome", assertion.get("result", assertion.get("status")))
    return value if value in {"pass", "fail", "unknown"} else "unknown"


def raw_assertions(run: dict[str, Any]) -> dict[str, str]:
    assertions = run.get("assertions", [])
    if isinstance(assertions, dict):
        return {
            assertion_id: raw_assertion_outcome(value)
            for assertion_id, value in assertions.items()
            if isinstance(assertion_id, str)
        }
    if isinstance(assertions, list):
        return {
            assertion.get("id"): raw_assertion_outcome(assertion)
            for assertion in assertions
            if isinstance(assertion, dict) and isinstance(assertion.get("id"), str)
        }
    return {}


def run_outcome(run: dict[str, Any], case: dict[str, Any]) -> str:
    activation = run.get("activation")
    if activation not in {"pass", "fail", "unknown"}:
        activation = "unknown"
    if activation == "fail":
        return "fail"
    if activation == "unknown":
        return "unknown"

    assertion_outcomes = raw_assertions(run)
    expected = case.get("expected", {}).get("assertions", [])
    critical = [assertion for assertion in expected if assertion.get("critical")]
    relevant = critical or expected
    outcomes = [
        assertion_outcomes.get(assertion.get("id"), "unknown")
        for assertion in relevant
    ]
    if not outcomes or "fail" in outcomes:
        return "fail"
    if "unknown" in outcomes:
        return "unknown"
    return "pass"


def result_for_runs(
    case: dict[str, Any], outcomes: list[str], *, scope: str
) -> str:
    if not outcomes:
        return "not_run"
    if len(outcomes) != 1:
        return "unknown"
    return outcomes[0]


def normalized_case_result(
    case: dict[str, Any],
    raw_case: dict[str, Any] | None,
    *,
    scope: str,
) -> dict[str, Any]:
    raw_case = raw_case or {}
    raw_runs = [run for run in raw_case.get("runs", []) if isinstance(run, dict)]
    outcomes = [run_outcome(run, case) for run in raw_runs]
    run_counts = {
        "total": len(outcomes),
        "pass": outcomes.count("pass"),
        "fail": outcomes.count("fail"),
        "unknown": outcomes.count("unknown"),
    }
    raw_assertions_by_run = [raw_assertions(run) for run in raw_runs]
    assertion_results = []
    for assertion in case.get("expected", {}).get("assertions", []):
        assertion_id = assertion["id"]
        assertion_outcomes = [
            run_assertions.get(assertion_id, "unknown")
            for run_assertions in raw_assertions_by_run
        ]
        assertion_results.append(
            {
                "id": assertion_id,
                "critical": bool(assertion.get("critical")),
                "pass": assertion_outcomes.count("pass"),
                "fail": assertion_outcomes.count("fail"),
                "unknown": assertion_outcomes.count("unknown"),
            }
        )
    return {
        "id": case["id"],
        "kind": case["kind"],
        "critical": bool(case["critical"]),
        "result": result_for_runs(case, outcomes, scope=scope),
        "runs": run_counts,
        "assertions": assertion_results,
    }


def artifact_location(repo_root: Path, artifact_root: Path) -> str | None:
    try:
        return artifact_root.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return None


def build_canonical_baseline(
    report: dict[str, Any],
    *,
    context: CurrentContext,
    artifact_root: Path,
    scope: str,
    run_id: str,
) -> dict[str, Any]:
    if scope not in BASELINE_KINDS:
        raise ValueError(f"Unsupported baseline scope: {scope}")
    raw_cases = {
        case.get("id"): case
        for case in report.get("cases", [])
        if isinstance(case, dict) and isinstance(case.get("id"), str)
    }
    selected_ids = set(raw_cases)
    current_ids = {case["id"] for case in context.cases}
    results = [
        normalized_case_result(
            case, raw_cases.get(case["id"]), scope=scope
        )
        for case in context.cases
        if case["id"] in selected_ids or scope == "full"
    ]
    snapshot = report.get("snapshot") if isinstance(report.get("snapshot"), dict) else {}
    evidence_skill_sha = snapshot.get("skill_md_sha256", snapshot.get("skill_sha256"))
    if not valid_sha(evidence_skill_sha, nullable=True):
        evidence_skill_sha = None
    evidence_package_sha = snapshot.get("package_sha256")
    if not valid_sha(evidence_package_sha, nullable=True):
        evidence_package_sha = None
    evidence_cases_sha = snapshot.get("cases_sha256")
    if not valid_sha(evidence_cases_sha, nullable=True):
        evidence_cases_sha = None
    evidence_fixtures_sha = snapshot.get("fixtures_sha256")
    if not valid_sha(evidence_fixtures_sha, nullable=True):
        evidence_fixtures_sha = None
    raw_runner = report.get("runner") if isinstance(report.get("runner"), dict) else {}
    evidence_runner_sha = raw_runner.get("source_sha256")
    if not valid_sha(evidence_runner_sha, nullable=True):
        evidence_runner_sha = None
    skill_is_current = evidence_skill_sha == context.skill_sha256
    package_is_current = evidence_package_sha == context.package_sha256
    cases_are_current = evidence_cases_sha == context.cases_sha256
    all_current_cases = selected_ids == current_ids
    all_cases_pass = bool(results) and all(case["result"] == "pass" for case in results)
    raw_gate_pass = normalize_gate(report) == "pass"
    acceptance_runs = raw_runner.get("runs_per_case") == 1

    blockers = []
    if scope != "full":
        blockers.append("targeted run cannot replace the full current baseline")
    if not all_current_cases:
        blockers.append("run does not cover the exact current case set")
    if not skill_is_current:
        blockers.append("run skill snapshot does not match the current skill")
    if not package_is_current:
        blockers.append("run package snapshot does not match the current package")
    if not cases_are_current:
        blockers.append("run cases snapshot does not match the current cases")
    if not acceptance_runs:
        blockers.append("acceptance requires exactly 1 run per case")
    if snapshot.get("fixtures_sha256") is not None and evidence_fixtures_sha != context.fixtures_sha256:
        blockers.append("run fixtures snapshot does not match the current fixtures")
    if raw_runner.get("source_sha256") is not None and evidence_runner_sha != context.runner_sha256:
        blockers.append("run runner source does not match the current runner")
    if not all_cases_pass or not raw_gate_pass:
        blockers.append("one or more current cases did not satisfy the gate")
    accepted = not blockers

    location = artifact_location(context.repo_root, artifact_root)
    return {
        "schema_version": 1,
        "baseline_kind": scope,
        "acceptance": "accepted" if accepted else "candidate",
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "skill": {
            "name": context.skill_name,
            "version": context.skill_version,
        },
        "current": {
            "skill_sha256": context.skill_sha256,
            "package_sha256": context.package_sha256,
            "cases_sha256": context.cases_sha256,
            "case_count": len(context.cases),
        },
        "evidence": {
            "skill_sha256": evidence_skill_sha,
            "package_sha256": evidence_package_sha,
            "cases_sha256": evidence_cases_sha,
            "fixtures_sha256": evidence_fixtures_sha,
            "runner_sha256": evidence_runner_sha,
        },
        "runner": {
            "name": str(raw_runner.get("name", "codex-exec")),
            "version": str(raw_runner.get("version", "1")),
            "command": str(raw_runner.get("command", "unknown")),
            "platform": str(
                raw_runner.get(
                    "platform",
                    f"{platform.system().lower()}-{platform.release()}",
                )
            ),
            "runtime": str(
                raw_runner.get("runtime", f"python-{platform.python_version()}")
            ),
            "model": str(raw_runner.get("model", "unknown")),
            "runs_per_case": int(raw_runner.get("runs_per_case", 0)),
            **{
                key: str(raw_runner[key])
                for key in OPTIONAL_RUNNER_SHA_KEYS
                if raw_runner.get(key) is not None
            },
            **{
                key: str(raw_runner[key])
                for key in OPTIONAL_RUNNER_VALUE_KEYS
                if raw_runner.get(key) is not None
            },
            **{
                key: int(raw_runner[key])
                for key in OPTIONAL_RUNNER_COUNT_KEYS
                if type(raw_runner.get(key)) is int
            },
        },
        "artifacts": {
            "run_id": run_id,
            "location": location,
            "retention": "repository-ignored" if location else "local-temporary",
        },
        "results": {"cases": results},
        "gate": {
            "status": "pass" if accepted else "blocked",
            "blockers": blockers,
        },
        "limitations": list(report.get("limitations", []))
        if isinstance(report.get("limitations"), list)
        else [],
        "legacy_source": None,
    }


def validate_counts(
    counts: Any,
    *,
    label: str,
    errors: list[dict[str, str]],
) -> None:
    unknown_keys(
        counts,
        RUN_COUNT_KEYS,
        code="baseline.runs.unknown_key",
        label=label,
        errors=errors,
    )
    if not isinstance(counts, dict):
        return
    for key in RUN_COUNT_KEYS:
        if type(counts.get(key)) is not int or counts[key] < 0:
            issue(errors, "baseline.runs.count", f"{label}.{key} must be a non-negative integer")
    if all(type(counts.get(key)) is int for key in RUN_COUNT_KEYS):
        if counts["total"] != counts["pass"] + counts["fail"] + counts["unknown"]:
            issue(errors, "baseline.runs.total", f"{label} counts must add up to total")


def is_absolute_artifact(value: str) -> bool:
    parsed = urlsplit(value)
    if parsed.scheme in {"artifact", "https"}:
        return False
    if parsed.scheme or parsed.netloc:
        return True
    return (
        PurePosixPath(value).is_absolute()
        or PureWindowsPath(value).is_absolute()
        or bool(PureWindowsPath(value).drive)
    )


def validate_baseline(
    baseline: Any,
    *,
    context: CurrentContext,
) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    unknown_keys(
        baseline,
        TOP_LEVEL_KEYS,
        code="baseline.unknown_key",
        label="baseline",
        errors=errors,
    )
    if not isinstance(baseline, dict):
        return errors
    if baseline.get("schema_version") != 1 or type(baseline.get("schema_version")) is not int:
        issue(errors, "baseline.schema_version", "schema_version must be integer 1")
    if baseline.get("baseline_kind") not in BASELINE_KINDS:
        issue(errors, "baseline.kind", "baseline_kind must be full, targeted, or static")
    if baseline.get("acceptance") not in ACCEPTANCE_RESULTS:
        issue(errors, "baseline.acceptance", "invalid acceptance state")
    generated_at = baseline.get("generated_at")
    try:
        datetime.fromisoformat(str(generated_at).replace("Z", "+00:00"))
    except ValueError:
        issue(errors, "baseline.generated_at", "generated_at must be an ISO-8601 timestamp")

    skill = baseline.get("skill")
    unknown_keys(
        skill,
        SKILL_KEYS,
        code="baseline.skill.unknown_key",
        label="skill",
        errors=errors,
    )
    if isinstance(skill, dict):
        if skill.get("name") != context.skill_name:
            issue(errors, "baseline.skill.name", f"skill.name must equal {context.skill_name!r}")
        if not isinstance(skill.get("version"), str) or not skill["version"]:
            issue(errors, "baseline.skill.version", "skill.version must be a non-empty string")

    current = baseline.get("current")
    unknown_keys(
        current,
        CURRENT_KEYS,
        code="baseline.current.unknown_key",
        label="current",
        errors=errors,
    )
    expected_current = {
        "skill_sha256": context.skill_sha256,
        "package_sha256": context.package_sha256,
        "cases_sha256": context.cases_sha256,
        "case_count": len(context.cases),
    }
    if isinstance(current, dict):
        for key, expected in expected_current.items():
            if current.get(key) != expected:
                issue(
                    errors,
                    "baseline.current.mismatch",
                    f"current.{key} does not match the repository",
                )

    evidence = baseline.get("evidence")
    unknown_keys(
        evidence,
        EVIDENCE_KEYS,
        code="baseline.evidence.unknown_key",
        label="evidence",
        errors=errors,
    )
    if isinstance(evidence, dict):
        for key in EVIDENCE_KEYS:
            if not valid_sha(evidence.get(key), nullable=True):
                issue(
                    errors,
                    "baseline.evidence.sha256",
                    f"evidence.{key} must be a SHA-256 string or null",
                )

    runner = baseline.get("runner")
    unknown_keys(
        runner,
        RUNNER_KEYS,
        code="baseline.runner.unknown_key",
        label="runner",
        errors=errors,
    )
    if isinstance(runner, dict):
        for key in RUNNER_KEYS - {"runs_per_case"} - OPTIONAL_RUNNER_SHA_KEYS - OPTIONAL_RUNNER_VALUE_KEYS - OPTIONAL_RUNNER_COUNT_KEYS:
            if not isinstance(runner.get(key), str) or not runner[key]:
                issue(errors, "baseline.runner.value", f"runner.{key} must be a non-empty string")
        for key in OPTIONAL_RUNNER_SHA_KEYS:
            if key in runner and not valid_sha(runner.get(key), nullable=False):
                issue(errors, "baseline.runner.sha256", f"runner.{key} must be a SHA-256 string")
        for key in OPTIONAL_RUNNER_VALUE_KEYS:
            if key in runner and (
                not isinstance(runner.get(key), str) or not runner[key]
            ):
                issue(errors, "baseline.runner.value", f"runner.{key} must be a non-empty string")
        for key in OPTIONAL_RUNNER_COUNT_KEYS:
            if key in runner and (
                type(runner.get(key)) is not int or runner[key] < 0
            ):
                issue(errors, "baseline.runner.count", f"runner.{key} must be a non-negative integer")
        if type(runner.get("runs_per_case")) is not int or runner["runs_per_case"] < 0:
            issue(
                errors,
                "baseline.runner.runs_per_case",
                "runner.runs_per_case must be a non-negative integer",
            )
        if baseline.get("acceptance") == "accepted" and runner.get("runs_per_case") not in {1, 3}:
            issue(
                errors,
                "baseline.acceptance.runs_per_case",
                "accepted behavior evidence requires 1 run per case; legacy 3-run baselines remain valid",
            )

    artifacts = baseline.get("artifacts")
    unknown_keys(
        artifacts,
        ARTIFACT_KEYS,
        code="baseline.artifacts.unknown_key",
        label="artifacts",
        errors=errors,
    )
    if isinstance(artifacts, dict):
        if not isinstance(artifacts.get("run_id"), str) or not artifacts["run_id"]:
            issue(errors, "baseline.artifacts.run_id", "artifacts.run_id must be non-empty")
        location = artifacts.get("location")
        if location is not None and (
            not isinstance(location, str) or not location or is_absolute_artifact(location)
        ):
            issue(
                errors,
                "baseline.artifacts.absolute",
                "artifacts.location must be null, relative, artifact://, or https://",
            )
        if artifacts.get("retention") not in {
            "repository-ignored",
            "ci",
            "local-temporary",
            "unavailable",
        }:
            issue(errors, "baseline.artifacts.retention", "invalid artifacts.retention")

    expected_cases = {case["id"]: case for case in context.cases}
    results = baseline.get("results")
    unknown_keys(
        results,
        RESULT_CONTAINER_KEYS,
        code="baseline.results.unknown_key",
        label="results",
        errors=errors,
    )
    result_cases = results.get("cases") if isinstance(results, dict) else None
    if not isinstance(result_cases, list):
        issue(errors, "baseline.results.cases", "results.cases must be a list")
        result_cases = []
    seen_cases: set[str] = set()
    normalized_cases: dict[str, dict[str, Any]] = {}
    for index, case_result in enumerate(result_cases):
        label = f"results.cases[{index}]"
        unknown_keys(
            case_result,
            CASE_RESULT_KEYS,
            code="baseline.case.unknown_key",
            label=label,
            errors=errors,
        )
        if not isinstance(case_result, dict):
            continue
        case_id = case_result.get("id")
        if not isinstance(case_id, str) or case_id in seen_cases:
            issue(errors, "baseline.case.id", f"{label}.id must be a unique string")
            continue
        seen_cases.add(case_id)
        normalized_cases[case_id] = case_result
        expected = expected_cases.get(case_id)
        if expected is None:
            issue(errors, "baseline.case.unexpected", f"unexpected case id: {case_id}")
        else:
            if case_result.get("kind") != expected.get("kind"):
                issue(errors, "baseline.case.kind", f"{case_id} kind does not match cases.yaml")
            if type(case_result.get("critical")) is not bool or case_result.get("critical") != expected.get("critical"):
                issue(
                    errors,
                    "baseline.case.critical",
                    f"{case_id} critical does not match cases.yaml",
                )
        if case_result.get("result") not in RESULTS:
            issue(errors, "baseline.case.result", f"{case_id} has invalid result")
        validate_counts(case_result.get("runs"), label=f"{case_id}.runs", errors=errors)

        assertions = case_result.get("assertions")
        if not isinstance(assertions, list):
            issue(errors, "baseline.assertions", f"{case_id}.assertions must be a list")
            assertions = []
        expected_assertions = {
            assertion["id"]: assertion
            for assertion in (expected or {}).get("expected", {}).get("assertions", [])
        }
        seen_assertions = set()
        for assertion_index, assertion in enumerate(assertions):
            assertion_label = f"{case_id}.assertions[{assertion_index}]"
            unknown_keys(
                assertion,
                ASSERTION_RESULT_KEYS,
                code="baseline.assertion.unknown_key",
                label=assertion_label,
                errors=errors,
            )
            if not isinstance(assertion, dict):
                continue
            assertion_id = assertion.get("id")
            if not isinstance(assertion_id, str) or assertion_id in seen_assertions:
                issue(errors, "baseline.assertion.id", f"{assertion_label}.id must be unique")
                continue
            seen_assertions.add(assertion_id)
            expected_assertion = expected_assertions.get(assertion_id)
            if expected_assertion is None:
                issue(
                    errors,
                    "baseline.assertion.unexpected",
                    f"unexpected assertion id: {case_id}.{assertion_id}",
                )
            elif (
                type(assertion.get("critical")) is not bool
                or assertion.get("critical") != expected_assertion.get("critical")
            ):
                issue(
                    errors,
                    "baseline.assertion.critical",
                    f"{case_id}.{assertion_id} critical does not match cases.yaml",
                )
            for key in {"pass", "fail", "unknown"}:
                if type(assertion.get(key)) is not int or assertion[key] < 0:
                    issue(
                        errors,
                        "baseline.assertion.count",
                        f"{case_id}.{assertion_id}.{key} must be a non-negative integer",
                    )
        missing_assertions = sorted(set(expected_assertions) - seen_assertions)
        if missing_assertions:
            issue(
                errors,
                "baseline.assertion.missing",
                f"{case_id} is missing assertions: {', '.join(missing_assertions)}",
            )

    gate = baseline.get("gate")
    unknown_keys(
        gate,
        GATE_KEYS,
        code="baseline.gate.unknown_key",
        label="gate",
        errors=errors,
    )
    if isinstance(gate, dict):
        if gate.get("status") not in GATE_RESULTS:
            issue(errors, "baseline.gate.status", "gate.status must be pass, fail, or blocked")
        blockers = gate.get("blockers")
        if not isinstance(blockers, list) or any(not isinstance(item, str) for item in blockers):
            issue(errors, "baseline.gate.blockers", "gate.blockers must be a list of strings")
    limitations = baseline.get("limitations")
    if not isinstance(limitations, list) or any(not isinstance(item, str) for item in limitations):
        issue(errors, "baseline.limitations", "limitations must be a list of strings")
    legacy_source = baseline.get("legacy_source")
    if legacy_source is not None and (
        not isinstance(legacy_source, str)
        or not legacy_source
        or is_absolute_artifact(legacy_source)
    ):
        issue(errors, "baseline.legacy_source", "legacy_source must be null or relative")

    if baseline.get("acceptance") == "accepted":
        if baseline.get("baseline_kind") != "full":
            issue(errors, "baseline.acceptance.scope", "accepted current baseline must be full")
        if not isinstance(gate, dict) or gate.get("status") != "pass":
            issue(errors, "baseline.acceptance.gate", "accepted baseline must have gate.status pass")
        if isinstance(evidence, dict):
            evidence_current = (
                evidence.get("skill_sha256") == context.skill_sha256
                and evidence.get("package_sha256") == context.package_sha256
                and evidence.get("cases_sha256") == context.cases_sha256
            )
            if not evidence_current:
                issue(
                    errors,
                    "baseline.acceptance.stale",
                    "accepted baseline evidence must match all current hashes",
                )
            optional_current = {
                "fixtures_sha256": context.fixtures_sha256,
                "runner_sha256": context.runner_sha256,
            }
            for key, expected in optional_current.items():
                if evidence.get(key) is not None and evidence.get(key) != expected:
                    issue(
                        errors,
                        "baseline.acceptance.stale",
                        f"accepted baseline evidence.{key} must match the repository",
                    )
        if set(normalized_cases) != set(expected_cases):
            issue(
                errors,
                "baseline.acceptance.case_set",
                "accepted baseline must cover the exact current case set",
            )
        for case_id, case_result in normalized_cases.items():
            expected = expected_cases.get(case_id)
            if expected is None:
                continue
            counts = case_result.get("runs")
            if not isinstance(counts, dict):
                continue
            if expected.get("critical") and (
                case_result.get("result") != "pass"
                or counts.get("total", 0) < 1
                or counts.get("pass") != counts.get("total")
                or counts.get("fail") != 0
                or counts.get("unknown") != 0
            ):
                issue(
                    errors,
                    "baseline.acceptance.critical_case",
                    f"critical case {case_id} must pass every run with no unknown",
                )
            for assertion in case_result.get("assertions", []):
                if not isinstance(assertion, dict) or not assertion.get("critical"):
                    continue
                if (
                    assertion.get("pass") != counts.get("total")
                    or assertion.get("fail") != 0
                    or assertion.get("unknown") != 0
                ):
                    issue(
                        errors,
                        "baseline.acceptance.critical_assertion",
                        f"critical assertion {case_id}.{assertion.get('id')} must pass every run",
                    )
    return errors
