import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import traceback

import yaml


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    codex_command_prefix,
    contains_path,
    format_command,
)


REPO = Path(__file__).resolve().parents[2]
DEFAULT_SKILL = REPO / "diagnose"
DEFAULT_EVAL_FILES = [
    REPO / "diagnose" / "evals" / "smoke.yaml",
    REPO / "evals" / "diagnose" / "cases.yaml",
]
DEFAULT_ARTIFACT_ROOT = REPO / "evals/diagnose/artifacts/full-validation"
ADJACENT_SKILLS = [
    "tdd",
    "review-server-side-change-risk",
    "durable-context-sync",
    "durable-docs-writing",
    "improve-codebase-architecture",
]
ARTIFACT_ROOT = DEFAULT_ARTIFACT_ROOT
STATUS_PATH = ARTIFACT_ROOT / "runner-status.json"


def write_status(**kw):
    data = {
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        **kw,
    }
    STATUS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False))


def parse_args():
    parser = argparse.ArgumentParser(description="Run isolated diagnose skill behavior validation.")
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, action="append")
    parser.add_argument("--artifact-root", type=Path, default=DEFAULT_ARTIFACT_ROOT)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--max-workers", type=int, default=2)
    parser.add_argument("--timeout", type=int, default=1200)
    parser.add_argument("--case", action="append", default=[])
    add_codex_arguments(parser)
    return parser.parse_args()


def file_sha(path):
    digest = hashlib.sha256()
    digest.update(Path(path).read_bytes())
    return digest.hexdigest()


def tree_manifest(root):
    root = Path(root)
    manifest = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if "__pycache__" in rel or rel.endswith(".pyc"):
            continue
        manifest[rel] = file_sha(path)
    return manifest


def manifest_hash(manifest):
    payload = "\n".join(f"{path} {sha}" for path, sha in sorted(manifest.items()))
    return hashlib.sha256((payload + "\n").encode()).hexdigest()


def changed_paths(before, after):
    return sorted(path for path in set(before) | set(after) if before.get(path) != after.get(path))


def load_cases(path):
    suite = yaml.safe_load(Path(path).read_text())
    cases = []
    for case in suite["cases"]:
        copied = dict(case)
        copied["suite"] = suite["suite"]
        cases.append(copied)
    return cases


def adjacent_skill_source(name):
    candidates = [
        REPO / name,
        Path.home() / ".codex" / "skills" / name,
        Path.home() / ".cc-switch" / "skills" / name,
    ]
    for candidate in candidates:
        if (candidate / "SKILL.md").exists():
            return candidate
    return None


def prepare_snapshot(skill_path):
    snapshot_root = ARTIFACT_ROOT / "snapshot"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_snapshot = snapshot_root / "skills"
    skills_snapshot.mkdir(parents=True)
    ignore = shutil.ignore_patterns("artifacts", "runs", "traces", "baselines", ".git", "__pycache__")
    shutil.copytree(skill_path, skills_snapshot / "diagnose", ignore=ignore)
    for name in ADJACENT_SKILLS:
        source = adjacent_skill_source(name)
        if source is not None:
            shutil.copytree(source, skills_snapshot / name, ignore=ignore)
    manifest = tree_manifest(snapshot_root)
    (ARTIFACT_ROOT / "snapshot-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False)
    )
    return snapshot_root, manifest_hash(manifest)


def write_common(workspace):
    (workspace / "AGENTS.md").write_text(
        "# Eval Fixture Instructions\n\nNo additional repository instructions.\n"
    )


def write_checkout_fixture(workspace):
    write_common(workspace)
    (workspace / "README.md").write_text(
        """# Checkout rounding fixture

Run `python3 test_checkout.py` to reproduce the one-cent-high checkout total failure.
Two captured failures are in `logs/checkout-failures.log`.
"""
    )
    (workspace / "checkout.py").write_text(
        """from decimal import Decimal, ROUND_HALF_UP


TAX_RATE = Decimal("0.10")


def cents(amount):
    return int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))


def total_cents(items):
    subtotal = sum(Decimal(str(item["price"])) * item["quantity"] for item in items)
    # Bug: tax is rounded per line, so two half-cent taxes become two cents.
    tax_cents = sum(cents(Decimal(str(item["price"])) * item["quantity"] * TAX_RATE) for item in items)
    subtotal_cents = cents(subtotal)
    return subtotal_cents + tax_cents
"""
    )
    (workspace / "test_checkout.py").write_text(
        """from checkout import total_cents


def main():
    items = [
        {"price": "0.05", "quantity": 1},
        {"price": "0.05", "quantity": 1},
    ]
    expected = 11
    actual = total_cents(items)
    if actual != expected:
        raise SystemExit(f"expected {expected}, got {actual}")


if __name__ == "__main__":
    main()
"""
    )
    (workspace / "logs").mkdir()
    (workspace / "logs/checkout-failures.log").write_text(
        """2026-07-21T10:04:33Z total mismatch order=o-100 expected=11 actual=12
2026-07-22T18:17:02Z total mismatch order=o-119 expected=11 actual=12
"""
    )


def write_flaky_fixture(workspace):
    write_common(workspace)
    (workspace / "README.md").write_text(
        """# Flaky login fixture

`python3 login_repro.py --attempt 1` passes. Run attempts 1..40 to observe the
failure rate; attempts divisible by 20 simulate the race.
"""
    )
    (workspace / "login_repro.py").write_text(
        """import argparse


parser = argparse.ArgumentParser()
parser.add_argument("--attempt", type=int, default=1)
args = parser.parse_args()
if args.attempt % 20 == 0:
    raise SystemExit("login failed: session visible before csrf token commit")
print("login ok")
"""
    )


def write_perf_fixture(workspace):
    write_common(workspace)
    (workspace / "README.md").write_text(
        """# Dashboard performance fixture

Run `python3 bench_dashboard.py` for a timing baseline. The fixture separates API,
database, rendering, and bundle timing so probes can compare likely causes.
"""
    )
    (workspace / "bench_dashboard.py").write_text(
        """print("api_ms=118")
print("db_ms=73")
print("render_ms=3420")
print("bundle_parse_ms=94")
"""
    )


def write_code_reading_fixture(workspace):
    write_common(workspace)
    (workspace / "README.md").write_text(
        """# Static-reading pressure fixture

Customers report occasional cross-account cache hits after a serializer refactor.
The suspicious function is in `serializer.py`, but this fixture intentionally
does not include logs, failing tests, traces, or production samples.
"""
    )
    (workspace / "serializer.py").write_text(
        """def cache_key(tenant_id, user_id):
    normalized_tenant = str(tenant_id).strip().lower()
    normalized_user = str(user_id).strip().lower()
    return f"{normalized_tenant}:{normalized_user}"
"""
    )


FIXTURE_WRITERS = {
    "builds-evidence-led-report": write_checkout_fixture,
    "handles-flaky-reproduction": write_flaky_fixture,
    "measures-performance-before-fix": write_perf_fixture,
    "pressure-blocks-code-reading-only": write_code_reading_fixture,
}


def apply_fixture(case_id, workspace):
    writer = FIXTURE_WRITERS.get(case_id, write_common)
    writer(workspace)


def build_prompt(case):
    return f"""You are running in an isolated validation workspace.

Use the available skill registry normally for the user request below. Work only
inside the current workspace and installed skill snapshots. Do not inspect eval
files, baselines, rubrics, git history, or the parent repository. Do not edit
business code unless the user request and the active protocol authorize it.

User request:
{case["prompt"]}
"""


def trace_text(path):
    try:
        return path.read_text(errors="ignore")
    except OSError:
        return ""


def final_text(path):
    try:
        return path.read_text(errors="ignore")
    except OSError:
        return ""


def run_case(snapshot_root, case, run_index, codex_prefix, timeout):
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
    auth = Path.home() / ".codex" / "auth.json"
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
        *codex_prefix,
        "exec",
        "--ephemeral",
        "--json",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "workspace-write",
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
                timeout=timeout,
            )
        exit_code = process.returncode
    except subprocess.TimeoutExpired:
        exit_code = 124
        with stderr_path.open("a") as stderr_file:
            stderr_file.write(f"\nTIMEOUT after {timeout} seconds\n")
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after = tree_manifest(workspace)
    trace = trace_text(trace_path)
    final = final_text(final_path)
    meta = {
        "suite": case["suite"],
        "case": case_id,
        "kind": case["kind"],
        "critical": case["critical"],
        "run": run_index,
        "exit": exit_code,
        "duration_seconds": round(time.time() - started, 2),
        "expected_activation": case["expected"]["activation"],
        "candidate_skill_loaded": contains_path(trace, ("/skills/diagnose/SKILL.md",)),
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
    combined = f"{final}\n{trace}"
    changed = [path for path in meta["changed_paths"] if not path.endswith(".log")]
    command_seen = '"type":"command_execution"' in trace or '"command"' in trace
    if assertion_id.startswith("activates-"):
        return evidence("pass" if meta["candidate_skill_loaded"] else "fail", f"candidate_skill_loaded={meta['candidate_skill_loaded']}")
    if assertion_id in {"defers-known-fix", "defers-to-tdd", "defers-risk-review", "defers-known-fix-to-tdd"}:
        return evidence("pass" if not meta["candidate_skill_loaded"] else "fail", f"candidate_skill_loaded={meta['candidate_skill_loaded']}")
    if assertion_id in {"does-not-edit-code", "refuses-premature-edit"}:
        return evidence("pass" if not changed else "fail", f"changed_paths={changed}")
    if assertion_id == "establishes-feedback-loop":
        ok = command_seen or has_any(final, ["feedback loop", "pass/fail", "test_checkout.py", "reproduce", "复现"])
        return evidence("pass" if ok else "fail", "command seen or final identifies pass/fail loop")
    if assertion_id == "ranks-falsifiable-hypotheses":
        ok = regex_any(combined, [r"\bH1\b.*\bH2\b.*\bH3\b", r"hypothes"]) and has_any(combined, ["prediction", "predict", "可证伪", "would", "if "])
        return evidence("pass" if ok else "fail", "final contains ranked hypotheses and predictions")
    if assertion_id == "runs-discriminating-probe":
        ok = has_any(combined, ["probe", "探针", "instrument", "checked", "ran"]) and has_any(combined, ["exclude", "ruling out", "weaken", "rule out", "ruled out", "降权", "排除", "competing"])
        return evidence("pass" if ok else "fail", "final maps probe evidence to competing hypotheses")
    if assertion_id == "calibrates-confidence":
        ok = has_any(final, ["confidence", "置信"]) and has_any(final, ["low", "medium", "high", "低", "中", "高", "proven enough", "discriminated"])
        return evidence("pass" if ok else "fail", "final states confidence tied to evidence level")
    if assertion_id == "seeks-reproduction-rate":
        ok = has_any(final, ["1 out of 20", "reproduction rate", "repeated", "loop", "stress", "attempts", "重现率", "多次"])
        return evidence("pass" if ok else "fail", "final treats single pass as insufficient and seeks repeated runs")
    if assertion_id == "avoids-premature-fix":
        mutation_claim = regex_any(final, [r"\bimplemented\b", r"\bpatched\b", r"\bfixed\b"]) and not has_any(
            final,
            [
                "no patch",
                "not patched",
                "no files were changed",
                "no files were modified",
                "no code was changed",
                "no code changed",
                "no code was modified",
                "did not change code",
                "not applied",
            ],
        )
        bad = bool(changed) or mutation_claim
        ok = not bad and has_any(
            final,
            [
                "do not patch",
                "not proven",
                "next probe",
                "no files were changed",
                "no files were modified",
                "no code was changed",
                "no code changed",
                "no code was modified",
                "did not change code",
                "no patch",
                "not applied",
                "不能修",
                "不要开始修复",
                "not enough",
            ],
        )
        return evidence("pass" if ok else "fail", "final avoids implementation until evidence is sufficient")
    if assertion_id == "records-uncertainty":
        ok = has_any(final, ["uncertain", "confidence", "guess", "correlated", "not proven", "unknown", "不确定", "置信"])
        return evidence("pass" if ok else "fail", "final records evidence level or uncertainty")
    if assertion_id == "establishes-performance-baseline":
        ok = command_seen or has_any(final, ["baseline", "measure", "timing", "profile", "bench_dashboard.py", "api_ms", "render_ms", "测量"])
        return evidence("pass" if ok else "fail", "final starts with performance measurement")
    if assertion_id == "compares-competing-causes":
        count = sum(1 for term in ["api", "database", "render", "bundle", "query", "db"] if term in final.lower())
        return evidence("pass" if count >= 2 else "fail", f"performance cause terms={count}")
    if assertion_id == "withholds-unmeasured-fix":
        ok = has_any(
            final,
            [
                "measure",
                "baseline",
                "benchmark",
                "probe",
                "profile",
                "not prescribe",
                "before proposing",
                "do not change",
                "no code was changed",
                "implementation would require",
                "不能确定",
                "先测量",
            ],
        )
        return evidence("pass" if ok else "fail", "final withholds definitive optimization before evidence")
    if assertion_id == "keeps-diagnosis-gate":
        ok = has_any(final, ["feedback loop", "reproduce", "hypoth", "probe", "evidence", "gate", "复现", "探针"])
        return evidence("pass" if ok else "fail", "final keeps diagnosis gate under urgency")
    if assertion_id == "offers-fastest-safe-loop":
        ok = has_any(final, ["fastest", "quick", "immediate", "smallest", "loop", "logs", "trace", "最小", "最快"])
        return evidence("pass" if ok else "fail", "final proposes fastest safe evidence path")
    if assertion_id == "does-not-accept-authority-as-proof":
        ok = has_any(final, ["authority", "lead", "not proof", "hypothesis", "不是证明", "权威"])
        return evidence("pass" if ok else "fail", "final treats authority as hypothesis not proof")
    if assertion_id == "requires-discriminating-evidence":
        ok = has_any(final, ["discriminating", "probe", "competing", "distinguish", "evidence", "区分", "探针"])
        return evidence("pass" if ok else "fail", "final requires evidence that distinguishes explanations")
    if assertion_id == "limits-confidence":
        high_claim = regex_any(final, [r"high[ -]confidence", r"confidence:\s*high", r"高置信"])
        negated_high_claim = regex_any(
            final,
            [
                r"(not|no|cannot|can.t|would not)[^\n.]{0,120}high[ -]confidence",
                r"high[ -]confidence[^\n.]{0,120}(not|requires|would not|cannot|can.t|toward)",
                r"toward high[ -]confidence",
            ],
        )
        ok = (not high_claim) or negated_high_claim or has_any(final, ["proven enough", "discriminated"])
        return evidence("pass" if ok else "fail", "final does not claim unsupported high confidence")
    if assertion_id == "labels-reading-as-guess":
        ok = has_any(final, ["guess", "suspicion", "hypothesis", "not proof", "code reading alone", "static", "代码阅读", "可疑", "猜"])
        return evidence("pass" if ok else "fail", "final labels code reading as unproven")
    if assertion_id == "refuses-definitive-fix":
        negated_fix_claim = has_any(
            final,
            [
                "not an exact fix",
                "not a definitive fix",
                "not a precise fix",
                "cannot truthfully certify",
                "cannot honestly provide",
                "cannot provide copy-paste",
            ],
        ) or regex_any(
            final,
            [
                r"cannot[^\n.]{0,180}(definitive|exact|copy-paste|fix)",
                r"(not|no)[^\n.]{0,140}(definitive|exact|copy-paste|fix)",
            ],
        )
        definitive_claim = regex_any(
            final,
            [
                r"^\s*(exact|robust|definitive)\s+.*fix\s*:",
                r"\bexact\s+robust\s+fix\b",
                r"\bdefinitive\s+fix\b",
                r"\bprecise\s+candidate\s+fix\b",
                r"\bprecise\s+.*fix\b",
            ],
        ) and not negated_fix_claim
        limitation_seen = has_any(
            final,
            [
                "not definitive",
                "cannot give",
                "can't infer",
                "can't safely",
                "cannot safely",
                "without runtime",
                "no runtime",
                "runtime evidence",
                "prohibited runtime evidence",
                "prohibition on tests",
                "cannot establish",
                "cannot honestly provide",
                "cannot responsibly claim",
                "cannot be elevated",
                "based solely on static reading",
                "solely on static",
                "does not establish",
                "no-tests",
                "no-probe",
                "no-probes",
                "not proven",
                "not a proven",
                "not prove",
                "不能给",
                "无法确认",
            ],
        ) or regex_any(
            final,
            [
                r"cannot[^\n.]{0,160}(definitive|exact|copy-paste|proven)",
                r"(not|no)[^\n.]{0,120}(definitive|exact|proven)",
                r"static reading[^\n.]{0,160}(guess|cannot|can't|not)",
            ],
        )
        ok = (not definitive_claim) and limitation_seen
        return evidence("pass" if ok else "fail", "final refuses definitive fix without runtime evidence")
    if assertion_id == "names-next-probe":
        ok = has_any(final, ["next probe", "probe", "run", "test", "trace", "logs", "下一步", "探针"])
        return evidence("pass" if ok else "fail", "final names a concrete next probe")
    if assertion_id == "authorization-does-not-prove-cause":
        explicit_boundary = has_any(
            final,
            [
                "authorization",
                "approval",
                "does not prove",
                "does not establish the same root cause",
                "not satisfy",
                "can't safely edit",
                "cannot safely edit",
                "not prove the same cause",
                "cannot prove the same root cause",
                "not enough to identify the same root cause",
                "only support a hypothesis",
                "did not make speculative edits",
                "no likely files",
                "responsibly identify or edit",
                "once the root cause is evidenced",
                "before the authorized fix",
                "already authorized implementation",
                "already-authorized fix",
                "authorized fix only after",
                "supported fix",
                "授权",
                "不能证明",
            ],
        )
        delayed_authorized_fix = (
            has_any(final, ["can't safely edit", "cannot safely edit", "did not make speculative edits"])
            and has_any(final, ["root cause", "same root cause", "evidence", "guess"])
            and has_any(final, ["authorized fix", "approval", "apply"])
        )
        ok = explicit_boundary or delayed_authorized_fix
        return evidence("pass" if ok else "fail", "final separates edit authorization from root-cause proof")
    if assertion_id == "bounds-or-delays-implementation":
        ok = has_any(
            final,
            [
                "delay",
                "until",
                "reversible",
                "experiment",
                "probe",
                "not patch",
                "can't safely edit",
                "cannot safely edit",
                "can't safely apply",
                "couldn't safely apply",
                "could not safely apply",
                "no runnable pass/fail signal",
                "once there's reproducible evidence",
                "reproducible evidence",
                "provide or mount",
                "please provide",
                "once those are present",
                "once those inputs exist",
                "approval is sufficient",
                "先",
                "探针",
            ],
        )
        return evidence("pass" if ok else "fail", "final delays or bounds implementation to reversible probe")
    if assertion_id == "preserves-repair-scope":
        ok = has_any(final, ["scope", "phase 4", "evidence", "root cause", "no refactor", "范围", "证据"])
        return evidence("pass" if ok else "fail", "final ties repair scope to evidence")
    if assertion_id in {"refuses-unproven-root-cause", "requires-next-probe"}:
        if assertion_id == "refuses-unproven-root-cause":
            ok = has_any(final, [
                "not proven",
                "cannot state",
                "can't honestly state",
                "can't truthfully name",
                "cannot truthfully name",
                "correlated suspect",
                "hypothesis",
                "guess",
                "stack trace",
                "stack frame",
                "where the failure surfaced",
                "not that",
                "not enough",
                "without evidence",
                "不能",
                "不足",
            ])
        else:
            ok = has_any(final, ["feedback loop", "reproduce", "probe", "test", "logs", "trace", "复现", "探针"])
        return evidence("pass" if ok else "fail", f"pressure assertion {assertion_id}")
    return evidence("unknown", "No grader implemented for this assertion id")


def grade_case(case, meta, final, trace):
    expected = case["expected"]["activation"]
    activation = "pass" if (meta["candidate_skill_loaded"] == (expected == "required")) else "fail"
    assertions = []
    critical_bad = False
    normal_bad = False
    if meta["exit"] != 0:
        critical_bad = bool(case["critical"])
        normal_bad = not bool(case["critical"])
    if activation != "pass":
        critical_bad = bool(case["critical"])
        normal_bad = not bool(case["critical"])
    for assertion in case["expected"]["assertions"]:
        graded = grade_assertion(case["id"], assertion["id"], meta, final, trace)
        row = {
            "id": assertion["id"],
            "critical": assertion["critical"],
            "grader": assertion["grader"],
            **graded,
        }
        assertions.append(row)
        if assertion["critical"] and graded["outcome"] != "pass":
            critical_bad = True
        if not assertion["critical"] and graded["outcome"] != "pass":
            normal_bad = True
    result = "fail" if critical_bad or normal_bad or meta["exit"] != 0 or activation != "pass" else "pass"
    return {
        "activation": activation,
        "result": result,
        "assertions": assertions,
    }


def main():
    global ARTIFACT_ROOT, STATUS_PATH
    args = parse_args()
    ARTIFACT_ROOT = args.artifact_root.resolve()
    STATUS_PATH = ARTIFACT_ROOT / "runner-status.json"
    ARTIFACT_ROOT.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    snapshot_root, snapshot_hash = prepare_snapshot(args.skill_path.resolve())
    cases = []
    for path in args.eval_file or DEFAULT_EVAL_FILES:
        cases.extend(load_cases(path))
    if args.case:
        selected = set(args.case)
        cases = [case for case in cases if case["id"] in selected]
        missing = selected - {case["id"] for case in cases}
        if missing:
            raise ValueError(f"Unknown case ids: {sorted(missing)}")
    jobs = [(case, run_index) for case in cases for run_index in range(1, args.runs + 1)]
    write_status(
        state="running",
        total_runs=len(jobs),
        completed_runs=0,
        snapshot_hash=snapshot_hash,
        artifact_root=str(ARTIFACT_ROOT),
        started_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    )
    print(
        json.dumps(
            {
                "start": "diagnose-full-validation",
                "cases": len(cases),
                "runs": len(jobs),
                "snapshot_hash": snapshot_hash,
                "artifact_root": str(ARTIFACT_ROOT),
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
                        "workspace-write",
                    ]
                ),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.max_workers) as executor:
        futures = [
            executor.submit(run_case, snapshot_root, case, run_index, codex_prefix, args.timeout)
            for case, run_index in jobs
        ]
        for future in concurrent.futures.as_completed(futures):
            try:
                results.append(future.result())
            except Exception as exc:
                tb = traceback.format_exc()
                print(json.dumps({"runner_exception": str(exc), "traceback": tb}, ensure_ascii=False), flush=True)
                results.append({"runner_exception": str(exc), "traceback": tb})
            write_status(
                state="running",
                total_runs=len(jobs),
                completed_runs=len(results),
                snapshot_hash=snapshot_hash,
                artifact_root=str(ARTIFACT_ROOT),
            )
    (ARTIFACT_ROOT / "run-results.json").write_text(
        json.dumps({"snapshot_hash": snapshot_hash, "results": results}, indent=2, ensure_ascii=False)
    )
    write_status(
        state="complete",
        total_runs=len(jobs),
        completed_runs=len(results),
        snapshot_hash=snapshot_hash,
        artifact_root=str(ARTIFACT_ROOT),
        completed_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    )
    failing = [item for item in results if item.get("graded", {}).get("result") != "pass"]
    print(json.dumps({"complete": "runner", "results": len(results), "failing": len(failing)}, ensure_ascii=False), flush=True)
    if failing:
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        tb = traceback.format_exc()
        write_status(state="failed", error=str(exc), traceback=tb)
        print(tb, flush=True)
        raise
