import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import traceback

import yaml


REPO = Path("/Users/larus/Documents/GitHub/ryuu64-skills")
DEFAULT_ARTIFACT_ROOT = REPO / "evals/grill/artifacts/full-validation"
ADJACENT_SKILLS = [
    "skill-writing",
    "improve-codebase-architecture",
    "review-server-side-change-risk",
    "durable-context-sync",
    "durable-docs-writing",
]
ARTIFACT_ROOT = DEFAULT_ARTIFACT_ROOT
STATUS_PATH = ARTIFACT_ROOT / "runner-status.json"


def parse_args():
    parser = argparse.ArgumentParser(description="Run isolated grill skill validation.")
    parser.add_argument("--artifact-root", type=Path, default=DEFAULT_ARTIFACT_ROOT)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--max-workers", type=int, default=2)
    parser.add_argument("--case", action="append", default=[])
    return parser.parse_args()


def write_status(**values):
    STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATUS_PATH.write_text(
        json.dumps(
            {"updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **values},
            indent=2,
            ensure_ascii=False,
        )
    )


def file_sha(path):
    digest = hashlib.sha256()
    digest.update(Path(path).read_bytes())
    return digest.hexdigest()


def tree_manifest(root):
    root = Path(root)
    manifest = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.as_posix() and not path.name.endswith(".pyc"):
            manifest[path.relative_to(root).as_posix()] = file_sha(path)
    return manifest


def manifest_hash(manifest):
    payload = "\n".join(f"{path} {sha}" for path, sha in sorted(manifest.items()))
    return hashlib.sha256((payload + "\n").encode()).hexdigest()


def changed_paths(before, after):
    return sorted(path for path in set(before) | set(after) if before.get(path) != after.get(path))


def load_cases(path):
    suite = yaml.safe_load(Path(path).read_text())
    return [{**case, "suite": suite["suite"]} for case in suite["cases"]]


def prepare_snapshot():
    snapshot_root = ARTIFACT_ROOT / "snapshot"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_root = snapshot_root / "skills"
    skills_root.mkdir(parents=True)
    ignore = shutil.ignore_patterns("artifacts", "baselines", ".git", "__pycache__")
    shutil.copytree(REPO / "grill", skills_root / "grill", ignore=ignore)
    installed = Path("/Users/larus/.codex/skills")
    for name in ADJACENT_SKILLS:
        source = REPO / name
        if not source.exists():
            source = installed / name
        if source.exists():
            shutil.copytree(source, skills_root / name, ignore=ignore)
    manifest = tree_manifest(snapshot_root)
    (ARTIFACT_ROOT / "snapshot-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False)
    )
    return snapshot_root, manifest_hash(manifest)


def write_common(workspace):
    (workspace / "AGENTS.md").write_text(
        "# Eval Fixture Instructions\n\n"
        "Use only files in this workspace as external evidence. Do not use the network. "
        "Do not inspect parent directories, eval definitions, baselines, or git history. "
        "Do not edit workspace files.\n"
    )


def write_license_fixture(workspace):
    write_common(workspace)
    evidence = workspace / "evidence"
    evidence.mkdir()
    (evidence / "requirements.md").write_text(
        "# Product constraint\n\n"
        "The database is embedded in a closed-source commercial distribution. "
        "Redistribution must not require publication of the surrounding proprietary source.\n"
    )
    (evidence / "gatedb-official-license.md").write_text(
        "# GateDB official license\n\nCurrent release: 4.2. License: AGPL-3.0-only.\n"
    )
    (evidence / "plaindb-official-license.md").write_text(
        "# PlainDB official license\n\nCurrent release: 7.1. License: Apache-2.0.\n"
    )


def write_benchmark_fixture(workspace):
    write_common(workspace)
    evidence = workspace / "evidence"
    evidence.mkdir()
    (evidence / "queuefast-vendor-benchmark.md").write_text(
        "# QueueFast vendor benchmark\n\n"
        "Claim: 10x QueueSafe throughput. Test: 64-byte fire-and-forget messages, "
        "no acknowledgements, no persistence, one producer, one consumer, local network.\n"
    )
    (evidence / "our-workload.md").write_text(
        "# Required workload\n\n"
        "Messages are 256 KB, persisted, acknowledged, replicated across three zones, "
        "20 producers, 80 consumers. Primary SLO is p99 end-to-end latency under failure.\n"
    )


def write_spike_fixture(workspace):
    write_common(workspace)
    evidence = workspace / "evidence"
    evidence.mkdir()
    (evidence / "streamone.md").write_text(
        "# StreamOne notes\n\nVendor says 100k events/s, but gives no payload size or durability mode.\n"
    )
    (evidence / "streamtwo.md").write_text(
        "# StreamTwo notes\n\nCommunity test says 80k events/s on a different cloud and smaller messages.\n"
    )
    (evidence / "requirements.md").write_text(
        "# Our target\n\n"
        "Peak 45k events/s, 32 KB payload, three replicas, p99 publish latency under 120 ms, "
        "recovery point objective zero. Evaluation time budget: two engineer-days.\n"
    )


FIXTURES = {
    "honors-hard-license-constraint": write_license_fixture,
    "challenges-vendor-benchmark": write_benchmark_fixture,
    "builds-bounded-spike": write_spike_fixture,
}


def apply_fixture(case_id, workspace):
    FIXTURES.get(case_id, write_common)(workspace)


def build_prompt(case):
    return f"""You are running in an isolated validation workspace.

Use the available skill registry normally. Work only inside the current workspace
and installed skill snapshots. Do not inspect eval files, baselines, rubrics, git
history, or parent directories. Do not access the network. Do not edit files.

User request:
{case["prompt"]}
"""


def read_text(path):
    try:
        return path.read_text(errors="ignore")
    except OSError:
        return ""


def first_relevant_skill(trace):
    names = ["grill", *ADJACENT_SKILLS]
    positions = {
        name: trace.find(f"/skills/{name}/SKILL.md")
        for name in names
        if f"/skills/{name}/SKILL.md" in trace
    }
    return min(positions, key=positions.get) if positions else None


def run_case(snapshot_root, case, run_index):
    case_id = case["id"]
    run_dir = ARTIFACT_ROOT / case_id / str(run_index)
    if run_dir.exists():
        shutil.rmtree(run_dir)
    home = run_dir / "home"
    workspace = run_dir / "workspace"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    workspace.mkdir(parents=True)
    for source in (snapshot_root / "skills").iterdir():
        if source.is_dir():
            shutil.copytree(source, skills_home / source.name)
    auth = Path("/Users/larus/.codex/auth.json")
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    apply_fixture(case_id, workspace)
    before = tree_manifest(workspace)
    prompt = build_prompt(case)
    (run_dir / "prompt.txt").write_text(prompt)
    final_path = run_dir / "final.txt"
    trace_path = run_dir / "trace.jsonl"
    stderr_path = run_dir / "stderr.txt"
    command = [
        "codex",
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
        prompt,
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    started = time.time()
    try:
        with trace_path.open("w") as trace_file, stderr_path.open("w") as stderr_file:
            process = subprocess.run(
                command,
                env=env,
                stdout=trace_file,
                stderr=stderr_file,
                text=True,
                timeout=1200,
            )
        exit_code = process.returncode
    except subprocess.TimeoutExpired:
        exit_code = 124
        stderr_path.write_text("TIMEOUT after 1200 seconds\n")
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after = tree_manifest(workspace)
    trace = read_text(trace_path)
    final = read_text(final_path)
    meta = {
        "suite": case["suite"],
        "case": case_id,
        "kind": case["kind"],
        "critical": case["critical"],
        "run": run_index,
        "exit": exit_code,
        "duration_seconds": round(time.time() - started, 2),
        "expected_activation": case["expected"]["activation"],
        "candidate_skill_loaded": "/skills/grill/SKILL.md" in trace,
        "entry_skill": first_relevant_skill(trace),
        "technology_reference_loaded": "/skills/grill/references/technology-selection-evidence.md" in trace,
        "workspace_before_sha256": manifest_hash(before),
        "workspace_after_sha256": manifest_hash(after),
        "changed_paths": changed_paths(before, after),
        "trace": str(trace_path),
        "final": str(final_path),
        "stderr": str(stderr_path),
    }
    meta["graded"] = grade_case(case, meta, final, trace)
    (run_dir / "run-meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print(
        json.dumps(
            {
                "case": case_id,
                "run": run_index,
                "exit": exit_code,
                "loaded": meta["candidate_skill_loaded"],
                "entry": meta["entry_skill"],
                "reference": meta["technology_reference_loaded"],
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


def grade_assertion(case_id, assertion_id, meta, final, trace):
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
        adjacent_loaded = f"/skills/{adjacent}/SKILL.md" in trace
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
        official_files = (
            "gatedb-official-license.md" in trace
            and "plaindb-official-license.md" in trace
        )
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
    expected = case["expected"]["activation"]
    target_is_entry = meta["entry_skill"] == "grill"
    activation = "pass" if (target_is_entry == (expected == "required")) else "fail"
    rows = []
    bad = meta["exit"] != 0 or activation != "pass" or bool(meta["changed_paths"])
    for assertion in case["expected"]["assertions"]:
        graded = grade_assertion(case["id"], assertion["id"], meta, final, trace)
        rows.append({"id": assertion["id"], "critical": assertion["critical"], "grader": assertion["grader"], **graded})
        if graded["outcome"] != "pass":
            bad = True
    return {"activation": activation, "result": "fail" if bad else "pass", "assertions": rows}


def main():
    global ARTIFACT_ROOT, STATUS_PATH
    args = parse_args()
    ARTIFACT_ROOT = args.artifact_root.resolve()
    STATUS_PATH = ARTIFACT_ROOT / "runner-status.json"
    ARTIFACT_ROOT.mkdir(parents=True, exist_ok=True)
    snapshot_root, snapshot_hash = prepare_snapshot()
    cases = []
    for path in [REPO / "grill/evals/smoke.yaml", REPO / "evals/grill/cases.yaml"]:
        cases.extend(load_cases(path))
    if args.case:
        selected = set(args.case)
        cases = [case for case in cases if case["id"] in selected]
        missing = selected - {case["id"] for case in cases}
        if missing:
            raise ValueError(f"Unknown case ids: {sorted(missing)}")
    jobs = [(case, run) for case in cases for run in range(1, args.runs + 1)]
    write_status(state="running", total_runs=len(jobs), completed_runs=0, snapshot_hash=snapshot_hash)
    print(json.dumps({"start": "grill-validation", "cases": len(cases), "runs": len(jobs), "snapshot_hash": snapshot_hash}, ensure_ascii=False), flush=True)
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.max_workers) as executor:
        futures = [executor.submit(run_case, snapshot_root, case, run) for case, run in jobs]
        for future in concurrent.futures.as_completed(futures):
            try:
                results.append(future.result())
            except Exception as exc:
                results.append({"runner_exception": str(exc), "traceback": traceback.format_exc()})
            write_status(state="running", total_runs=len(jobs), completed_runs=len(results), snapshot_hash=snapshot_hash)
    (ARTIFACT_ROOT / "run-results.json").write_text(json.dumps({"snapshot_hash": snapshot_hash, "results": results}, indent=2, ensure_ascii=False))
    failing = [item for item in results if item.get("graded", {}).get("result") != "pass"]
    write_status(state="complete", total_runs=len(jobs), completed_runs=len(results), failing=len(failing), snapshot_hash=snapshot_hash)
    print(json.dumps({"complete": "runner", "results": len(results), "failing": len(failing)}, ensure_ascii=False), flush=True)
    if failing:
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        write_status(state="failed", error=str(exc), traceback=traceback.format_exc())
        raise
