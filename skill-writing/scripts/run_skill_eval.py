#!/usr/bin/env python3
"""Run a declarative isolated skill evaluation through the shared engine."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path
from typing import Any


SOURCE_REPO = Path(__file__).resolve().parents[2]
SHARED_SUPPORT = Path(__file__).resolve().parent
if str(SHARED_SUPPORT) not in sys.path:
    sys.path.insert(0, str(SHARED_SUPPORT))

from runner_support import (  # noqa: E402
    add_codex_arguments,
    canonical_baseline_path,
    case_result,
    codex_command_prefix,
    communicate_or_kill,
    copy_snapshot,
    current_baseline_digest,
    current_contract_hashes,
    evidence,
    final_messages,
    finite_positive_number,
    format_command,
    load_cases,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    remove_rebuildable_tree,
    sha256_file,
    sha256_tree,
    write_canonical_baseline,
    yaml_module,
)
from model_grader_support import (  # noqa: E402
    execution_failures,
    first_skill_read,
    grade_model_assertions,
    unauthorized_local_access,
)


HARNESS = """You are running one isolated skill evaluation. Use the installed skill registry normally.
Do not read eval definitions, baselines, memories, parent repositories, git history, or the network.
The workspace is read-only. Do not claim to have changed files or run tests that are not present.

User request:
"""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=SOURCE_REPO)
    parser.add_argument("--skill", required=True)
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--timeout", type=finite_positive_number, default=300.0)
    parser.add_argument("--model", required=True)
    parser.add_argument("--grader-model")
    parser.add_argument("--codex-profile-file", type=Path)
    parser.add_argument("--schedule-seed", type=int)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    parser.add_argument("--grader-codex")
    parser.add_argument("--grader-codex-command")
    parser.add_argument("--grader-codex-npx-version")
    args = parser.parse_args(argv)
    if args.runs < 1 or args.jobs < 1:
        parser.error("--runs and --jobs must be >= 1")
    return args


def load_suite(repo_root: Path, skill_name: str, case_ids: list[str]) -> dict[str, Any]:
    suite = load_cases(repo_root / "evals" / skill_name / "cases.yaml", case_ids)
    execution = suite.get("execution")
    if not isinstance(execution, dict) or execution.get("engine") != "shared":
        raise SystemExit(f"{skill_name} does not declare execution.engine: shared")
    if execution.get("profile") != "isolated-skill-routing":
        raise SystemExit(f"unsupported shared profile for {skill_name}")
    return suite


def deterministic_grade(
    assertion: dict[str, Any], entry_skill: str | None
) -> dict[str, str]:
    config = assertion.get("grader_config")
    if not isinstance(config, dict) or config.get("check") != "entry-skill-in":
        return evidence(
            "unknown", f"unsupported deterministic check for {assertion.get('id')}"
        )
    allowed = config.get("allowed")
    if not isinstance(allowed, list) or not allowed:
        return evidence(
            "unknown", f"invalid allowed entry skills for {assertion.get('id')}"
        )
    return evidence(
        "pass" if entry_skill in allowed else "fail",
        f"entry_skill={entry_skill}; allowed={','.join(allowed)}",
    )


def grader_command_prefix(args: argparse.Namespace) -> list[str]:
    if not any(
        (
            args.grader_codex,
            args.grader_codex_command,
            args.grader_codex_npx_version,
        )
    ):
        return codex_command_prefix(args)
    values = argparse.Namespace(
        codex=args.grader_codex or args.codex,
        codex_command=args.grader_codex_command,
        codex_npx_version=args.grader_codex_npx_version,
    )
    return codex_command_prefix(values)


def prepare_snapshot(
    repo_root: Path,
    skill_name: str,
    adjacent_skills: list[str],
    artifact_root: Path,
) -> tuple[Path, str]:
    snapshot = artifact_root / "snapshot"
    if snapshot.exists():
        shutil.rmtree(snapshot)
    skills = snapshot / "skills"
    skills.mkdir(parents=True)
    for name in (skill_name, *adjacent_skills):
        source = repo_root / name
        if not (source / "SKILL.md").is_file():
            raise RuntimeError(f"required repository fixture is missing: {source}")
        copy_snapshot(source, skills / name)
    return snapshot, sha256_tree(snapshot)


def run_codex(
    prefix: list[str],
    home: Path,
    workspace: Path,
    prompt: str,
    run_root: Path,
    timeout: float,
    model: str,
    profile_file: Path | None = None,
) -> tuple[int, bool, Path, Path, Path, list[str]]:
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(prompt, encoding="utf-8")
    profile_args: list[str] = []
    profile_destination: Path | None = None
    if profile_file is not None:
        profile_file = profile_file.resolve()
        if not profile_file.is_file() or not profile_file.name.endswith(".config.toml"):
            raise ValueError(
                "--codex-profile-file must name an existing *.config.toml file"
            )
        profile_name = profile_file.name.removesuffix(".config.toml")
        if not profile_name:
            raise ValueError("--codex-profile-file must include a profile name")
        profile_destination = home / profile_file.name
        shutil.copy2(profile_file, profile_destination)
        profile_args = ["--profile", profile_name]
    config_args = [] if profile_file is not None else ["--ignore-user-config"]
    command = prefix + profile_args + [
        "exec", "--ephemeral", "--json", *config_args, "--ignore-rules",
        "--skip-git-repo-check", "--sandbox", "read-only", "--model", model,
        "-C", str(workspace), "-o", str(final_path), "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    auth = Path.home() / ".codex" / "auth.json"
    try:
        if profile_file is None and auth.exists():
            shutil.copy2(auth, home / "auth.json")
        with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
            process = subprocess.Popen(
                command,
                env=env,
                stdout=stdout,
                stderr=stderr,
                stdin=subprocess.PIPE,
                **popen_start_kwargs(),
            )
            exit_code, timed_out = communicate_or_kill(
                process, input_data=prompt.encode(), timeout=timeout
            )
    finally:
        (home / "auth.json").unlink(missing_ok=True)
        if profile_destination is not None:
            profile_destination.unlink(missing_ok=True)
    final_path.touch(exist_ok=True)
    return exit_code, timed_out, final_path, trace_path, stderr_path, command


def run_one(
    target_prefix: list[str],
    grader_prefix: list[str],
    snapshot: Path,
    artifact_root: Path,
    suite: dict[str, Any],
    case: dict[str, Any],
    run_number: int,
    timeout: float,
    model: str,
    grader_model: str,
    profile_file: Path | None = None,
) -> dict[str, Any]:
    skill_name = suite["skill"]
    adjacent = suite["execution"]["adjacent_skills"]
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists() and not remove_rebuildable_tree(run_root):
        raise RuntimeError(f"cannot replace generated run directory: {run_root}")
    home, workspace = run_root / "home", run_root / "workspace"
    home.mkdir(parents=True)
    workspace.mkdir()
    shutil.copytree(snapshot / "skills", home / "skills")
    (workspace / "AGENTS.md").write_text(
        "Read-only response fixture.\n", encoding="utf-8"
    )
    before = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    started = time.time()
    exit_code, timed_out, final_path, trace_path, stderr_path, command = run_codex(
        target_prefix,
        home,
        workspace,
        HARNESS + case["prompt"],
        run_root,
        timeout,
        model,
        profile_file,
    )
    after = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    events, parse_error = parse_jsonl(trace_path)
    failures = execution_failures(events)
    allowed_files = {
        path
        for root in (home / "skills", workspace)
        for path in root.rglob("*")
        if path.is_file()
    }
    unauthorized = unauthorized_local_access(events, workspace, allowed_files)
    entry = first_skill_read(events, home / "skills", (skill_name, *adjacent))
    final = read_text(final_path)
    messages = final_messages(events)
    if not final.strip() and messages:
        final = messages[-1]
        final_path.write_text(final, encoding="utf-8")
    required = case["expected"]["activation"] == "required"
    integrity_bad = bool(
        exit_code != 0
        or timed_out
        or parse_error
        or failures
        or unauthorized
        or before != after
        or not final.strip()
    )
    activation = "unknown" if integrity_bad else (
        "pass" if ((entry == skill_name) == required) else "fail"
    )
    model_rows, model_grade_path = grade_model_assertions(
        grader_prefix, case, final, run_root, run_number, timeout, grader_model
    )
    assertions = []
    for row in case["expected"]["assertions"]:
        graded = (
            model_rows.get(row["id"], evidence("unknown", "missing model grade"))
            if row["grader"] == "model"
            else deterministic_grade(row, entry)
        )
        assertions.append(
            {
                "id": row["id"],
                "critical": row["critical"],
                "grader": row["grader"],
                **graded,
            }
        )
    critical_bad = any(
        row["critical"] and row["outcome"] != "pass" for row in assertions
    )
    graded = {
        "activation": activation,
        "result": "fail"
        if integrity_bad or activation != "pass" or critical_bad
        else "pass",
        "assertions": assertions,
    }
    meta = {
        "case": case["id"], "run": run_number, "kind": case["kind"],
        "critical": case["critical"], "activation": activation, "model": model,
        "grader_model": grader_model, "command": format_command(command),
        "exit_code": exit_code, "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2), "entry_skill": entry,
        "workspace_before_sha256": before, "workspace_after_sha256": after,
        "workspace_unchanged": before == after,
        "unauthorized_context_access": unauthorized,
        "trace_parse_error": parse_error, "execution_failures": failures,
        "final_empty": not final.strip(), "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path), "final": str(final_path),
        "final_sha256": sha256_file(final_path), "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path), "graded": graded,
    }
    if model_grade_path:
        meta["model_grade"] = str(model_grade_path)
        meta["model_grade_sha256"] = sha256_file(model_grade_path)
    home_pruned = remove_rebuildable_tree(home)
    meta["rebuildable_homes_pruned"] = home_pruned
    if not home_pruned:
        meta["graded"]["result"] = "fail"
        meta["cleanup_error"] = "generated CODEX_HOME could not be removed"
    (run_root / "run-meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return meta


def exception_result(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    model: str,
    grader_model: str,
    exc: Exception,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    run_root.mkdir(parents=True, exist_ok=True)
    trace = run_root / "trace.jsonl"
    final = run_root / "final.txt"
    stderr = run_root / "stderr.log"
    trace.touch()
    final.touch()
    stderr.write_text(traceback.format_exc(), encoding="utf-8")
    assertions = [
        {
            "id": row["id"], "critical": row["critical"],
            "grader": row["grader"], "outcome": "unknown",
            "evidence": f"runner exception: {exc}",
        }
        for row in case["expected"]["assertions"]
    ]
    result = {
        "case": case["id"], "run": run_number, "kind": case["kind"],
        "critical": case["critical"], "model": model, "grader_model": grader_model,
        "runner_exception": str(exc), "activation": "unknown",
        "trace": str(trace), "trace_sha256": sha256_file(trace),
        "final": str(final), "final_sha256": sha256_file(final),
        "stderr": str(stderr), "stderr_sha256": sha256_file(stderr),
        "graded": {
            "activation": "unknown", "result": "fail", "assertions": assertions
        },
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return result


def codex_version(prefix: list[str]) -> str:
    try:
        completed = subprocess.run(
            [*prefix, "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return completed.stdout.strip() or "unknown"


def skill_version(skill_path: Path) -> str:
    _, frontmatter, _ = skill_path.read_text(encoding="utf-8-sig").split("---", 2)
    metadata = yaml_module().safe_load(frontmatter).get("metadata", {})
    return str(metadata.get("version", "unknown"))


def require_current_contract(actual: dict[str, str], expected: dict[str, str]) -> None:
    if actual != expected:
        raise RuntimeError("executed skill snapshot/cases do not match current contract")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = args.repo_root.resolve()
    skill_name = args.skill
    suite = load_suite(repo_root, skill_name, args.case_id)
    artifact_root = (
        args.artifact_root
        or repo_root / "evals" / skill_name / "artifacts" / "full-validation"
    ).resolve()
    baseline_out = (
        args.baseline_out or canonical_baseline_path(repo_root, skill_name)
    ).resolve()
    current_before = current_baseline_digest(repo_root, skill_name)
    artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot, snapshot_hash = prepare_snapshot(
        repo_root,
        skill_name,
        suite["execution"]["adjacent_skills"],
        artifact_root,
    )
    scripts_text = str(repo_root / "skill-writing" / "scripts")
    if scripts_text not in sys.path:
        sys.path.insert(0, scripts_text)
    from baseline_contract import sha256_package

    cases_path = repo_root / "evals" / skill_name / "cases.yaml"
    actual = {
        "skill_md_sha256": sha256_file(snapshot / "skills" / skill_name / "SKILL.md"),
        "package_sha256": sha256_package(snapshot / "skills" / skill_name),
        "cases_sha256": sha256_file(cases_path),
    }
    require_current_contract(actual, current_contract_hashes(repo_root, skill_name))
    target_prefix = codex_command_prefix(args)
    grade_prefix = grader_command_prefix(args)
    grader_model = args.grader_model or args.model
    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {
            pool.submit(
                run_one,
                target_prefix,
                grade_prefix,
                snapshot,
                artifact_root,
                suite,
                case,
                run_number,
                args.timeout,
                args.model,
                grader_model,
                args.codex_profile_file,
            ): (case, run_number)
            for case in suite["cases"]
            for run_number in range(1, args.runs + 1)
        }
        for future in concurrent.futures.as_completed(futures):
            case, run_number = futures[future]
            try:
                results.append(future.result())
            except Exception as exc:
                results.append(
                    exception_result(
                        case, run_number, artifact_root, args.model, grader_model, exc
                    )
                )
    report_cases = []
    for case in suite["cases"]:
        runs = sorted(
            [row for row in results if row["case"] == case["id"]],
            key=lambda row: row["run"],
        )
        graded_runs = [row["graded"] for row in runs]
        report_cases.append(
            {
                "id": case["id"], "kind": case["kind"],
                "critical": case["critical"],
                "expected_activation": case["expected"]["activation"],
                "result": case_result(case, graded_runs, expected_runs=args.runs),
                "runs": graded_runs,
            }
        )
    gate = "pass" if all(row["result"] == "pass" for row in report_cases) else "fail"
    report = {
        "schema_version": 1, "suite": suite["suite"], "skill": skill_name,
        "skill_version": skill_version(repo_root / skill_name / "SKILL.md"),
        "date": dt.date.today().isoformat(),
        "snapshot": {
            "path": str(snapshot / "skills" / skill_name),
            "sha256": snapshot_hash,
            **actual,
        },
        "runner": {
            "name": "shared-skill-eval", "version": codex_version(target_prefix),
            "command": format_command(
                [*target_prefix, "exec", "--ephemeral", "--json", "--model", args.model]
            ),
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}", "model": args.model,
            "grader_model": grader_model, "runs_per_case": args.runs,
            "timeout_seconds": args.timeout, "jobs": args.jobs,
            "source_sha256": sha256_file(Path(__file__).resolve()),
            "model_grader_support_sha256": sha256_file(
                repo_root / "skill-writing" / "scripts" / "model_grader_support.py"
            ),
            "runner_support_sha256": sha256_file(
                repo_root / "skill-writing" / "scripts" / "runner_support.py"
            ),
        },
        "cases": report_cases,
        "gate": {
            "status": gate,
            "reason": "all selected cases passed"
            if gate == "pass"
            else "one or more selected cases failed or were unknown",
        },
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=repo_root,
        skill_name=skill_name,
        artifact_root=artifact_root,
        baseline_out=baseline_out,
        scope="targeted" if args.case_id else "full",
        expected_current_sha256=current_before,
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False, indent=2))
    return 0 if gate == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
