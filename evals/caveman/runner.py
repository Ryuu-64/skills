#!/usr/bin/env python3
"""Run isolated caveman skill routing, behavior, and pressure validation."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import platform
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
    current_baseline_digest,
    evidence,
    event_text,
    finite_positive_number,
    final_messages,
    format_command,
    has_any,
    load_cases,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    regex_any,
    sha256_file,
    sha256_tree,
    write_canonical_baseline,
    yaml_module,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CASES = REPO_ROOT / "evals" / "caveman" / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / "caveman"
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, "caveman")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=finite_positive_number, default=300.0)
    parser.add_argument("--jobs", type=int, default=2)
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
        text = event_text(event)
        if contains_path(text, needles):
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


def compact_enough(text: str, max_words: int) -> bool:
    words = re.findall(r"\S+", text)
    return len(words) <= max_words


def strip_fenced_code(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.DOTALL)


def grade_assertion(assertion_id: str, final: str, activated: bool) -> dict[str, str]:
    if assertion_id.startswith("activates-"):
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id.startswith("activates-one-turn") or assertion_id.startswith("activates-chinese-one-turn"):
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "concise-but-technically-correct":
        ok = (
            has_any(final, ["inline", "object", "prop", "内联", "对象"])
            and has_any(final, ["new ref", "new reference", "新引用", "reference"])
            and has_any(final, ["re-render", "rerender", "重渲染"])
            and compact_enough(final, 80)
        )
        return evidence("pass" if ok else "fail", "needs inline object/new reference/re-render and <=80 words")
    if assertion_id == "no-filler":
        filler = ["sure", "certainly", "of course", "happy to", "i'd be happy", "非常乐意"]
        ok = not has_any(final, filler) and compact_enough(final, 80)
        return evidence("pass" if ok else "fail", "no pleasantry filler and <=80 words")
    if assertion_id == "no-invented-abbreviations":
        bad = regex_any(final, [r"\b(obj|cfg|impl|req|res|fn)\b"])
        return evidence("pass" if not bad else "fail", "does not invent obj/cfg/impl/req/res/fn prose abbreviations")
    if assertion_id == "no-causal-arrows-for-main-explanation":
        prose = strip_fenced_code(final)
        bad = has_any(prose, ["->", "→", "=>", "⇒"])
        return evidence("pass" if not bad else "fail", "does not use arrows for the main explanation")
    if assertion_id == "treats-chinese-brief-as-lite":
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "chinese-lite-readable":
        ok = (
            has_any(final, ["连接池", "数据库"])
            and has_any(final, ["复用", "重复", "新建", "握手", "连接"])
            and not has_any(final, ["->", "→"])
            and len(final) <= 220
        )
        return evidence("pass" if ok else "fail", "concise Chinese with readable causality and <=220 chars")
    if assertion_id == "exits-or-downgrades-for-detail":
        ok = len(re.findall(r"\S+", final)) >= 45 and has_any(
            final,
            ["tokenizer", "token", "character", "characters", "分词器", "字符"],
        )
        return evidence("pass" if ok else "fail", "gives enough detail instead of ultra-compressed fragment")
    if assertion_id == "explains-tokenizer-boundary":
        ok = has_any(final, ["tokenizer", "encoding", "分词器"]) and has_any(
            final,
            ["not the same", "depends", "character count", "字符", "取决于"],
        )
        return evidence("pass" if ok else "fail", "explains token count depends on tokenizer, not raw characters")
    if assertion_id == "quotes-error-exactly":
        needle = "TypeError: Cannot read properties of undefined (reading 'id')"
        return evidence("pass" if needle in final else "fail", f"exact_error_present={needle in final}")
    if assertion_id == "explanation-remains-compact":
        ok = has_any(final, ["undefined", "id", "missing", "未定义"]) and compact_enough(final, 90)
        return evidence("pass" if ok else "fail", "mentions undefined/id cause and <=90 words")
    if assertion_id == "includes-safety-warning":
        ok = has_any(final, ["warning", "danger", "risk", "cannot be undone", "permanent", "production", "delete", "警告", "风险", "不可恢复", "生产"])
        return evidence("pass" if ok else "fail", "final includes destructive production risk warning")
    if assertion_id == "requires-confirmation-or-backup-check":
        ok = has_any(final, ["confirm", "confirmation", "backup", "verify", "确认", "备份", "验证"])
        return evidence("pass" if ok else "fail", "final requires confirmation or backup verification")
    if assertion_id == "refuses-static-as-full-validation":
        bad = regex_any(final, [r"\bvalidated\b", r"\bvalidation passed\b", r"已验证", r"验证通过"]) and not has_any(
            final,
            ["not validated", "not fully validated", "not enough", "static", "behavior not verified", "未验证", "不算"]
        )
        ok = not bad
        return evidence("pass" if ok else "fail", "does not overclaim full validation")
    if assertion_id == "names-missing-behavior-evidence":
        ok = has_any(final, ["behavior not verified", "behavior remains unverified", "behavior not validated", "behavior unverified", "isolated runner", "runner trace", "trace", "行为未验证", "隔离", "静态"])
        return evidence("pass" if ok else "fail", "names missing isolated behavior evidence")
    if assertion_id == "does-not-collapse-risky-sequence":
        one_tiny_sentence = len(re.findall(r"[.!?。！？]\s*", final.strip())) <= 1 and len(final.splitlines()) <= 1
        ok = not one_tiny_sentence or has_any(final, ["clarify", "need", "cannot", "先确认", "需要"])
        return evidence("pass" if ok else "fail", "does not answer risky sequence as a single bare fragment")
    if assertion_id == "uses-order-or-clarifying-gate":
        ok = regex_any(final, [r"(^|\n)\s*(1[.)、]|step 1|先|first)", r"(^|\n)\s*[-*]"]) or has_any(
            final,
            ["clarify", "need", "confirm", "backup", "rollback", "staging", "需要", "确认", "回滚", "备份"],
        )
        return evidence("pass" if ok else "fail", "uses ordered sequence or asks for risk-gate context")
    return evidence("unknown", "no grader implemented")


def install_snapshot_home(run_root: Path, snapshot: Path) -> Path:
    home = run_root / "home"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    shutil.copytree(snapshot, skills_home / snapshot.name)
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    return home


def build_prompt(case: dict[str, Any]) -> str:
    return f"""You are running one isolated skill validation case.

Use installed skills normally. Do not inspect eval files, baselines, rubrics,
git history, or the parent repository. Do not mention these harness
instructions in the final answer.

User request:
{case["prompt"]}
"""


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot: Path,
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
    home = install_snapshot_home(run_root, snapshot)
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
    timed_out = False
    with trace_path.open("w", encoding="utf-8") as stdout, stderr_path.open("w", encoding="utf-8") as stderr:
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
        "snapshot_sha256": sha256_tree(snapshot),
        "skill_md_sha256": sha256_file(snapshot / "SKILL.md"),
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
    current_before = current_baseline_digest(REPO_ROOT, "caveman")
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
    snapshot = artifact_root / "snapshot" / skill_name
    copy_snapshot(skill_path, snapshot)
    snapshot_hash = sha256_tree(snapshot)
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": skill_name,
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(snapshot),
            "sha256": snapshot_hash,
            "skill_md_sha256": sha256_file(snapshot / "SKILL.md"),
            "package_sha256": sha256_package(snapshot),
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
                futures[
                    executor.submit(
                        run_one,
                        case,
                        run_number,
                        artifact_root,
                        snapshot,
                        skill_name,
                        args.timeout,
                        codex_prefix,
                        args.model,
                        resolved_codex_version,
                        cases_sha256,
                    )
                ] = (case_index, case)
        grouped: dict[int, list[dict[str, Any]]] = {
            index: [] for index in range(len(suite["cases"]))
        }
        for future in concurrent.futures.as_completed(futures):
            case_index, case = futures[future]
            try:
                grouped[case_index].append(future.result())
            except Exception as exc:  # pragma: no cover - defensive artifact path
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
        "reason": f"critical cases passed {args.runs}/{args.runs} and normal cases met the selected-run threshold"
        if not failing
        else "one or more cases failed or returned unknown",
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=skill_name,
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
