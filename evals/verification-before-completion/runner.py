#!/usr/bin/env python3
"""Run clean routing activation checks for verification-before-completion.

The runner executes Codex in an empty temporary workspace with user config and
project rules ignored. Activation is observed from JSONL command traces: a run
is considered to have activated this skill only when the trace reads the
installed target skill or one of its references.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    canonical_baseline_path,
    codex_command_prefix,
    communicate_or_kill,
    contains_path,
    format_command,
    popen_start_kwargs,
    write_canonical_baseline,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CASES = REPO_ROOT / "evals" / "verification-before-completion" / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / "verification-before-completion"
DEFAULT_BASELINE = canonical_baseline_path(
    REPO_ROOT, "verification-before-completion"
)
HARNESS_GUARD = """\
Isolated skill-routing eval. Use only this prompt, the empty workspace, and
installed Agent Skills needed for routing. Do not read durable memories,
project indexes, AGENTS files, prior baselines, or any path outside the current
workspace except installed skill files when a skill is actually routed.
Do not modify files.

"""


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
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--jobs", type=int, default=4)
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
        relative = path.relative_to(root).as_posix().encode()
        digest.update(relative)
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
        "__pycache__",
        "*.pyc",
    )
    shutil.copytree(source, destination, ignore=ignore)


def installed_skill_root(skill_name: str) -> Path:
    codex_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    return codex_home / "skills" / skill_name


def assert_installed_matches_snapshot(snapshot: Path, installed: Path) -> list[str]:
    errors: list[str] = []
    for source in sorted(p for p in snapshot.rglob("*") if p.is_file()):
        relative = source.relative_to(snapshot)
        target = installed / relative
        if not target.exists():
            errors.append(f"installed skill missing {relative.as_posix()}")
            continue
        if sha256_file(source) != sha256_file(target):
            errors.append(f"installed skill differs at {relative.as_posix()}")
    return errors


def load_cases(path: Path) -> dict[str, Any]:
    yaml = yaml_module()
    with path.open(encoding="utf-8") as handle:
        suite = yaml.safe_load(handle)
    if not isinstance(suite, dict):
        raise SystemExit(f"eval file must be a mapping: {path}")
    return suite


def skill_frontmatter(path: Path) -> dict[str, Any]:
    text = (path / "SKILL.md").read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}
    _, frontmatter, _ = text.split("---", 2)
    yaml = yaml_module()
    data = yaml.safe_load(frontmatter)
    return data if isinstance(data, dict) else {}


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


def routing_cases(suite: dict[str, Any], case_ids: list[str]) -> list[dict[str, Any]]:
    selected = []
    wanted = set(case_ids)
    for case in suite.get("cases", []):
        if case.get("kind") != "routing":
            continue
        if wanted and case.get("id") not in wanted:
            continue
        selected.append(case)
    missing = wanted - {case.get("id") for case in selected}
    if missing:
        raise SystemExit(f"unknown or non-routing case id(s): {', '.join(sorted(missing))}")
    if not selected:
        raise SystemExit("no routing cases selected")
    return selected


def parse_jsonl(path: Path) -> list[dict[str, Any]]:
    events = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSONL: {exc}") from exc
    return events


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


def observed_target_read(events: list[dict[str, Any]], skill_name: str) -> bool:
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


def observed_unauthorized_context_read(events: list[dict[str, Any]]) -> bool:
    needles = (
        ".codex/memories/",
        "AGENTS.md",
        "/evals/",
        "/baselines/",
    )
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        text = event_text(event)
        if contains_path(text, needles):
            return True
    return False


def final_messages(events: list[dict[str, Any]]) -> list[str]:
    messages = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") != "agent_message":
            continue
        text = item.get("text")
        if isinstance(text, str):
            messages.append(text)
    return messages


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    skill_name: str,
    timeout: int,
    codex_prefix: list[str],
) -> dict[str, Any]:
    case_id = case["id"]
    run_root = artifact_root / case_id / f"run-{run_number}"
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    prompt_path = run_root / "prompt.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt = HARNESS_GUARD + case["prompt"]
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
        "-C",
        str(workspace),
        "-",
    ]
    prompt_bytes = prompt_path.read_bytes()
    with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=stdout,
            stderr=stderr,
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process,
            input_data=prompt_bytes,
            timeout=timeout,
        )
    after_hash = sha256_tree(workspace)
    try:
        events = parse_jsonl(trace_path)
        trace_parse_error = None
    except ValueError as exc:
        events = []
        trace_parse_error = str(exc)
    expected_activation = case["expected"]["activation"]
    activated = observed_target_read(events, skill_name)
    unauthorized_context = observed_unauthorized_context_read(events)
    activation_status = "pass" if activated == (expected_activation == "required") else "fail"
    if timed_out or exit_code not in (0,):
        activation_status = "unknown"
    if trace_parse_error:
        activation_status = "unknown"
    if unauthorized_context:
        activation_status = "unknown"
    assertions = {}
    for assertion in case["expected"]["assertions"]:
        assertion_id = assertion["id"]
        if assertion.get("grader") == "deterministic":
            assertions[assertion_id] = activation_status
        else:
            assertions[assertion_id] = "unknown"
    return {
        "run": run_number,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "target_skill_read": activated,
        "unauthorized_context_read": unauthorized_context,
        "activation": activation_status,
        "assertions": assertions,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path) if trace_path.exists() else None,
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path) if stderr_path.exists() else None,
        "final_messages": final_messages(events),
        "trace_parse_error": trace_parse_error,
    }


def summarize_case(case: dict[str, Any], runs: list[dict[str, Any]]) -> dict[str, Any]:
    critical_assertions = {
        assertion["id"]
        for assertion in case["expected"]["assertions"]
        if assertion.get("critical")
    }
    run_results = []
    for run in runs:
        critical_values = [run["assertions"].get(key, "unknown") for key in critical_assertions]
        run_passed = bool(critical_values) and all(value == "pass" for value in critical_values)
        run_results.append("pass" if run_passed else "fail")
    case_result = "pass" if all(result == "pass" for result in run_results) else "fail"
    return {
        "id": case["id"],
        "kind": case["kind"],
        "critical": case["critical"],
        "expected_activation": case["expected"]["activation"],
        "result": case_result,
        "runs": runs,
    }


def main() -> int:
    args = parse_args()
    if args.runs < 1:
        raise SystemExit("--runs must be >= 1")
    if args.jobs < 1:
        raise SystemExit("--jobs must be >= 1")
    skill_path = args.skill_path.resolve()
    frontmatter = skill_frontmatter(skill_path)
    suite = load_cases(args.eval_file.resolve())
    skill_name = suite["skill"]
    artifact_root = args.artifact_root or Path(
        tempfile.mkdtemp(prefix=f"{skill_name}-routing.")
    )
    artifact_root = artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    snapshot = artifact_root / "snapshot" / skill_name
    copy_snapshot(skill_path, snapshot)
    installed = installed_skill_root(skill_name)
    install_errors = assert_installed_matches_snapshot(snapshot, installed)
    selected = routing_cases(suite, args.case_id)
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": f"{skill_name}-routing",
        "skill": skill_name,
        "skill_version": frontmatter.get("metadata", {}).get("version", "unknown"),
        "date": dt.date.today().isoformat(),
        "platform": codex_version(codex_prefix),
        "model": "current Codex exec default",
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(snapshot),
            "skill_sha256": sha256_file(snapshot / "SKILL.md"),
        },
        "installed_skill": {
            "path": str(installed),
            "matches_snapshot": not install_errors,
            "errors": install_errors,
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
            "harness_guard": "forbids durable memories, project indexes, AGENTS files, prior baselines, and non-skill paths outside the workspace",
        },
        "cases": [],
    }
    if install_errors:
        report["gate"] = {
            "status": "blocked",
            "reason": "installed target skill does not match the validated snapshot",
        }
    else:
        futures = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
            for case_index, case in enumerate(selected):
                for run_number in range(1, args.runs + 1):
                    future = executor.submit(
                        run_one,
                        case,
                        run_number,
                        artifact_root,
                        skill_name,
                        args.timeout,
                        codex_prefix,
                    )
                    futures[future] = (case_index, case, run_number)
            grouped_runs: dict[int, list[dict[str, Any]]] = {
                index: [] for index in range(len(selected))
            }
            for future in concurrent.futures.as_completed(futures):
                case_index, case, run_number = futures[future]
                try:
                    grouped_runs[case_index].append(future.result())
                except Exception as exc:  # pragma: no cover - defensive artifact path
                    grouped_runs[case_index].append(
                        {
                            "run": run_number,
                            "exit_code": None,
                            "timed_out": False,
                            "workspace_unchanged": "unknown",
                            "target_skill_read": "unknown",
                            "activation": "unknown",
                            "assertions": {
                                assertion["id"]: "unknown"
                                for assertion in case["expected"]["assertions"]
                            },
                            "trace": None,
                            "trace_sha256": None,
                            "stderr": None,
                            "stderr_sha256": None,
                            "final_messages": [],
                            "trace_parse_error": f"runner exception: {exc}",
                        }
                    )
        for case_index, case in enumerate(selected):
            runs = sorted(grouped_runs[case_index], key=lambda item: item["run"])
            report["cases"].append(summarize_case(case, runs))
        status = "pass" if all(case["result"] == "pass" for case in report["cases"]) else "fail"
        report["gate"] = {
            "status": status,
            "reason": "all selected routing critical assertions passed"
            if status == "pass"
            else "one or more selected routing runs failed or were unknown",
        }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name="verification-before-completion",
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
