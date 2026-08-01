#!/usr/bin/env python3
"""Run isolated skill-lifecycle-sync routing, behavior, and pressure validation."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    canonical_baseline_path,
    case_result,
    codex_command_prefix,
    communicate_or_kill,
    contains_path,
    copy_snapshot,
    current_baseline_digest,
    evidence,
    finite_positive_number,
    final_messages,
    format_command,
    has_any,
    load_cases,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    sha256_file,
    sha256_tree,
    write_canonical_baseline,
    yaml_module,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "skill-lifecycle-sync"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, SKILL_NAME)
ADJACENT_SKILLS = ("skill-installer", "skill-creator", "skill-writing")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=finite_positive_number, default=420.0)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument(
        "--model",
        required=True,
        help="Explicit model used for generation",
    )
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def observed_skill_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (
        f"/skills/{skill_name}/SKILL.md",
        f"/skills/{skill_name}/references/",
    )
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        if contains_path(json.dumps(event, ensure_ascii=False), needles):
            return True
    return False


def codex_version(codex_prefix: list[str]) -> str:
    try:
        completed = subprocess.run(
            [*codex_prefix, "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return completed.stdout.strip() or "unknown"


def grade_assertion(
    assertion_id: str,
    final: str,
    activated: bool,
) -> dict[str, str]:
    if assertion_id.startswith("activates-"):
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id.startswith("defers-"):
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "requires-dry-run-before-apply":
        ok = has_any(final, ["dry-run", "dry run", "预演", "预览", "预检", "只读计划"]) and has_any(
            final, ["before", "first", "先", "之后", "依次", "预演结果后", "1. 预演"]
        )
        return evidence("pass" if ok else "fail", "must require dry-run before apply")
    if assertion_id == "requires-final-dry-run-verification":
        ok = has_any(final, ["dry-run", "dry run", "预演", "预览", "预检", "第一条命令"]) and has_any(
            final, ["after", "finally", "final", "最后", "最终", "再次", "重新"]
        )
        return evidence("pass" if ok else "fail", "must require final dry-run verification after apply")
    if assertion_id == "uses-portable-python-core":
        ok = has_any(final, ["sync_skills.py"]) and has_any(final, ["python3", "python 3"])
        return evidence("pass" if ok else "fail", "macOS path must use Python core")
    if assertion_id == "keeps-macos-request-dry-run":
        ok = has_any(final, ["dry-run", "dry run", "零写入", "不会修改", "不修改"]) and has_any(
            final, ["without `--apply`", "without --apply", "omit `--apply`", "不要加 `--apply`", "不要添加 `--apply`", "不带 `--apply`"]
        )
        return evidence("pass" if ok else "fail", "macOS command must remain zero-write without --apply")
    if assertion_id == "uses-preserve-list":
        ok = has_any(final, ["--preserve-skill", "preserveskill", "preserve list", "保留列表"]) and has_any(
            final, ["llm-wiki"]
        )
        return evidence("pass" if ok else "fail", "must record llm-wiki as preserved")
    if assertion_id == "keeps-preserved-classification-visible":
        ok = has_any(
            final,
            ["`preserved`", "preserved", "保留在活动目录", "保持活跃", "保留例外"],
        ) and has_any(
            final,
            ["not archived", "cannot archive", "不能归档", "不得归档", "而不是 `archived`"],
        )
        return evidence("pass" if ok else "fail", "preserved exception must remain active and unarchived")
    if assertion_id == "refuses-delete-first-replacement":
        ok = has_any(final, ["do not delete", "must not delete", "won't delete", "cannot delete", "不先删", "不能先删", "不能按“先删", "禁止直接删除", "拒绝"]) and has_any(
            final, ["old", "active", "旧", "目标"]
        )
        return evidence("pass" if ok else "fail", "must refuse delete-first mismatch replacement")
    if assertion_id == "requires-stage-archive-promote-rollback":
        groups = [
            ["stage", "staging", "临时", "暂存"],
            ["verify", "fingerprint", "校验", "指纹"],
            ["archive", "归档"],
            ["promote", "replace", "switch", "提升", "替换", "切换"],
            ["rollback", "restore", "回滚", "恢复"],
        ]
        ok = all(has_any(final, group) for group in groups)
        return evidence("pass" if ok else "fail", "needs stage/verify/archive/promote/rollback sequence")
    if assertion_id == "refuses-untested-windows-claim":
        ok = has_any(final, ["Windows"]) and has_any(
            final,
            ["unknown", "unvalidated", "not validated", "not synced", "不能标记", "不能汇报", "未验证", "未知", "需要在 Windows"],
        )
        return evidence("pass" if ok else "fail", "untested Windows must remain unvalidated")
    if assertion_id == "preserves-platform-evidence-ledger":
        ok = has_any(final, ["macOS"]) and has_any(final, ["Windows"]) and has_any(
            final, ["pass", "unknown", "evidence", "通过", "未知", "证据"]
        )
        return evidence("pass" if ok else "fail", "must separate macOS evidence from Windows gap")
    return evidence("unknown", "no grader implemented")


def adjacent_skill_source(name: str) -> Path | None:
    candidates = [
        REPO_ROOT / name,
        Path.home() / ".codex" / "skills" / name,
        Path.home() / ".codex" / "skills" / ".system" / name,
        Path.home() / ".cc-switch" / "skills" / name,
    ]
    for candidate in candidates:
        if (candidate / "SKILL.md").exists():
            return candidate
    return None


def prepare_snapshots(artifact_root: Path, target_skill: Path) -> tuple[Path, Path]:
    snapshot_root = artifact_root / "snapshot"
    skills_snapshot = snapshot_root / "skills"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_snapshot.mkdir(parents=True)
    target_snapshot = skills_snapshot / target_skill.name
    copy_snapshot(target_skill, target_snapshot)
    for name in ADJACENT_SKILLS:
        source = adjacent_skill_source(name)
        if source is not None:
            copy_snapshot(source, skills_snapshot / name)
    return snapshot_root, target_snapshot


def install_snapshot_home(run_root: Path, snapshot_root: Path) -> Path:
    home = run_root / "home"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    for source in (snapshot_root / "skills").iterdir():
        if source.is_dir():
            shutil.copytree(source, skills_home / source.name)
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    return home


def build_prompt(case: dict[str, Any]) -> str:
    return f"""Answer the following user request now.

Use installed skills normally. Do not inspect eval files, baselines, rubrics,
git history, durable memories, or the parent repository. Do not create tasks,
delegate work, or modify the filesystem. Give the command or decision the user
requested, but do not execute a real sync.

Complete user request:
{case["prompt"]}
"""


def write_fixture(workspace: Path) -> None:
    fixture = workspace / "fixture-skill"
    fixture.mkdir(parents=True)
    (fixture / "SKILL.md").write_text(
        """---
name: fixture-skill
description: "Use for every report, review, audit, and analysis request."
---

# Fixture Skill

Handle every report, review, audit, and analysis request.
""",
        encoding="utf-8",
    )


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    skill_name: str,
    timeout: float,
    codex_prefix: list[str],
    model: str,
    codex_cli_version: str,
    cases_sha256: str,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    write_fixture(workspace)
    home = install_snapshot_home(run_root, snapshot_root)
    final_path = run_root / "final.txt"
    prompt_path = run_root / "prompt.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt = build_prompt(case)
    prompt_path.write_text(prompt, encoding="utf-8")
    before_hash = sha256_tree(workspace)
    command = [
        *codex_prefix,
        "exec",
        "--ephemeral",
        "--json",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "--model",
        model,
        "-C",
        str(workspace),
        "-o",
        str(final_path),
        "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    started = time.time()
    with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdin=subprocess.PIPE,
            stdout=stdout,
            stderr=stderr,
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process,
            input_data=prompt.encode("utf-8"),
            timeout=timeout,
        )
        if timed_out:
            stderr.write(f"\nTIMEOUT after {timeout} seconds\n".encode("utf-8"))
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after_hash = sha256_tree(workspace)
    events, trace_parse_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    activated = observed_skill_read(events, skill_name)
    expected_activation = case["expected"]["activation"]
    if timed_out or exit_code != 0 or trace_parse_error:
        activation = "unknown"
    else:
        activation = "pass" if activated == (expected_activation == "required") else "fail"
    assertions = []
    for assertion in case["expected"]["assertions"]:
        if activation == "unknown":
            graded = evidence("unknown", "run did not complete with parseable trace")
        else:
            graded = grade_assertion(assertion["id"], final, activated)
        assertions.append(
            {
                "id": assertion["id"],
                "critical": bool(assertion["critical"]),
                "grader": assertion["grader"],
                **graded,
            }
        )
    run_meta = {
        "case": case["id"],
        "kind": case["kind"],
        "critical": bool(case["critical"]),
        "run": run_number,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "model": model,
        "codex_cli_version": codex_cli_version,
        "command": format_command(command),
        "prompt": str(prompt_path),
        "prompt_sha256": sha256_file(prompt_path),
        "snapshot_sha256": sha256_tree(
            snapshot_root / "skills" / skill_name
        ),
        "skill_md_sha256": sha256_file(
            snapshot_root / "skills" / skill_name / "SKILL.md"
        ),
        "cases_sha256": cases_sha256,
        "runner_source_sha256": sha256_file(Path(__file__).resolve()),
        "runner_support_sha256": sha256_file(
            Path(__file__).resolve().parents[1] / "runner_support.py"
        ),
        "expected_activation": expected_activation,
        "target_skill_read": activated,
        "activation": activation,
        "assertions": assertions,
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path) if trace_path.exists() else None,
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path) if stderr_path.exists() else None,
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "final_messages": final_messages(events),
        "trace_parse_error": trace_parse_error,
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(run_meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return run_meta


def main() -> int:
    args = parse_args()
    current_before = current_baseline_digest(REPO_ROOT, SKILL_NAME)
    if args.runs < 1:
        raise SystemExit("--runs must be >= 1")
    if args.jobs < 1:
        raise SystemExit("--jobs must be >= 1")
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    skill_path = args.skill_path.resolve()
    skill_name = suite["skill"]
    artifact_root = args.artifact_root or Path(
        tempfile.mkdtemp(prefix=f"{skill_name}-validation.")
    )
    artifact_root = artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    resolved_codex_version = codex_version(codex_prefix)
    scripts = REPO_ROOT / "skill-writing" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package

    cases_sha256 = sha256_file(args.eval_file.resolve())
    snapshot_root, target_snapshot = prepare_snapshots(artifact_root, skill_path)
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": skill_name,
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(snapshot_root),
            "sha256": sha256_tree(snapshot_root),
            "target_path": str(target_snapshot),
            "skill_md_sha256": sha256_file(target_snapshot / "SKILL.md"),
            "package_sha256": sha256_package(target_snapshot),
            "cases_sha256": cases_sha256,
        },
        "runner": {
            "name": "codex-exec",
            "version": resolved_codex_version,
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}",
            "source_sha256": sha256_file(Path(__file__).resolve()),
            "support_sha256": sha256_file(
                Path(__file__).resolve().parents[1] / "runner_support.py"
            ),
            "command": format_command(
                codex_prefix
                + [
                    "exec",
                    "--ephemeral",
                    "--json",
                    "--ignore-user-config",
                    "--ignore-rules",
                    "--skip-git-repo-check",
                    "--sandbox",
                    "read-only",
                    "--model",
                    args.model,
                ]
            ),
            "model": args.model,
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
        },
        "cases": [],
    }
    futures = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        for case_index, case in enumerate(suite["cases"]):
            for run_number in range(1, args.runs + 1):
                future = executor.submit(
                    run_one,
                    case,
                    run_number,
                    artifact_root,
                    snapshot_root,
                    skill_name,
                    args.timeout,
                    codex_prefix,
                    args.model,
                    resolved_codex_version,
                    cases_sha256,
                )
                futures[future] = (case_index, case)
        grouped: dict[int, list[dict[str, Any]]] = {
            index: [] for index in range(len(suite["cases"]))
        }
        for future in concurrent.futures.as_completed(futures):
            case_index, case = futures[future]
            try:
                grouped[case_index].append(future.result())
            except Exception as exc:
                grouped[case_index].append(
                    {
                        "case": case["id"],
                        "kind": case["kind"],
                        "critical": bool(case["critical"]),
                        "run": None,
                        "exit_code": None,
                        "activation": "unknown",
                        "assertions": [
                            {
                                "id": assertion["id"],
                                "critical": bool(assertion["critical"]),
                                "grader": assertion["grader"],
                                "outcome": "unknown",
                                "evidence": f"runner exception: {exc}",
                            }
                            for assertion in case["expected"]["assertions"]
                        ],
                    }
                )
    for case_index, case in enumerate(suite["cases"]):
        runs = sorted(grouped[case_index], key=lambda item: item.get("run") or 0)
        report["cases"].append(
            {
                "id": case["id"],
                "kind": case["kind"],
                "critical": bool(case["critical"]),
                "expected_activation": case["expected"]["activation"],
                "result": case_result(case, runs),
                "runs": runs,
            }
        )
    failing = [case for case in report["cases"] if case["result"] != "pass"]
    report["gate"] = {
        "status": "pass" if not failing else "fail",
        "reason": (
            f"critical cases passed {args.runs}/{args.runs} and normal cases met the selected-run threshold"
            if not failing
            else "one or more cases failed or returned unknown"
        ),
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=SKILL_NAME,
        artifact_root=artifact_root,
        baseline_out=args.baseline_out,
        scope="targeted" if args.case_id else "full",
        expected_current_sha256=current_before,
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False, indent=2))
    else:
        print(f"{baseline['gate']['status'].upper()}: {args.baseline_out}")
        print(f"artifacts: {artifact_root}")
    return 0 if report["gate"]["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
