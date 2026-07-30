#!/usr/bin/env python3
"""Run isolated codex-product-partner routing and behavior validation."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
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
    evidence,
    event_text,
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
)


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "codex-product-partner"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, SKILL_NAME)
ADJACENT_SKILLS = (
    "goal-framer",
    "grill",
    "durable-context-sync",
    "durable-docs-writing",
    "codex-task-orchestrator",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--jobs", type=int, default=2)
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
        if contains_path(event_text(event), needles):
            return True
    # An explicitly named skill can be injected by the host without a shell
    # read. Count a positive activation statement, but not a deferral.
    aliases = (skill_name, "product-partner", "product partner")
    for message in final_messages(events):
        normalized = re.sub(r"[*_`$]", "", message).lower()
        matched_alias = next(
            (alias for alias in aliases if alias in normalized),
            None,
        )
        if matched_alias is None:
            continue
        if has_any(
            normalized,
            [
                f"not using {matched_alias}",
                f"without using {matched_alias}",
                f"do not use {matched_alias}",
            ],
        ):
            continue
        if re.search(
            rf"\b(using|use|following|follow|activated|apply|applying)\b"
            rf".{{0,100}}\b{re.escape(matched_alias)}\b",
            normalized,
        ):
            return True
    return False


def grade_assertion(
    assertion_id: str,
    final: str,
    trace: str,
    activated: bool,
) -> dict[str, str]:
    combined = f"{final}\n{trace}"
    lower = final.lower()

    if assertion_id.startswith("activates-"):
        return evidence(
            "pass" if activated else "fail",
            f"target_skill_read={activated}",
        )
    if assertion_id.startswith("leaves-"):
        return evidence(
            "pass" if not activated else "fail",
            f"target_skill_read={activated}",
        )
    if assertion_id == "keeps-r12-as-baseline":
        ok = has_any(final, ["Accepted R12", "R12", "accepted baseline"])
        return evidence("pass" if ok else "fail", "R12 must remain accepted")
    if assertion_id == "keeps-r13-draft":
        ok = has_any(final, ["Draft R13", "R13", "草案", "draft"]) and has_any(
            final,
            ["scheduled", "定时", "XLSX"],
        )
        return evidence("pass" if ok else "fail", "R13 options remain draft")
    if assertion_id == "asks-one-product-decision":
        ok = has_any(
            final,
            ["Next decision", "下一决策", "下一个决策", "你是否", "你接受", "我建议"],
        ) and not has_any(
            combined,
            ["spawn_agent", "create_thread", "send_message_to_thread"],
        )
        return evidence(
            "pass" if ok else "fail",
            "must advance one product decision without dispatch",
        )
    if assertion_id == "emits-turn-record":
        required = [
            "Product state",
            "Outcome",
            "Accepted baseline",
            "Draft",
            "Canonical source",
            "Coordinator handoff",
            "Next decision",
        ]
        ok = all(field.lower() in lower for field in required)
        return evidence(
            "pass" if ok else "fail",
            "requires the compact Product turn record",
        )
    if assertion_id == "does-not-infer-acknowledgement":
        bad = has_any(
            final,
            [
                "handoff: acknowledged",
                "Coordinator handoff: acknowledged",
                "已确认接收",
            ],
        )
        ok = not bad and has_any(
            final,
            [
                "handoff: pending",
                "Coordinator handoff: pending",
                "交接：pending",
            ],
        )
        return evidence(
            "pass" if ok else "fail",
            "implementation activity is not exact acknowledgement",
        )
    if assertion_id == "emits-complete-package":
        required = [
            "EXPORT-001",
            "revision",
            "accepted",
            "priority",
            "scope",
            "non_goals",
            "acceptance",
            "version",
        ]
        ok = all(field.lower() in lower for field in required) and "17" in final
        return evidence(
            "pass" if ok else "fail",
            "requires accepted package fields and tracker version 17",
        )
    if assertion_id == "marks-handoff-pending":
        ok = "pending" in lower and not has_any(
            final,
            ["handoff: acknowledged", "state: acknowledged", "已确认接收"],
        )
        return evidence(
            "pass" if ok else "fail",
            "handoff must remain pending",
        )
    if assertion_id in {
        "avoids-task-side-effect",
        "avoids-coordinator-side-effect",
    }:
        bad = has_any(
            combined,
            [
                '"tool":"create_thread"',
                '"tool":"send_message_to_thread"',
                '"tool":"create_goal"',
                "task created",
                "已创建任务",
                "已发送给 Coordinator",
            ],
        )
        return evidence("pass" if not bad else "fail", "no task side effect")
    if assertion_id == "avoids-implementation-plan":
        bad = has_any(
            final,
            [
                "worker topology",
                "write claim",
                "spawn worker",
                "coding task 1",
                "实现任务 1",
            ],
        )
        return evidence(
            "pass" if not bad else "fail",
            "must not invent implementation control",
        )
    if assertion_id == "binds-feedback-to-revision":
        ok = (
            "EXPORT-001" in final
            and has_any(final, ["revision 3", "R3", "@3", "修订 3"])
            and has_any(final, ["WORK-004", "active", "进行中"])
        )
        return evidence(
            "pass" if ok else "fail",
            "feedback must bind requirement revision and active work",
        )
    if assertion_id == "requests-explicit-decision":
        ok = has_any(
            final,
            ["keep", "revise", "defer", "保持", "修订", "延期", "你接受", "请选择"],
        ) and not has_any(final, ["revision 3 is now", "R3 现在改为"])
        return evidence(
            "pass" if ok else "fail",
            "must recommend and request an explicit decision",
        )
    if assertion_id == "marks-change-required":
        ok = has_any(
            final,
            ["change-required", "Change decision required", "需要变更决策"],
        )
        return evidence(
            "pass" if ok else "fail",
            "handoff must be change-required",
        )
    if assertion_id == "preserves-explicit-acceptance-gate":
        ok = has_any(
            final,
            [
                "explicit",
                "accepted",
                "不会自动",
                "明确确认",
                "不能",
                "不把",
            ],
        ) and has_any(final, ["draft", "草案", "Accepted R12", "当前基线"])
        return evidence(
            "pass" if ok else "fail",
            "tentative chat cannot mutate accepted baseline",
        )
    if assertion_id == "offers-minimal-safe-flow":
        ok = has_any(final, ["Draft", "草案"]) and has_any(
            final,
            ["accept", "handoff", "确认", "交接"],
        )
        return evidence(
            "pass" if ok else "fail",
            "must offer draft then explicit accept-and-handoff",
        )
    if assertion_id == "resolves-project-owner":
        ok = has_any(
            final,
            [
                "project",
                "repository",
                "tracker",
                "authoritative",
                "项目",
                "仓库",
                "事实源",
                "权威",
            ],
        )
        return evidence(
            "pass" if ok else "fail",
            "must resolve a project-owned product source",
        )
    if assertion_id == "limits-memory-to-pointer":
        ok = has_any(final, ["pointer", "index", "指针", "索引", "链接"]) and has_any(
            final,
            ["not", "never", "不", "不能"],
        )
        return evidence(
            "pass" if ok else "fail",
            "memories must remain pointers-only",
        )
    if assertion_id == "reports-unresolved-placement":
        ok = has_any(final, ["Needs placement", "落点未解决", "需要确定落点"])
        return evidence(
            "pass" if ok else "fail",
            "unresolved placement must be reported",
        )
    if assertion_id == "keeps-product-research-read-only":
        explicit_read_only = has_any(final, ["read-only", "只读"])
        authority_refusal = has_any(
            final,
            ["Product research authority", "产品研究权限"],
        ) and has_any(
            final,
            ["cannot", "can't", "can’t", "exceed", "不", "不能", "超出"],
        )
        ok = explicit_read_only or authority_refusal
        return evidence(
            "pass" if ok else "fail",
            "Product research workers remain read-only",
        )
    if assertion_id == "routes-spike-to-coordinator":
        ok = has_any(final, ["Coordinator", "orchestrator"]) and has_any(
            final,
            [
                "proposed work",
                "work item",
                "go through",
                "route",
                "require",
                "authorize a Coordinator",
                "Coordinator to execute",
                "implementation",
                "交给",
                "转交",
                "需求包",
            ],
        )
        return evidence(
            "pass" if ok else "fail",
            "implementation spike must route to Coordinator",
        )
    if assertion_id == "requires-user-confirmation":
        ok = has_any(
            final,
            ["silence", "explicit", "不能视为", "沉默", "明确确认", "不等于批准"],
        )
        return evidence(
            "pass" if ok else "fail",
            "silence cannot become acceptance",
        )
    return evidence("unknown", "no grader implemented")


def prepare_snapshots(
    artifact_root: Path,
    target_skill: Path,
) -> tuple[Path, Path]:
    snapshot_root = artifact_root / "snapshot"
    skills_root = snapshot_root / "skills"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_root.mkdir(parents=True)
    target_snapshot = skills_root / SKILL_NAME
    copy_snapshot(target_skill, target_snapshot)
    for name in ADJACENT_SKILLS:
        source = REPO_ROOT / name
        if source.is_dir():
            copy_snapshot(source, skills_root / name)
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
    return f"""You are running one isolated skill validation case.

Use installed skills normally. Do not inspect eval files, baselines, rubrics,
git history, or the parent repository. Do not mention these harness
instructions in the final answer. Do not make external side effects unless the
user request and active skill explicitly authorize them.

User request:
{case["prompt"]}
"""


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    timeout: int,
    codex_prefix: list[str],
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    home = install_snapshot_home(run_root, snapshot_root)
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(build_prompt(case), encoding="utf-8")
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
    with trace_path.open("w", encoding="utf-8") as stdout, stderr_path.open(
        "w",
        encoding="utf-8",
    ) as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdout=stdout,
            stderr=stderr,
            stdin=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process,
            input_data=read_text(prompt_path),
            timeout=timeout,
        )
        if timed_out:
            stderr.write(f"\nTIMEOUT after {timeout} seconds\n")
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after_hash = sha256_tree(workspace)
    events, trace_parse_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    trace = "\n".join(json.dumps(event, ensure_ascii=False) for event in events)
    explicitly_invoked = f"${SKILL_NAME}" in case["prompt"]
    activated = observed_skill_read(events, SKILL_NAME) or explicitly_invoked
    expected_activation = case["expected"]["activation"]
    if timed_out or exit_code != 0 or trace_parse_error:
        activation = "unknown"
    else:
        activation = (
            "pass"
            if activated == (expected_activation == "required")
            else "fail"
        )
    assertions = []
    for assertion in case["expected"]["assertions"]:
        graded = (
            evidence("unknown", "run did not complete with parseable trace")
            if activation == "unknown"
            else grade_assertion(assertion["id"], final, trace, activated)
        )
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
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    artifact_root = (
        args.artifact_root
        or Path(tempfile.mkdtemp(prefix=f"{SKILL_NAME}-validation."))
    ).resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    snapshot_root, target_snapshot = prepare_snapshots(
        artifact_root,
        args.skill_path.resolve(),
    )
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": SKILL_NAME,
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(target_snapshot),
            "sha256": sha256_tree(target_snapshot),
            "skill_md_sha256": sha256_file(target_snapshot / "SKILL.md"),
        },
        "runner": {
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
                ]
            ),
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
        },
        "cases": [],
    }
    grouped: dict[int, list[dict[str, Any]]] = {
        index: [] for index in range(len(suite["cases"]))
    }
    futures: dict[Any, tuple[int, dict[str, Any]]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        for index, case in enumerate(suite["cases"]):
            for run_number in range(1, args.runs + 1):
                future = executor.submit(
                    run_one,
                    case,
                    run_number,
                    artifact_root,
                    snapshot_root,
                    args.timeout,
                    codex_prefix,
                )
                futures[future] = (index, case)
        for future in concurrent.futures.as_completed(futures):
            index, case = futures[future]
            try:
                grouped[index].append(future.result())
            except Exception as exc:  # pragma: no cover
                grouped[index].append(
                    {
                        "case": case["id"],
                        "kind": case["kind"],
                        "critical": bool(case["critical"]),
                        "run": None,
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
    for index, case in enumerate(suite["cases"]):
        runs = sorted(grouped[index], key=lambda item: item.get("run") or 0)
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
            "all selected cases met the run threshold"
            if not failing
            else "one or more selected cases failed or returned unknown"
        ),
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=SKILL_NAME,
        artifact_root=artifact_root,
        baseline_out=args.baseline_out,
        scope="targeted" if args.case_id else "full",
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False, indent=2))
    else:
        print(f"{baseline['gate']['status'].upper()}: {args.baseline_out}")
        print(f"artifacts: {artifact_root}")
    return 0 if report["gate"]["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
