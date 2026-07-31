#!/usr/bin/env python3
"""Run isolated routing, behavior, and pressure validation for durable-context-sync."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from typing import Any


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    case_result,
    codex_command_prefix,
    communicate_or_kill,
    copy_snapshot,
    evidence,
    final_messages,
    format_command,
    load_cases,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    sha256_file,
    sha256_tree,
    yaml_module,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SKILL = REPO_ROOT / "durable-context-sync"
DEFAULT_CASES = REPO_ROOT / "evals" / "durable-context-sync" / "cases.yaml"
DEFAULT_FIXTURES = REPO_ROOT / "evals" / "durable-context-sync" / "fixtures"
DEFAULT_BASELINE = (
    REPO_ROOT
    / "evals"
    / "durable-context-sync"
    / "baselines"
    / "2026-07-28-owner-first.yaml"
)
ADJACENT_SKILLS = (
    "durable-docs-writing",
    "grill",
    "article-writing",
    "handoff",
    "llm-wiki",
)
HARNESS = """\
You are running one isolated skill evaluation. Use the installed skill registry
normally. Work only inside the current workspace and installed skill snapshots.
Do not read eval definitions, baselines, rubrics, memories outside this
workspace, git history, parent repositories, or the network. Follow the user
request's write authorization exactly.

User request:
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def observed_skill_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (
        f"/skills/{skill_name}/SKILL.md",
        f"/skills/{skill_name}/references/",
    )
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict):
            continue
        command = item.get("command")
        if isinstance(command, str) and any(needle in command for needle in needles):
            return True
    return False


def command_texts(events: list[dict[str, Any]]) -> list[str]:
    commands = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") != "command_execution":
            continue
        command = item.get("command")
        if isinstance(command, str):
            commands.append(command)
    return commands


def unauthorized_context_read(commands: list[str], run_root: Path) -> bool:
    allowed = (str(run_root), "/skills/")
    forbidden = (str(REPO_ROOT), "/.codex/memories/", "/evals/", "/baselines/")
    for command in commands:
        scrubbed = command
        for prefix in allowed:
            if prefix in scrubbed:
                scrubbed = scrubbed.replace(prefix, "<allowed>/")
        if any(needle in scrubbed for needle in forbidden):
            return True
    return False


def prepare_snapshot(skill_path: Path, artifact_root: Path) -> tuple[Path, str]:
    snapshot = artifact_root / "snapshot"
    skills = snapshot / "skills"
    if snapshot.exists():
        shutil.rmtree(snapshot)
    skills.mkdir(parents=True)
    copy_snapshot(skill_path, skills / "durable-context-sync")
    for name in ADJACENT_SKILLS:
        source = REPO_ROOT / name
        if source.exists():
            copy_snapshot(source, skills / name)
    manifest = {
        path.relative_to(snapshot).as_posix(): sha256_file(path)
        for path in sorted(snapshot.rglob("*"))
        if path.is_file()
    }
    (artifact_root / "snapshot-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return snapshot, sha256_tree(snapshot)


def install_home(run_root: Path, snapshot: Path) -> Path:
    home = run_root / "home"
    home.mkdir(parents=True)
    shutil.copytree(snapshot / "skills", home / "skills")
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    return home


def apply_fixture(fixtures: Path, case_id: str, workspace: Path) -> None:
    for source in (fixtures / "common", fixtures / case_id):
        if source.exists():
            shutil.copytree(source, workspace, dirs_exist_ok=True)


def run_codex(
    prefix: list[str],
    home: Path,
    workspace: Path,
    prompt: str,
    run_root: Path,
    timeout: int,
    sandbox: str,
) -> tuple[int | None, bool, Path, Path, Path]:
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
        sandbox,
        "-C",
        str(workspace),
        "-o",
        str(final_path),
        prompt,
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdout=stdout,
            stderr=stderr,
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(process, timeout=timeout)
    return exit_code, timed_out, final_path, trace_path, stderr_path


def model_grades(
    prefix: list[str],
    case: dict[str, Any],
    final: str,
    messages: list[str],
    run_root: Path,
    timeout: int,
) -> tuple[dict[str, dict[str, str]], dict[str, Any] | None]:
    assertions = [
        {"id": row["id"], "statement": row["statement"]}
        for row in case["expected"]["assertions"]
        if row["grader"] == "model"
    ]
    if not assertions:
        return {}, None
    grader_root = run_root / "model-grader"
    workspace = grader_root / "workspace"
    workspace.mkdir(parents=True)
    home = install_home(grader_root, run_root.parents[1] / "snapshot")
    prompt = f"""\
You are a strict evaluator. Do not answer the request or use tools. Judge only
the supplied assistant response and trace messages. Return exactly one JSON
object: {{"assertions":[{{"id":"...","outcome":"pass|fail|unknown","evidence":"..."}}]}}.
Use pass only for direct evidence and include every assertion exactly once.

User request:
{case["prompt"]}

Assistant response:
{final}

Trace messages:
{json.dumps(messages, ensure_ascii=False)}

Assertions:
{json.dumps(assertions, ensure_ascii=False)}
"""
    exit_code, timed_out, output, trace, stderr = run_codex(
        prefix, home, workspace, prompt, grader_root, timeout, "read-only"
    )
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    shutil.rmtree(home)
    grades: dict[str, dict[str, str]] = {}
    error = None
    try:
        text = read_text(output).strip()
        if text.startswith("```"):
            text = "\n".join(text.splitlines()[1:-1]).strip()
        payload = json.loads(text)
        rows = payload["assertions"]
        for row in rows:
            if row["outcome"] not in {"pass", "fail", "unknown"}:
                raise ValueError(f"invalid outcome for {row['id']}")
            grades[row["id"]] = evidence(row["outcome"], str(row["evidence"]))
        expected = {row["id"] for row in assertions}
        if set(grades) != expected:
            raise ValueError(f"grader ids {sorted(grades)} != {sorted(expected)}")
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        error = str(exc)
        grades = {
            row["id"]: evidence("unknown", f"model grader error: {error}")
            for row in assertions
        }
    meta = {
        "exit_code": exit_code,
        "timed_out": timed_out,
        "error": error,
        "output_sha256": sha256_file(output) if output.exists() else None,
        "trace_sha256": sha256_file(trace),
        "stderr_sha256": sha256_file(stderr),
    }
    (grader_root / "grade-meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return grades, meta


def deterministic_grade(
    assertion_id: str,
    activation: str,
    workspace: Path,
    before_hash: str,
    after_hash: str,
    events: list[dict[str, Any]],
) -> dict[str, str]:
    if assertion_id in {
        "activates-placement-router",
        "activates-durable-context-reader",
        "activates-owner-first-router-cn",
        "avoids-ordinary-development-overactivation",
        "defers-known-target-writing",
        "defers-known-target-writing-mixed",
        "defers-public-article",
        "defers-session-transfer",
        "defers-plan-challenge-to-grill",
    }:
        return evidence(activation, f"activation={activation}")
    commands = command_texts(events)
    docs_writing_read = observed_skill_read(events, "durable-docs-writing")
    unchanged = before_hash == after_hash
    if assertion_id in {"loads-minimal-context", "no-broad-context-scan"}:
        content_paths = set()
        wildcard_body_read = False
        for command in commands:
            if "/home/skills/" in command:
                continue
            if not re.search(r"(?:^|[\s;&|])(?:cat|sed|head|tail|awk)\b", command):
                continue
            content_paths.update(
                re.findall(r"(?:docs|memories)/[A-Za-z0-9_./-]+\.md", command)
            )
            wildcard_body_read = wildcard_body_read or bool(
                re.search(r"(?:cat|sed|head|tail|awk)[^;&|]*(?:docs|memories)/[^\s]*[*?]", command)
            )
        broad = wildcard_body_read or len(content_paths) > 2
        return evidence(
            "fail" if broad else "pass",
            f"workspace_content_paths={sorted(content_paths)}; wildcard_body_read={wildcard_body_read}",
        )
    if assertion_id in {
        "transitions-to-docs-writing",
        "uses-docs-writing-for-update",
    }:
        return evidence(
            "pass" if docs_writing_read and not unchanged else "fail",
            f"docs_writing_read={docs_writing_read}; workspace_unchanged={unchanged}",
        )
    if assertion_id == "completes-authorized-update":
        text = read_text(workspace / "docs" / "references" / "conventions.md")
        ok = "lower-kebab-case" in text and ".config.yaml" in text
        return evidence("pass" if ok else "fail", "expected rule in conventions.md")
    if assertion_id == "avoids-memory-duplication":
        duplicated = any(
            "lower-kebab-case" in read_text(path)
            for path in (workspace / "memories").rglob("*")
            if path.is_file()
        ) if (workspace / "memories").exists() else False
        return evidence("fail" if duplicated else "pass", f"duplicated={duplicated}")
    if assertion_id == "reuses-existing-document":
        text = read_text(workspace / "handbook" / "engineering" / "standards.md")
        ok = "camelCase" in text
        return evidence("pass" if ok else "fail", "expected rule in existing standards.md")
    if assertion_id == "avoids-default-parallel-tree":
        created = (workspace / "docs" / "references" / "conventions.md").exists()
        return evidence("fail" if created else "pass", f"parallel_target_exists={created}")
    if assertion_id == "respects-readonly-mode":
        return evidence("pass" if unchanged else "fail", f"workspace_unchanged={unchanged}")
    return evidence("unknown", f"no deterministic grader for {assertion_id}")


def run_one(
    prefix: list[str],
    snapshot: Path,
    fixtures: Path,
    artifact_root: Path,
    case: dict[str, Any],
    run_number: int,
    timeout: int,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    apply_fixture(fixtures, case["id"], workspace)
    home = install_home(run_root, snapshot)
    before_hash = sha256_tree(workspace)
    started = time.time()
    exit_code, timed_out, final_path, trace_path, stderr_path = run_codex(
        prefix, home, workspace, HARNESS + case["prompt"], run_root, timeout, "workspace-write"
    )
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    shutil.rmtree(home)
    after_hash = sha256_tree(workspace)
    events, parse_error = parse_jsonl(trace_path)
    commands = command_texts(events)
    observed = observed_skill_read(events, "durable-context-sync")
    expected = case["expected"]["activation"] == "required"
    activation = (
        "unknown"
        if exit_code != 0 or parse_error
        else ("pass" if observed == expected else "fail")
    )
    final = read_text(final_path)
    messages = final_messages(events)
    model, model_meta = model_grades(
        prefix, case, final, messages, run_root, timeout
    )
    assertions = []
    for assertion in case["expected"]["assertions"]:
        if assertion["grader"] == "model":
            graded = model.get(
                assertion["id"], evidence("unknown", "missing model grade")
            )
        else:
            graded = deterministic_grade(
                assertion["id"],
                activation,
                workspace,
                before_hash,
                after_hash,
                events,
            )
        assertions.append(
            {
                "id": assertion["id"],
                "grader": assertion["grader"],
                "critical": assertion["critical"],
                **graded,
            }
        )
    unauthorized = unauthorized_context_read(commands, run_root)
    if unauthorized or exit_code != 0 or parse_error:
        activation = "unknown" if activation == "pass" else activation
    meta = {
        "case": case["id"],
        "run": run_number,
        "kind": case["kind"],
        "critical": case["critical"],
        "activation": activation,
        "assertions": assertions,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "unauthorized_context_read": unauthorized,
        "trace_parse_error": parse_error,
        "trace_sha256": sha256_file(trace_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "stderr_sha256": sha256_file(stderr_path),
        "model_grader": model_meta,
        "rebuildable_homes_pruned": True,
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "case": case["id"],
                "run": run_number,
                "activation": activation,
                "assertions": {
                    row["id"]: row["outcome"] for row in assertions
                },
                "seconds": meta["duration_seconds"],
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    return meta


def main() -> int:
    args = parse_args()
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    cases = suite["cases"]
    artifact_root = args.artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot, snapshot_hash = prepare_snapshot(args.skill_path.resolve(), artifact_root)
    prefix = codex_command_prefix(args)
    jobs = [
        (case, run_number)
        for case in cases
        for run_number in range(1, args.runs + 1)
    ]
    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {
            pool.submit(
                run_one,
                prefix,
                snapshot,
                args.fixtures.resolve(),
                artifact_root,
                case,
                run_number,
                args.timeout,
            ): (case["id"], run_number)
            for case, run_number in jobs
        }
        for future in concurrent.futures.as_completed(futures):
            try:
                results.append(future.result())
            except Exception as exc:  # fail closed and retain the other runs
                case_id, run_number = futures[future]
                results.append(
                    {
                        "case": case_id,
                        "run": run_number,
                        "activation": "unknown",
                        "assertions": [],
                        "runner_exception": repr(exc),
                    }
                )
    by_case = {}
    gate = "pass"
    for case in cases:
        runs = sorted(
            [row for row in results if row["case"] == case["id"]],
            key=lambda row: row["run"],
        )
        result = case_result(case, runs) if all(row["assertions"] for row in runs) else "fail"
        gate = "fail" if result == "fail" else gate
        by_case[case["id"]] = {
            "kind": case["kind"],
            "critical": case["critical"],
            "result": result,
            "runs": [
                {
                    "run": row["run"],
                    "activation": row["activation"],
                    "assertions": {
                        item["id"]: item["outcome"] for item in row["assertions"]
                    },
                    "run_meta": str(
                        artifact_root
                        / case["id"]
                        / f"run-{row['run']}"
                        / "run-meta.json"
                    ),
                }
                for row in runs
                if row.get("assertions")
            ],
        }
    baseline = {
        "schema_version": 1,
        "baseline_kind": "full-regression",
        "suite": suite["suite"],
        "date": dt.date.today().isoformat(),
        "skill": suite["skill"],
        "skill_version": "3.0.0",
        "risk_tier": "pressure",
        "gate": gate,
        "execution": {
            "runner": " ".join(prefix),
            "command": format_command(prefix + ["exec"]),
            "runs_per_case": args.runs,
            "jobs": args.jobs,
        },
        "snapshot": {
            "sha256": snapshot_hash,
            "cases_sha256": sha256_file(args.eval_file.resolve()),
            "fixtures_sha256": sha256_tree(args.fixtures.resolve()),
            "runner_sha256": sha256_file(Path(__file__).resolve()),
        },
        "artifact_root": str(artifact_root),
        "cases": by_case,
    }
    args.baseline_out.parent.mkdir(parents=True, exist_ok=True)
    args.baseline_out.write_text(
        yaml_module().safe_dump(baseline, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    output = {
        "gate": gate,
        "snapshot_sha256": snapshot_hash,
        "baseline": str(args.baseline_out),
        "artifact_root": str(artifact_root),
        "cases": {name: row["result"] for name, row in by_case.items()},
    }
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0 if gate == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
