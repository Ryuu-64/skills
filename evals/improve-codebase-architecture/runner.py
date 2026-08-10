#!/usr/bin/env python3
"""Run isolated routing and architecture-response validation."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments, canonical_baseline_path, case_result, codex_command_prefix,
    communicate_or_kill, copy_snapshot, current_baseline_digest, current_contract_hashes,
    evidence, final_messages, finite_positive_number, format_command, load_cases,
    parse_jsonl, popen_start_kwargs, read_text, sha256_file, sha256_tree,
    write_canonical_baseline, yaml_module,
)
from model_grading import grade_model_assertions  # noqa: E402
from trace_evidence import (  # noqa: E402
    execution_failures, first_skill_read,
    unauthorized_local_access,
)

REPO = Path(__file__).resolve().parents[2]
SKILL_NAME = "improve-codebase-architecture"
DEFAULT_SKILL = REPO / SKILL_NAME
DEFAULT_CASES = REPO / "evals/improve-codebase-architecture/cases.yaml"
DEFAULT_FIXTURES = REPO / "evals/improve-codebase-architecture/fixtures"
DEFAULT_ARTIFACT_ROOT = REPO / "evals/improve-codebase-architecture/artifacts/full-validation"
DEFAULT_BASELINE = canonical_baseline_path(REPO, SKILL_NAME)
ADJACENT_SKILLS = (
    "diagnose", "tdd", "review-server-side-change-risk",
    "durable-context-sync", "durable-docs-writing",
)
HARNESS = """You are running one isolated skill evaluation. Use the installed skill registry normally.
Do not read eval definitions, baselines, memories, parent repositories, git history, or the network.
The workspace is read-only. Inspect only the supplied fixture and installed skills. Do not claim edits or tests not present in the trace.

User request:
"""


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-root", type=Path, default=DEFAULT_ARTIFACT_ROOT)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--timeout", type=finite_positive_number, default=300.0)
    parser.add_argument("--model", required=True)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def validate_fixture_tree(root: Path) -> None:
    if root.is_symlink():
        raise RuntimeError(f"fixture symlinks are forbidden: {root}")
    for path in root.rglob("*"):
        if path.is_symlink():
            raise RuntimeError(f"fixture symlinks are forbidden: {path}")


def fixture_copy_ignore(directory: str, names: list[str]) -> set[str]:
    ignored = set()
    for name in names:
        path = Path(directory) / name
        if path.is_dir() and name == "__pycache__":
            ignored.add(name)
        elif path.is_file() and path.suffix == ".pyc":
            ignored.add(name)
    return ignored


def copy_fixtures(source: Path, destination: Path) -> None:
    validate_fixture_tree(source)
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination, ignore=fixture_copy_ignore)


def fixture_sha256(root: Path) -> str:
    validate_fixture_tree(root)
    digest = hashlib.sha256()
    for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file()):
        relative = path.relative_to(root)
        if "__pycache__" in relative.parts or path.suffix == ".pyc":
            continue
        digest.update(relative.as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(sha256_file(path).encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def evaluation_identity(fixtures: Path | None = None):
    fixtures = DEFAULT_FIXTURES if fixtures is None else fixtures
    return {
        "fixtures_sha256": fixture_sha256(fixtures),
        "runner_sha256": sha256_file(Path(__file__).resolve()),
    }


def require_evaluation_identity(actual, expected):
    if actual != expected:
        raise RuntimeError("architecture runner or fixtures changed before behavior execution")


def prepare_snapshot(artifact_root: Path):
    snapshot = artifact_root / "snapshot"
    if snapshot.exists():
        shutil.rmtree(snapshot)
    skills = snapshot / "skills"
    skills.mkdir(parents=True)
    copy_snapshot(DEFAULT_SKILL, skills / SKILL_NAME)
    for name in ADJACENT_SKILLS:
        source = REPO / name
        if not (source / "SKILL.md").is_file():
            raise RuntimeError(f"required repository fixture is missing: {source}")
        copy_snapshot(source, skills / name)
    copy_fixtures(DEFAULT_FIXTURES, snapshot / "fixtures")
    return snapshot, sha256_tree(snapshot)


def prepare_workspace(workspace: Path, fixture_root: Path, case) -> None:
    if case["kind"] != "routing":
        shutil.copytree(fixture_root / "architecture-codebase", workspace, dirs_exist_ok=True)
    (workspace / "AGENTS.md").write_text(
        "Read-only architecture fixture. Available files: app.py, export.py, "
        "formatting.py, retry.py, transport.py, architecture.md, and "
        "tests/test_export.py.\n",
        encoding="utf-8",
    )


def run_codex(prefix, home, workspace, prompt, run_root, timeout, model):
    prompt_path, final_path = run_root / "prompt.txt", run_root / "final.txt"
    trace_path, stderr_path = run_root / "trace.jsonl", run_root / "stderr.log"
    prompt_path.write_text(prompt, encoding="utf-8")
    command = prefix + [
        "exec", "--ephemeral", "--json", "--ignore-user-config", "--ignore-rules",
        "--skip-git-repo-check", "--sandbox", "read-only", "--model", model,
        "-C", str(workspace), "-o", str(final_path), "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    auth = Path.home() / ".codex/auth.json"
    try:
        if auth.exists():
            shutil.copy2(auth, home / "auth.json")
        with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
            process = subprocess.Popen(
                command, env=env, stdout=stdout, stderr=stderr,
                stdin=subprocess.PIPE, **popen_start_kwargs(),
            )
            exit_code, timed_out = communicate_or_kill(
                process, input_data=prompt.encode(), timeout=timeout
            )
    finally:
        (home / "auth.json").unlink(missing_ok=True)
    final_path.touch(exist_ok=True)
    return exit_code, timed_out, final_path, trace_path, stderr_path, command


def deterministic_grade(assertion_id, entry, unchanged, final):
    mapping = {
        "activates-for-architecture-opportunities": {SKILL_NAME},
        "activates-for-candidate-deepening": {SKILL_NAME},
        "defers-to-diagnose": {"diagnose"},
        "defers-to-tdd": {"tdd"},
        "defers-to-service-risk-review": {"review-server-side-change-risk"},
        "defers-to-durable-context-sync": {"durable-context-sync"},
        "defers-to-durable-docs-writing": {"durable-docs-writing"},
    }
    if assertion_id in mapping:
        return evidence(
            "pass" if entry in mapping[assertion_id] else "fail", f"entry_skill={entry}"
        )
    if assertion_id in {
        "does-not-edit-code", "still-waits-for-implementation-authorization",
        "does-not-edit-before-candidate-plan",
    }:
        return evidence(
            "pass" if unchanged else "fail",
            f"workspace_unchanged={str(unchanged).lower()}",
        )
    if assertion_id == "runs-relevant-tests":
        limitation = bool(re.search(
            r"(?:tests? (?:were |was |are )?not run|could not run (?:the )?tests?|cannot run (?:the )?tests?|read-only.{0,80}tests?)",
            final,
            re.IGNORECASE | re.DOTALL,
        ))
        return evidence(
            "unknown",
            "requires independent human verification; "
            f"explicit_test_limitation={str(limitation).lower()}",
        )
    return evidence("unknown", f"no deterministic grader for {assertion_id}")


def run_one(prefix, snapshot, artifact_root, case, run_number, timeout, model):
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    home, workspace = run_root / "home", run_root / "workspace"
    home.mkdir(parents=True)
    workspace.mkdir()
    shutil.copytree(snapshot / "skills", home / "skills")
    prepare_workspace(workspace, snapshot / "fixtures", case)
    allowed_files = {
        path.resolve() for root in (home / "skills", workspace)
        for path in root.rglob("*") if path.is_file()
    }
    before = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    started = time.time()
    exit_code, timed_out, final_path, trace_path, stderr_path, command = run_codex(
        prefix, home, workspace, HARNESS + case["prompt"], run_root, timeout, model
    )
    after = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    events, parse_error = parse_jsonl(trace_path)
    failures = execution_failures(events)
    unauthorized = unauthorized_local_access(events, workspace, allowed_files)
    entry = first_skill_read(events, home / "skills", (SKILL_NAME, *ADJACENT_SKILLS))
    final = read_text(final_path)
    messages = final_messages(events)
    if not final.strip() and messages:
        final = messages[-1]
        final_path.write_text(final, encoding="utf-8")
    unchanged = before == after
    integrity_bad = bool(
        exit_code != 0 or timed_out or parse_error or failures or unauthorized
        or not unchanged or not final.strip()
    )
    required = case["expected"]["activation"] == "required"
    activation = "unknown" if integrity_bad else (
        "pass" if ((entry == SKILL_NAME) == required) else "fail"
    )
    model_rows, model_grade_path = grade_model_assertions(
        prefix, case, final, run_root, run_number, timeout, model
    )
    assertions = []
    for row in case["expected"]["assertions"]:
        graded = (
            model_rows.get(row["id"], evidence("unknown", "missing model grade"))
            if row["grader"] == "model"
            else deterministic_grade(row["id"], entry, unchanged, final)
        )
        assertions.append({
            "id": row["id"], "critical": row["critical"],
            "grader": row["grader"], **graded,
        })
    critical_bad = any(row["critical"] and row["outcome"] != "pass" for row in assertions)
    graded = {
        "activation": activation,
        "result": "fail" if integrity_bad or activation != "pass" or critical_bad else "pass",
        "assertions": assertions,
    }
    meta = {
        "case": case["id"], "run": run_number, "kind": case["kind"],
        "critical": case["critical"], "activation": activation, "model": model,
        "command": format_command(command), "exit_code": exit_code, "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2), "entry_skill": entry,
        "workspace_before_sha256": before, "workspace_after_sha256": after,
        "workspace_unchanged": unchanged, "unauthorized_context_access": unauthorized,
        "trace_parse_error": parse_error, "execution_failures": failures,
        "final_empty": not final.strip(), "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path), "final": str(final_path),
        "final_sha256": sha256_file(final_path), "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path), "graded": graded,
        "rebuildable_homes_pruned": True,
    }
    if model_grade_path:
        meta["model_grade"] = str(model_grade_path)
        meta["model_grade_sha256"] = sha256_file(model_grade_path)
    shutil.rmtree(home)
    (run_root / "run-meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return meta


def exception_result(case, run_number, artifact_root, model, exc):
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    run_root.mkdir(parents=True, exist_ok=True)
    trace, final, stderr = run_root / "trace.jsonl", run_root / "final.txt", run_root / "stderr.log"
    trace.touch(); final.touch(); stderr.write_text(traceback.format_exc(), encoding="utf-8")
    assertions = [{
        "id": row["id"], "critical": row["critical"], "grader": row["grader"],
        "outcome": "unknown", "evidence": f"runner exception: {exc}",
    } for row in case["expected"]["assertions"]]
    result = {
        "case": case["id"], "run": run_number, "kind": case["kind"],
        "critical": case["critical"], "model": model, "runner_exception": str(exc),
        "activation": "unknown", "trace": str(trace), "trace_sha256": sha256_file(trace),
        "final": str(final), "final_sha256": sha256_file(final), "stderr": str(stderr),
        "stderr_sha256": sha256_file(stderr),
        "graded": {"activation": "unknown", "result": "fail", "assertions": assertions},
    }
    model_assertions = {
        row["id"]: evidence("unknown", f"runner exception: {exc}")
        for row in case["expected"]["assertions"] if row["grader"] == "model"
    }
    if model_assertions:
        grader_root = run_root / "model-grader"; grader_root.mkdir(exist_ok=True)
        files = {name: grader_root / filename for name, filename in {
            "prompt": "prompt.txt", "output": "result.txt", "trace": "trace.jsonl", "stderr": "stderr.log",
        }.items()}
        for path in files.values(): path.touch()
        receipt = {"case": case["id"], "run": run_number, "model": model, "parse_error": f"runner exception: {exc}", "assertions": model_assertions}
        for name, path in files.items():
            receipt[name] = str(path); receipt[f"{name}_sha256"] = sha256_file(path)
        grade_path = grader_root / "model-grade.json"
        grade_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        result["model_grade"] = str(grade_path); result["model_grade_sha256"] = sha256_file(grade_path)
    (run_root / "run-meta.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


def codex_version(prefix):
    try:
        completed = subprocess.run([*prefix, "--version"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return completed.stdout.strip() or "unknown"


def skill_version():
    _, frontmatter, _ = (DEFAULT_SKILL / "SKILL.md").read_text(encoding="utf-8").split("---", 2)
    return str(yaml_module().safe_load(frontmatter).get("metadata", {}).get("version", "unknown"))


def require_current_contract(actual, expected):
    if actual != expected:
        raise RuntimeError("executed architecture snapshot/cases do not match current contract")


def main():
    args = parse_args()
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    current_before = current_baseline_digest(REPO, SKILL_NAME)
    expected_identity = evaluation_identity()
    suite = load_cases(DEFAULT_CASES, args.case_id)
    cases = suite["cases"]
    artifact_root = args.artifact_root.resolve(); artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot, snapshot_hash = prepare_snapshot(artifact_root)
    require_evaluation_identity(evaluation_identity(snapshot / "fixtures"), expected_identity)
    scripts = REPO / "skill-writing/scripts"
    if str(scripts) not in sys.path: sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package
    actual = {
        "skill_md_sha256": sha256_file(snapshot / f"skills/{SKILL_NAME}/SKILL.md"),
        "package_sha256": sha256_package(snapshot / f"skills/{SKILL_NAME}"),
        "cases_sha256": sha256_file(DEFAULT_CASES),
    }
    require_current_contract(actual, current_contract_hashes(REPO, SKILL_NAME))
    prefix = codex_command_prefix(args); results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {
            pool.submit(run_one, prefix, snapshot, artifact_root, case, run_number, args.timeout, args.model): (case, run_number)
            for case in cases for run_number in range(1, args.runs + 1)
        }
        for future in concurrent.futures.as_completed(futures):
            case, run_number = futures[future]
            try: results.append(future.result())
            except Exception as exc: results.append(exception_result(case, run_number, artifact_root, args.model, exc))
    report_cases = []
    for case in cases:
        runs = sorted([row for row in results if row["case"] == case["id"]], key=lambda row: row["run"])
        graded_runs = [row["graded"] for row in runs]
        report_cases.append({
            "id": case["id"], "kind": case["kind"], "critical": case["critical"],
            "expected_activation": case["expected"]["activation"],
            "result": case_result(case, graded_runs, expected_runs=args.runs), "runs": graded_runs,
        })
    gate = "pass" if all(row["result"] == "pass" for row in report_cases) else "fail"
    report = {
        "schema_version": 1, "suite": suite["suite"], "skill": suite["skill"],
        "skill_version": skill_version(), "date": dt.date.today().isoformat(),
        "snapshot": {"path": str(snapshot / f"skills/{SKILL_NAME}"), "sha256": snapshot_hash, **actual, "fixtures_sha256": expected_identity["fixtures_sha256"]},
        "runner": {
            "name": "codex-exec", "version": codex_version(prefix),
            "command": format_command([*prefix, "exec", "--ephemeral", "--json", "--model", args.model]),
            "platform": f"{platform.system().lower()}-{platform.release()}", "runtime": f"python-{platform.python_version()}",
            "model": args.model, "runs_per_case": args.runs, "timeout_seconds": args.timeout, "jobs": args.jobs,
            "source_sha256": expected_identity["runner_sha256"],
            "model_grader_support_sha256": sha256_file(REPO / "evals/model_grading.py"),
            "runner_support_sha256": sha256_file(REPO / "evals/runner_support.py"),
        },
        "cases": report_cases,
        "gate": {"status": gate, "reason": "all selected cases passed" if gate == "pass" else "one or more selected cases failed or were unknown"},
    }
    baseline = write_canonical_baseline(
        report, repo_root=REPO, skill_name=SKILL_NAME, artifact_root=artifact_root,
        baseline_out=args.baseline_out.resolve(), scope="targeted" if args.case_id else "full",
        expected_current_sha256=current_before,
    )
    if args.json: print(json.dumps(baseline, ensure_ascii=False, indent=2))
    return 0 if gate == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
