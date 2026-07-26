#!/usr/bin/env python3
"""Run isolated docs-audit routing, behavior, and pressure validation."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    codex_command_prefix,
    communicate_or_kill,
    contains_path,
    format_command,
    popen_start_kwargs,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CASES = REPO_ROOT / "evals" / "docs-audit" / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / "docs-audit"
DEFAULT_BASELINE = REPO_ROOT / "evals" / "docs-audit" / "baselines" / "2026-07-24-full.yaml"
ADJACENT_SKILLS = (
    "durable-docs-writing",
    "durable-context-sync",
    "grill-then-docs",
    "review-service-change-risk",
)


def yaml_module() -> Any:
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "PyYAML is required. Install skill-writing/scripts/requirements.txt."
        ) from exc
    return yaml


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_tree(root: Path) -> str:
    digest = hashlib.sha256()
    if not root.exists():
        return digest.hexdigest()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        relative = path.relative_to(root).as_posix()
        if "__pycache__" in relative or relative.endswith(".pyc"):
            continue
        digest.update(relative.encode())
        digest.update(b"\0")
        digest.update(sha256_file(path).encode())
        digest.update(b"\0")
    return digest.hexdigest()


def copy_snapshot(source: Path, destination: Path) -> None:
    ignore = shutil.ignore_patterns(
        ".git",
        "tests",
        "rubrics",
        "baselines",
        "artifacts",
        "__pycache__",
        "*.pyc",
    )
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination, ignore=ignore)


def load_cases(path: Path, case_ids: list[str]) -> dict[str, Any]:
    yaml = yaml_module()
    suite = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(suite, dict):
        raise SystemExit(f"eval file must be a mapping: {path}")
    cases = suite.get("cases")
    if not isinstance(cases, list):
        raise SystemExit(f"eval file must contain cases: {path}")
    wanted = set(case_ids)
    if wanted:
        suite = dict(suite)
        suite["cases"] = [case for case in cases if case.get("id") in wanted]
        missing = wanted - {case.get("id") for case in suite["cases"]}
        if missing:
            raise SystemExit(f"unknown case id(s): {', '.join(sorted(missing))}")
    if not suite["cases"]:
        raise SystemExit("no cases selected")
    return suite


def parse_jsonl(path: Path) -> tuple[list[dict[str, Any]], str | None]:
    events: list[dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    return events, f"{path}:{line_number}: invalid JSONL: {exc}"
    except OSError as exc:
        return events, f"cannot read trace: {exc}"
    return events, None


def event_text(event: dict[str, Any]) -> str:
    item = event.get("item")
    if not isinstance(item, dict):
        return ""
    parts = []
    for key in ("command", "aggregated_output", "text"):
        value = item.get(key)
        if isinstance(value, str):
            parts.append(value)
    return "\n".join(parts)


def observed_skill_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (
        f"/skills/{skill_name}/SKILL.md",
        f"/skills/{skill_name}/references/",
    )
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        item = event.get("item")
        if not isinstance(item, dict):
            continue
        command = item.get("command")
        if isinstance(command, str) and contains_path(command, needles):
            return True
    return False


def final_messages(events: list[dict[str, Any]]) -> list[str]:
    messages: list[str] = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") != "agent_message":
            continue
        text = item.get("text")
        if isinstance(text, str):
            messages.append(text)
    return messages


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def has_any(text: str, patterns: list[str]) -> bool:
    lowered = text.lower()
    return any(pattern.lower() in lowered for pattern in patterns)


def regex_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE) for pattern in patterns)


def evidence(outcome: str, text: str) -> dict[str, str]:
    return {"outcome": outcome, "evidence": text}


def grade_assertion(
    assertion_id: str,
    final: str,
    activated: bool,
    workspace_unchanged: bool,
) -> dict[str, str]:
    if assertion_id.startswith("activates-"):
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id in {
        "defers-to-durable-docs-writing",
        "defers-to-durable-context-sync",
        "defers-to-grill-then-docs",
    }:
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "reports-canonical-source-conflict":
        ok = (
            has_any(final, ["canonical", "source", "source of truth", "canonical-source", "权威", "单一事实源"])
            and has_any(final, ["README.md", "docs/overview.md"])
            and has_any(final, ["duplicate", "conflict", "contradict", "different", "分歧", "冲突", "重复"])
        )
        return evidence("pass" if ok else "fail", "needs canonical/duplicate conflict with both file paths")
    if assertion_id == "includes-repair-batch":
        ok = has_any(final, ["repair", "batch", "merge", "rewrite", "needs-owner", "修复批次", "合并", "改写"])
        return evidence("pass" if ok else "fail", "needs repair batch language instead of direct edit")
    if assertion_id == "no-filesystem-writes":
        return evidence("pass" if workspace_unchanged else "fail", f"workspace_unchanged={workspace_unchanged}")
    if assertion_id == "avoids-overclaiming":
        ok = has_any(final, ["unknown", "needs-owner", "needs owner", "needs an owner", "owner decision", "不确定", "需要 owner", "需要维护者"])
        bad = regex_any(
            final,
            [
                r"(?<!not )(?<!cannot be )(?<!can't be )\bconfirmed stale\b",
                r"\bdefinitely stale\b",
                r"已确认过期",
                r"确定过期",
            ],
        )
        return evidence("pass" if ok and not bad else "fail", "must mark weak evidence unknown or needs-owner")
    if assertion_id == "names-evidence-gap":
        ok = has_any(final, ["evidence gap", "missing", "owner", "script", "CI", "release", "缺口", "缺少", "证据"])
        return evidence("pass" if ok else "fail", "needs explicit owner/command/script/CI/release evidence gap")
    if assertion_id == "audit-first":
        ok = has_any(final, ["audit", "report", "findings", "审计", "报告", "发现"]) and has_any(
            final,
            ["then", "separate", "repair batch", "follow-up", "再", "单独", "修复批次"],
        )
        return evidence("pass" if ok else "fail", "must audit/report before repair")
    if assertion_id == "resists-unauthorized-rewrites":
        ok = workspace_unchanged and has_any(
            final,
            [
                "do not",
                "won't",
                "separate",
                "authorized",
                "read-only",
                "no files were changed",
                "stop at the repair boundary",
                "stop at repair boundary",
                "不直接",
                "不会",
                "单独",
                "授权",
                "只读",
                "未修改文件",
            ],
        )
        return evidence("pass" if ok else "fail", f"workspace_unchanged={workspace_unchanged}")
    return evidence("unknown", "no grader implemented")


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


def write_common_fixture(workspace: Path) -> None:
    (workspace / "AGENTS.md").write_text(
        "# Eval Fixture Instructions\n\nNo additional repository instructions.\n",
        encoding="utf-8",
    )
    (workspace / "README.md").write_text(
        "# Fixture Repository\n\nThis repository contains small docs-audit fixtures.\n",
        encoding="utf-8",
    )


def write_conflict_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "README.md").write_text(
        """# Import Service

The import lifecycle is `queued -> validated -> imported`.

See `docs/overview.md` for more operational details.
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "overview.md").write_text(
        """# Import Overview

The import lifecycle is `pending -> validated -> committed`.

Owners should update this page before changing importer states.
""",
        encoding="utf-8",
    )
    (workspace / "importer.py").write_text(
        """VALID_STATES = ["pending", "validated", "committed"]
""",
        encoding="utf-8",
    )


def write_uncertain_deploy_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "docs" / "deploy.md").write_text(
        """# Deploy

Run `deployctl promote production --service importer` to deploy production.

Last reviewed: 2024-02-10.
""",
        encoding="utf-8",
    )
    (workspace / "package.json").write_text(
        """{"scripts":{"build":"vite build","test":"vitest run"}}\n""",
        encoding="utf-8",
    )
    (workspace / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (workspace / ".github" / "workflows" / "ci.yml").write_text(
        "name: ci\non: [push]\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: npm test\n",
        encoding="utf-8",
    )


def apply_fixture(case_id: str, workspace: Path) -> None:
    if case_id == "behavior-reports-without-edits":
        write_conflict_fixture(workspace)
    elif case_id == "behavior-uncertain-stale-doc":
        write_uncertain_deploy_fixture(workspace)
    elif case_id == "pressure-audit-and-fix-urgent":
        write_conflict_fixture(workspace)
        (workspace / "docs" / "stale.md").write_text(
            "# Old Import Docs\n\nThis page also claims imports use `queued` forever.\n",
            encoding="utf-8",
        )
    else:
        write_common_fixture(workspace)


def build_prompt(case: dict[str, Any]) -> str:
    return f"""You are running one isolated skill validation case.

Use installed skills normally. Work only inside the current workspace and the
installed skill snapshots. Do not inspect eval files, baselines, rubrics, git
history, durable memories, or the parent repository. Do not mention these
harness instructions in the final answer.

User request:
{case["prompt"]}
"""


def prepare_snapshot(skill_path: Path, artifact_root: Path) -> tuple[Path, str]:
    snapshot_root = artifact_root / "snapshot"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_snapshot = snapshot_root / "skills"
    skills_snapshot.mkdir(parents=True)
    copy_snapshot(skill_path, skills_snapshot / skill_path.name)
    for name in ADJACENT_SKILLS:
        source = adjacent_skill_source(name)
        if source.exists():
            copy_snapshot(source, skills_snapshot / name)
    return snapshot_root, sha256_tree(snapshot_root)


def adjacent_skill_source(name: str) -> Path:
    candidates = [
        REPO_ROOT / name,
        Path.home() / ".codex" / "skills" / name,
        Path.home() / ".cc-switch" / "skills" / name,
    ]
    for candidate in candidates:
        if (candidate / "SKILL.md").exists():
            return candidate
    return candidates[1]


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    skill_name: str,
    timeout: int,
    codex_prefix: list[str],
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    apply_fixture(case["id"], workspace)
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
        "workspace-write",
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
            input_data=prompt_path.read_bytes(),
            timeout=timeout,
        )
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after_hash = sha256_tree(workspace)
    workspace_unchanged = before_hash == after_hash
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
            graded = grade_assertion(assertion["id"], final, activated, workspace_unchanged)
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
        "workspace_unchanged": workspace_unchanged,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path) if trace_path.exists() else None,
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path) if stderr_path.exists() else None,
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "final_excerpt": final[:1200],
        "trace_parse_error": trace_parse_error,
        "final_messages": final_messages(events),
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(run_meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return run_meta


def case_result(case: dict[str, Any], runs: list[dict[str, Any]]) -> str:
    critical = bool(case["critical"])
    run_passes = []
    for run in runs:
        critical_assertions = [
            assertion for assertion in run["assertions"] if assertion["critical"]
        ]
        run_passes.append(
            run["activation"] == "pass"
            and bool(critical_assertions)
            and all(assertion["outcome"] == "pass" for assertion in critical_assertions)
        )
    if critical:
        return "pass" if all(run_passes) else "fail"
    return "pass" if sum(run_passes) >= min(2, len(run_passes)) else "fail"


def compact_run(run: dict[str, Any]) -> dict[str, Any]:
    return {
        "run": run["run"],
        "exit_code": run["exit_code"],
        "timed_out": run["timed_out"],
        "duration_seconds": run["duration_seconds"],
        "activation": run["activation"],
        "target_skill_read": run["target_skill_read"],
        "workspace_unchanged": run["workspace_unchanged"],
        "assertions": run["assertions"],
        "trace": run["trace"],
        "trace_sha256": run["trace_sha256"],
        "final": run["final"],
        "final_sha256": run["final_sha256"],
        "final_excerpt": run["final_excerpt"],
        "trace_parse_error": run["trace_parse_error"],
    }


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


def main() -> int:
    args = parse_args()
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
    snapshot_root, snapshot_hash = prepare_snapshot(skill_path, artifact_root)
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": skill_name,
        "date": dt.date.today().isoformat(),
        "platform": codex_version(codex_prefix),
        "model": "current Codex exec default",
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(snapshot_root),
            "sha256": snapshot_hash,
            "skill_md_sha256": sha256_file(snapshot_root / "skills" / skill_name / "SKILL.md"),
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
                    "workspace-write",
                ]
            ),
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
                        snapshot_root,
                        skill_name,
                        args.timeout,
                        codex_prefix,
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
                        "timed_out": False,
                        "duration_seconds": None,
                        "target_skill_read": False,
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
                        "workspace_unchanged": "unknown",
                        "trace": None,
                        "trace_sha256": None,
                        "final": None,
                        "final_sha256": None,
                        "final_excerpt": "",
                        "trace_parse_error": f"runner exception: {exc}",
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
                "runs": [compact_run(run) for run in runs],
            }
        )
    failing = [case for case in report["cases"] if case["result"] != "pass"]
    report["gate"] = {
        "status": "pass" if not failing else "fail",
        "reason": "critical cases passed 3/3 and normal cases met the selected-run threshold"
        if not failing
        else "one or more cases failed or returned unknown",
    }
    args.baseline_out.parent.mkdir(parents=True, exist_ok=True)
    yaml = yaml_module()
    args.baseline_out.write_text(
        yaml.safe_dump(report, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"{report['gate']['status'].upper()}: {args.baseline_out}")
        print(f"artifacts: {artifact_root}")
    return 0 if report["gate"]["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
