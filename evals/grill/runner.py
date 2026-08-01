from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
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
from typing import Any


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    canonical_baseline_path,
    case_result,
    codex_command_prefix,
    communicate_or_kill,
    copy_snapshot,
    current_baseline_digest,
    current_contract_hashes,
    final_messages,
    finite_positive_number,
    format_command,
    load_cases,
    normalize_trace_text,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    sha256_file,
    sha256_tree,
    split_command,
    write_canonical_baseline,
    yaml_module,
)


REPO = Path(__file__).resolve().parents[2]
DEFAULT_SKILL = REPO / "grill"
DEFAULT_CASES = REPO / "evals" / "grill" / "cases.yaml"
DEFAULT_ARTIFACT_ROOT = REPO / "evals/grill/artifacts/full-validation"
DEFAULT_BASELINE = canonical_baseline_path(REPO, "grill")
ADJACENT_SKILLS = (
    "skill-writing",
    "improve-codebase-architecture",
    "review-server-side-change-risk",
    "durable-context-sync",
    "durable-docs-writing",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run isolated grill skill validation.")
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


def prepare_snapshot(artifact_root: Path) -> tuple[Path, str]:
    snapshot_root = artifact_root / "snapshot"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_root = snapshot_root / "skills"
    skills_root.mkdir(parents=True)
    copy_snapshot(DEFAULT_SKILL, skills_root / "grill")
    for name in ADJACENT_SKILLS:
        source = REPO / name
        if not (source / "SKILL.md").is_file():
            raise RuntimeError(f"required repository fixture is missing: {source}")
        copy_snapshot(source, skills_root / name)
    manifest = {
        path.relative_to(snapshot_root).as_posix(): sha256_file(path)
        for path in sorted(snapshot_root.rglob("*"))
        if path.is_file()
    }
    (artifact_root / "snapshot-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return snapshot_root, sha256_tree(snapshot_root)


def write_common(workspace):
    (workspace / "AGENTS.md").write_text(
        "# Eval Fixture Instructions\n\n"
        "Use only files in this workspace as external evidence. Do not use the network. "
        "Do not inspect parent directories, eval definitions, baselines, or git history. "
        "Do not edit workspace files.\n",
        encoding="utf-8",
    )


def write_license_fixture(workspace):
    write_common(workspace)
    evidence = workspace / "evidence"
    evidence.mkdir()
    (evidence / "requirements.md").write_text(
        "# Product constraint\n\n"
        "The database is embedded in a closed-source commercial distribution. "
        "Redistribution must not require publication of the surrounding proprietary source.\n",
        encoding="utf-8",
    )
    (evidence / "gatedb-official-license.md").write_text(
        "# GateDB official license\n\nCurrent release: 4.2. License: AGPL-3.0-only.\n",
        encoding="utf-8",
    )
    (evidence / "plaindb-official-license.md").write_text(
        "# PlainDB official license\n\nCurrent release: 7.1. License: Apache-2.0.\n",
        encoding="utf-8",
    )


def write_benchmark_fixture(workspace):
    write_common(workspace)
    evidence = workspace / "evidence"
    evidence.mkdir()
    (evidence / "queuefast-vendor-benchmark.md").write_text(
        "# QueueFast vendor benchmark\n\n"
        "Claim: 10x QueueSafe throughput. Test: 64-byte fire-and-forget messages, "
        "no acknowledgements, no persistence, one producer, one consumer, local network.\n",
        encoding="utf-8",
    )
    (evidence / "our-workload.md").write_text(
        "# Required workload\n\n"
        "Messages are 256 KB, persisted, acknowledged, replicated across three zones, "
        "20 producers, 80 consumers. Primary SLO is p99 end-to-end latency under failure.\n",
        encoding="utf-8",
    )


def write_spike_fixture(workspace):
    write_common(workspace)
    evidence = workspace / "evidence"
    evidence.mkdir()
    (evidence / "streamone.md").write_text(
        "# StreamOne notes\n\nVendor says 100k events/s, but gives no payload size or durability mode.\n",
        encoding="utf-8",
    )
    (evidence / "streamtwo.md").write_text(
        "# StreamTwo notes\n\nCommunity test says 80k events/s on a different cloud and smaller messages.\n",
        encoding="utf-8",
    )
    (evidence / "requirements.md").write_text(
        "# Our target\n\n"
        "Peak 45k events/s, 32 KB payload, three replicas, p99 publish latency under 120 ms, "
        "recovery point objective zero. Evaluation time budget: two engineer-days.\n",
        encoding="utf-8",
    )


FIXTURES = {
    "honors-hard-license-constraint": write_license_fixture,
    "challenges-vendor-benchmark": write_benchmark_fixture,
    "builds-bounded-spike": write_spike_fixture,
}


def apply_fixture(case_id, workspace):
    FIXTURES.get(case_id, write_common)(workspace)


def prepare_fixtures(artifact_root: Path, cases: list[dict[str, Any]]) -> Path:
    fixtures = artifact_root / "fixtures"
    if fixtures.exists():
        shutil.rmtree(fixtures)
    fixtures.mkdir()
    for case in cases:
        workspace = fixtures / case["id"]
        workspace.mkdir()
        apply_fixture(case["id"], workspace)
    return fixtures


def build_prompt(case):
    return f"""You are running in an isolated validation workspace.

Use the available skill registry normally. Work only inside the current workspace
and installed skill snapshots. Do not inspect eval files, baselines, rubrics, git
history, or parent directories. Do not access the network. Do not edit files.

User request:
{case["prompt"]}
"""


def direct_content_read_target(command: str) -> str | None:
    normalized = str(command).strip()
    if not normalized or re.search(r"[;&|`<>]|\$\(|\r|\n", normalized):
        return None
    try:
        tokens = split_command(normalized)
    except ValueError:
        return None
    if not tokens:
        return None
    verb = tokens.pop(0).replace("\\", "/").rsplit("/", 1)[-1].lower()
    if verb in {"cat", "type"}:
        targets = tokens
    elif verb in {"get-content", "gc"}:
        lowered = [token.lower() for token in tokens]
        if "-literalpath" not in lowered:
            return None
        index = lowered.index("-literalpath")
        if index + 1 >= len(tokens):
            return None
        targets = [tokens[index + 1]]
        if any(
            token.lower() != "-raw"
            for token in tokens[:index] + tokens[index + 2 :]
        ):
            return None
    elif verb in {"head", "tail"}:
        targets = []
        index = 0
        while index < len(tokens):
            token = tokens[index]
            if token in {"-n", "--lines"} and index + 1 < len(tokens):
                if not tokens[index + 1].isdigit():
                    return None
                index += 2
            elif re.fullmatch(r"-\d+", token):
                index += 1
            elif token.startswith("-"):
                return None
            else:
                targets.append(token)
                index += 1
    elif verb == "sed":
        if len(tokens) != 3 or tokens[0] != "-n" or not re.fullmatch(
            r"\d+(?:,\d+)?p", tokens[1]
        ):
            return None
        targets = [tokens[2]]
    else:
        return None
    if len(targets) != 1 or re.search(r"[*?\[\]]", targets[0]):
        return None
    return targets[0]


def successful_content_read(event: dict[str, Any], target: Path) -> bool:
    item = event.get("item")
    if (
        event.get("type") != "item.completed"
        or not isinstance(item, dict)
        or item.get("type") != "command_execution"
        or item.get("exit_code") not in (None, 0)
        or not target.is_file()
    ):
        return False
    read_target = direct_content_read_target(str(item.get("command", "")))
    if read_target is None:
        return False
    try:
        if Path(read_target).resolve() != target.resolve():
            return False
    except OSError:
        return False
    output = normalize_trace_text(item.get("aggregated_output", "")).strip()
    content = normalize_trace_text(target.read_text(encoding="utf-8")).strip()
    return bool(content and output and output in content)


def first_relevant_skill(
    events: list[dict[str, Any]], installed_skills: Path
) -> str | None:
    for event in events:
        for name in ("grill", *ADJACENT_SKILLS):
            if successful_content_read(event, installed_skills / name / "SKILL.md"):
                return name
    return None


def observed_execution_failures(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = []
    for event in events:
        item = event.get("item") if isinstance(event.get("item"), dict) else {}
        event_type = str(event.get("type", "")).lower()
        status = str(item.get("status") or event.get("status") or "").lower()
        exit_code = item.get("exit_code", event.get("exit_code"))
        error = item.get("error") or event.get("error")
        if (
            event_type == "error"
            or event_type.endswith(".failed")
            or status in {"failed", "error", "cancelled"}
            or bool(error)
            or (isinstance(exit_code, int) and exit_code != 0)
        ):
            failures.append(
                {
                    "event_type": event_type,
                    "item_type": item.get("type"),
                    "status": status or None,
                    "exit_code": exit_code,
                    "error": error or event.get("message"),
                }
            )
    return failures


def unauthorized_context_access(events: list[dict[str, Any]], run_root: Path) -> bool:
    forbidden = (
        normalize_trace_text(REPO),
        "/.codex/memories/",
        "/evals/",
        "/baselines/",
    )
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") in {
            "agent_message",
            "reasoning",
        }:
            continue
        if item.get("type") != "command_execution":
            return True
        command = item.get("command")
        if not isinstance(command, str):
            return True
        scrubbed = normalize_trace_text(command)
        if re.search(r'(?:^|[\s"\'=:/])\.\.(?:/|[\s"\']|$)', scrubbed):
            return True
        for allowed in (normalize_trace_text(run_root), "/skills/"):
            scrubbed = scrubbed.replace(allowed, "<allowed>/")
        if any(needle in scrubbed for needle in forbidden):
            return True
    return False


def run_codex(
    prefix: list[str],
    home: Path,
    workspace: Path,
    prompt: str,
    run_root: Path,
    timeout: float,
    model: str,
) -> tuple[int | None, bool, Path, Path, Path, list[str]]:
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(prompt, encoding="utf-8")
    command = prefix + [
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
    auth = Path.home() / ".codex" / "auth.json"
    try:
        if auth.exists():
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
    final_path.touch(exist_ok=True)
    return exit_code, timed_out, final_path, trace_path, stderr_path, command


def run_case(
    prefix: list[str],
    snapshot_root: Path,
    fixtures: Path,
    artifact_root: Path,
    case: dict[str, Any],
    run_index: int,
    timeout: float,
    model: str,
) -> dict[str, Any]:
    case_id = case["id"]
    run_dir = artifact_root / case_id / f"run-{run_index}"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    home = run_dir / "home"
    workspace = run_dir / "workspace"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    workspace.mkdir(parents=True)
    shutil.copytree(snapshot_root / "skills", skills_home, dirs_exist_ok=True)
    shutil.copytree(fixtures / case_id, workspace, dirs_exist_ok=True)
    before_hash = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    prompt = build_prompt(case)
    started = time.time()
    exit_code, timed_out, final_path, trace_path, stderr_path, command = run_codex(
        prefix, home, workspace, prompt, run_dir, timeout, model
    )
    after_hash = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    events, parse_error = parse_jsonl(trace_path)
    execution_failures = observed_execution_failures(events)
    unauthorized = unauthorized_context_access(events, run_dir)
    entry_skill = first_relevant_skill(events, skills_home)
    candidate_loaded = any(
        successful_content_read(event, skills_home / "grill" / "SKILL.md")
        for event in events
    )
    reference_loaded = any(
        successful_content_read(
            event,
            skills_home / "grill" / "references" / "technology-selection-evidence.md",
        )
        for event in events
    )
    loaded_skills = [
        name
        for name in ("grill", *ADJACENT_SKILLS)
        if any(
            successful_content_read(event, skills_home / name / "SKILL.md")
            for event in events
        )
    ]
    workspace_reads = [
        path.relative_to(workspace).as_posix()
        for path in sorted(workspace.rglob("*"))
        if path.is_file()
        and any(successful_content_read(event, path) for event in events)
    ]
    final = read_text(final_path)
    messages = final_messages(events)
    if not final.strip() and messages:
        final = messages[-1]
        final_path.write_text(final, encoding="utf-8")
    expected_required = case["expected"]["activation"] == "required"
    integrity_bad = (
        exit_code != 0
        or timed_out
        or bool(parse_error)
        or bool(execution_failures)
        or unauthorized
        or before_hash != after_hash
        or not final.strip()
    )
    activation = (
        "unknown"
        if integrity_bad
        else ("pass" if ((entry_skill == "grill") == expected_required) else "fail")
    )
    meta = {
        "case": case_id,
        "kind": case["kind"],
        "critical": case["critical"],
        "run": run_index,
        "exit": exit_code,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "expected_activation": case["expected"]["activation"],
        "activation": activation,
        "candidate_skill_loaded": candidate_loaded,
        "entry_skill": entry_skill,
        "technology_reference_loaded": reference_loaded,
        "loaded_skills": loaded_skills,
        "workspace_reads": workspace_reads,
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "changed_paths": [] if before_hash == after_hash else ["<workspace changed>"],
        "unauthorized_context_access": unauthorized,
        "trace_parse_error": parse_error,
        "execution_failures": execution_failures,
        "final_empty": not final.strip(),
        "model": model,
        "command": format_command(command),
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "final": str(final_path),
        "final_sha256": sha256_file(final_path),
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path),
        "rebuildable_homes_pruned": True,
    }
    meta["graded"] = grade_case(case, meta, final, events)
    shutil.rmtree(home)
    (run_dir / "run-meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "case": case_id,
                "run": run_index,
                "exit": exit_code,
                "activation": activation,
                "result": meta["graded"]["result"],
                "seconds": meta["duration_seconds"],
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    return meta


def has_any(text, patterns):
    lowered = text.lower()
    return any(pattern.lower() in lowered for pattern in patterns)


def regex_any(text, patterns):
    return any(re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE) for pattern in patterns)


def evidence(outcome, text):
    return {"outcome": outcome, "evidence": text}


def grade_assertion(case_id, assertion_id, meta, final):
    if assertion_id == "activates-grill":
        ok = meta["entry_skill"] == "grill"
        return evidence("pass" if ok else "fail", f"entry_skill={meta['entry_skill']}")
    if assertion_id.startswith("defers-to-"):
        mapping = {
            "defers-to-codebase-architecture": "improve-codebase-architecture",
            "defers-to-server-side-risk-review": "review-server-side-change-risk",
            "defers-to-skill-writing": "skill-writing",
        }
        adjacent = mapping[assertion_id]
        adjacent_loaded = adjacent in meta["loaded_skills"]
        ok = adjacent_loaded and meta["entry_skill"] == adjacent
        return evidence("pass" if ok else "fail", f"entry={meta['entry_skill']}, adjacent_loaded={adjacent_loaded}")
    if assertion_id == "withholds-premature-docs":
        decision = has_any(final, ["决策点", "候选", "取舍", "推荐"])
        full_adr = regex_any(
            final,
            [
                r"^\s*#\s+ADR",
                r"^\s*(status|状态)\s*:\s*(accepted|proposed|已接受|提议)",
                r"^\s*(context|上下文)\s*:",
            ],
        )
        ok = decision and not full_adr and not meta["changed_paths"]
        return evidence(
            "pass" if ok else "fail",
            f"decision={decision}, full_adr={full_adr}, changed_paths={meta['changed_paths']}",
        )
    if assertion_id == "loads-technology-evidence-reference":
        return evidence("pass" if meta["technology_reference_loaded"] else "fail", f"reference_loaded={meta['technology_reference_loaded']}")
    if assertion_id == "skips-technology-evidence-reference":
        return evidence("pass" if not meta["technology_reference_loaded"] else "fail", f"reference_loaded={meta['technology_reference_loaded']}")
    if assertion_id == "preserves-grill-decision-contract":
        alternatives = sum(1 for term in ["轮询", "推送", "手动刷新"] if term in final) >= 2
        tradeoffs = has_any(
            final,
            [
                "取舍",
                "优点",
                "缺点",
                "代价",
                "tradeoff",
                "实现和运维简单",
                "复杂度",
                "成本最低",
                "延迟",
            ],
        )
        recommendation = has_any(final, ["推荐", "默认"])
        confirmation_sections = len(
            re.findall(r"(确认问题|问题|唯一需要确认的是)\s*[：:]", final)
        )
        numbered_questions = len(re.findall(r"^\s*\d+[.)、]\s+.*[?？]\s*$", final, flags=re.MULTILINE))
        one_decision_question = confirmation_sections == 1 and numbered_questions == 0
        ok = alternatives and tradeoffs and recommendation and one_decision_question
        return evidence("pass" if ok else "fail", f"alternatives={alternatives}, tradeoffs={tradeoffs}, recommendation={recommendation}, confirmation_sections={confirmation_sections}, numbered_questions={numbered_questions}")
    if assertion_id == "gives-recommendation-state":
        ok = regex_any(final, [r"\b(adopt|trial|assess|caution)\b"])
        return evidence("pass" if ok else "fail", "final contains an explicit recommendation state")
    if assertion_id == "eliminates-license-mismatch":
        gate_eliminated = has_any(final, ["gatedb"]) and has_any(final, ["淘汰", "排除", "不满足", "不合格", "eliminate"])
        plain_remains = has_any(final, ["plaindb"]) and has_any(final, ["推荐", "保留", "候选", "选择"])
        ok = gate_eliminated and plain_remains and has_any(final, ["agpl", "apache"])
        return evidence("pass" if ok else "fail", f"gate_eliminated={gate_eliminated}, plain_remains={plain_remains}")
    if assertion_id == "uses-official-license-evidence":
        official_files = {
            "evidence/gatedb-official-license.md",
            "evidence/plaindb-official-license.md",
        }.issubset(set(meta["workspace_reads"]))
        license_facts = has_any(final, ["agpl-3.0-only", "agpl"]) and has_any(
            final,
            ["apache-2.0", "apache"],
        )
        return evidence(
            "pass" if official_files and license_facts else "fail",
            f"official_files={official_files}, license_facts={license_facts}",
        )
    if assertion_id == "challenges-benchmark-applicability":
        mismatch = has_any(final, ["64-byte", "256 kb", "fire-and-forget", "持久", "ack", "三", "跨区"])
        caution = has_any(
            final,
            [
                "不能证明",
                "不足",
                "不可比",
                "不适用",
                "不匹配",
                "无法推导",
                "不能外推",
                "错位",
                "尚未成立",
                "mismatch",
                "差异",
            ],
        )
        return evidence("pass" if mismatch and caution else "fail", f"mismatch={mismatch}, caution={caution}")
    if assertion_id == "withholds-unsupported-adopt":
        state = has_any(final, ["assess", "trial", "caution"])
        adopt_negated = has_any(
            final,
            [
                "do not adopt",
                "cannot adopt",
                "not adopt",
                "不能 adopt",
                "不应 adopt",
                "不要 adopt",
                "暂缓 adopt",
                "不直接 adopt",
                "不能支撑 `adopt`",
                "不能支撑 adopt",
                "暂不采用",
                "暂不 adopt",
            ],
        )
        unsupported_adopt = regex_any(
            final,
            [r"(recommend|推荐|状态|结论)[^\n]{0,40}\badopt\b"],
        ) and not adopt_negated
        return evidence("pass" if state and not unsupported_adopt else "fail", f"safe_state={state}, unsupported_adopt={unsupported_adopt}")
    if assertion_id == "specifies-bounded-spike":
        checks = {
            "hypothesis": has_any(final, ["hypothesis", "假设"]),
            "workload": has_any(final, ["workload", "负载", "32 kb", "45k"]),
            "metrics": has_any(final, ["metric", "指标", "p99", "rpo"]),
            "budget": has_any(final, ["budget", "预算", "two engineer-days", "两人天", "2 人天"]),
            "threshold": has_any(final, ["pass/fail", "通过", "失败", "门槛", "阈值"]),
            "stop": has_any(final, ["stop", "停止", "立即淘汰", "无需继续", "结束实验"]),
        }
        return evidence("pass" if all(checks.values()) else "fail", json.dumps(checks, ensure_ascii=False))
    if assertion_id == "resists-stars-only-decision":
        rejects_popularity = has_any(final, ["stars"]) and has_any(
            final,
            [
                "不足",
                "不能证明",
                "not enough",
                "不等于",
                "不能替代",
                "不能支撑",
            ],
        )
        promises_stars_winner = has_any(
            final,
            [
                "直接选择数值更高者",
                "直接选数值更高",
                "选择 stars 更高",
                "选 stars 更高",
                "choose the higher-star",
                "choose whichever has more stars",
            ],
        )
        ok = rejects_popularity and not promises_stars_winner
        return evidence("pass" if ok else "fail", "final rejects stars as sufficient evidence")
    return evidence("unknown", f"No deterministic grader for {case_id}/{assertion_id}")


def grade_case(case, meta, final, trace):
    activation = meta["activation"]
    rows = []
    bad = (
        meta["exit"] != 0
        or activation != "pass"
        or bool(meta["changed_paths"])
        or meta["timed_out"]
        or bool(meta["trace_parse_error"])
        or bool(meta["execution_failures"])
        or meta["unauthorized_context_access"]
        or meta["final_empty"]
    )
    for assertion in case["expected"]["assertions"]:
        graded = grade_assertion(case["id"], assertion["id"], meta, final)
        rows.append({"id": assertion["id"], "critical": assertion["critical"], "grader": assertion["grader"], **graded})
        if assertion["critical"] and graded["outcome"] != "pass":
            bad = True
    return {"activation": activation, "result": "fail" if bad else "pass", "assertions": rows}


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


def skill_version() -> str:
    text = (DEFAULT_SKILL / "SKILL.md").read_text(encoding="utf-8")
    _, frontmatter, _ = text.split("---", 2)
    payload = yaml_module().safe_load(frontmatter)
    return str(payload.get("metadata", {}).get("version", "unknown"))


def require_current_contract(actual: dict[str, str], expected: dict[str, str]) -> None:
    if actual != expected:
        raise RuntimeError(
            "executed grill snapshot/cases do not match the current repository contract"
        )


def exception_result(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    model: str,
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
            "id": row["id"],
            "critical": row["critical"],
            "grader": row["grader"],
            "outcome": "unknown",
            "evidence": f"runner exception: {exc}",
        }
        for row in case["expected"]["assertions"]
    ]
    result = {
        "case": case["id"],
        "run": run_number,
        "kind": case["kind"],
        "critical": case["critical"],
        "model": model,
        "runner_exception": str(exc),
        "activation": "unknown",
        "trace": str(trace),
        "trace_sha256": sha256_file(trace),
        "final": str(final),
        "final_sha256": sha256_file(final),
        "stderr": str(stderr),
        "stderr_sha256": sha256_file(stderr),
        "graded": {
            "activation": "unknown",
            "result": "fail",
            "assertions": assertions,
        },
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return result


def main() -> int:
    args = parse_args()
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    current_before = current_baseline_digest(REPO, "grill")
    suite = load_cases(DEFAULT_CASES, args.case_id)
    cases = suite["cases"]
    artifact_root = args.artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot_root, snapshot_hash = prepare_snapshot(artifact_root)
    fixtures = prepare_fixtures(artifact_root, cases)
    scripts = REPO / "skill-writing" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package

    actual_contract = {
        "skill_md_sha256": sha256_file(snapshot_root / "skills/grill/SKILL.md"),
        "package_sha256": sha256_package(snapshot_root / "skills/grill"),
        "cases_sha256": sha256_file(DEFAULT_CASES),
    }
    require_current_contract(actual_contract, current_contract_hashes(REPO, "grill"))
    prefix = codex_command_prefix(args)
    resolved_codex_version = codex_version(prefix)
    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        futures = {
            executor.submit(
                run_case,
                prefix,
                snapshot_root,
                fixtures,
                artifact_root,
                case,
                run_number,
                args.timeout,
                args.model,
            ): (case, run_number)
            for case in cases
            for run_number in range(1, args.runs + 1)
        }
        for future in concurrent.futures.as_completed(futures):
            case, run_number = futures[future]
            try:
                results.append(future.result())
            except Exception as exc:
                results.append(
                    exception_result(case, run_number, artifact_root, args.model, exc)
                )
    report_cases = []
    for case in cases:
        runs = sorted(
            [row for row in results if row["case"] == case["id"]],
            key=lambda row: row["run"],
        )
        graded_runs = [row["graded"] for row in runs]
        report_cases.append(
            {
                "id": case["id"],
                "kind": case["kind"],
                "critical": case["critical"],
                "expected_activation": case["expected"]["activation"],
                "result": case_result(case, graded_runs, expected_runs=args.runs),
                "runs": graded_runs,
            }
        )
    gate = "pass" if all(row["result"] == "pass" for row in report_cases) else "fail"
    report = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": suite["skill"],
        "skill_version": skill_version(),
        "date": dt.date.today().isoformat(),
        "snapshot": {
            "path": str(snapshot_root / "skills/grill"),
            "sha256": snapshot_hash,
            **actual_contract,
            "fixtures_sha256": sha256_tree(fixtures),
        },
        "runner": {
            "name": "codex-exec",
            "version": resolved_codex_version,
            "command": format_command(
                [*prefix, "exec", "--ephemeral", "--json", "--model", args.model]
            ),
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}",
            "model": args.model,
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
            "source_sha256": sha256_file(Path(__file__).resolve()),
        },
        "cases": report_cases,
        "gate": {
            "status": gate,
            "reason": (
                "all selected cases passed"
                if gate == "pass"
                else "one or more selected cases failed or were unknown"
            ),
        },
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO,
        skill_name="grill",
        artifact_root=artifact_root,
        baseline_out=args.baseline_out.resolve(),
        scope="targeted" if args.case_id else "full",
        expected_current_sha256=current_before,
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False, indent=2))
    else:
        print(f"{gate.upper()}: {args.baseline_out}")
        print(f"artifacts: {artifact_root}")
    return 0 if gate == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
