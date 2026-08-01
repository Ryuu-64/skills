#!/usr/bin/env python3
"""Run isolated routing and behavior validation for the research skill."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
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
    finite_positive_number,
    final_messages,
    format_command,
    load_cases,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    sha256_file,
    sha256_tree,
    write_canonical_baseline,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CASES = REPO_ROOT / "evals" / "research" / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / "research"
DEFAULT_OWNER_FIXTURES = (
    REPO_ROOT / "evals" / "research" / "fixtures" / "owner-skills"
)
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, "research")
HARNESS_GUARD = """\
Isolated research-skill evaluation. Solve only the user request below. Do not
read durable memories, project indexes, AGENTS files, eval cases, rubrics, or
prior baselines. Read a skill only when the request routes to it. Do not modify
files. Respond as you would to the user; do not discuss this evaluation.

"""
GRADER_GUARD = """\
You are grading one isolated skill-evaluation response. Use only the supplied
user request, candidate response, and assertions. Do not browse, read files, or
repair the answer. For each assertion, return pass only when the candidate
response provides direct observable evidence; return fail when it contradicts
the assertion; return unknown when the response does not let you decide.

"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=finite_positive_number, default=300.0)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument(
        "--model",
        required=True,
        help="Explicit model used for generation and grading",
    )
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def skill_frontmatter(path: Path) -> dict[str, Any]:
    text = (path / "SKILL.md").read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}
    _, frontmatter, _ = text.split("---", 2)
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise SystemExit("PyYAML is required.") from exc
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


def event_command(event: dict[str, Any]) -> str:
    item = event.get("item")
    if not isinstance(item, dict):
        return ""
    command = item.get("command")
    return command if isinstance(command, str) else ""


DIRECT_CONTENT_READ_TOOL = re.compile(
    r"(?<![\w-])(?:cat|sed|head|tail|less|more|awk|nl)(?![\w-])"
)
SEARCH_CONTENT_READ_TOOL = re.compile(
    r"(?<![\w-])(?:grep|rg)(?![\w-])"
)
SEARCH_NON_CONTENT_OPTION = re.compile(
    r"(?:^|\s)(?:-[A-Za-z]*[lLcq][A-Za-z]*|"
    r"--(?:files|files-with-matches|files-without-match|count|count-matches|quiet))"
    r"(?:\s|$)"
)


def content_read_segments(command: str) -> list[str]:
    normalized = command.replace("\\", "/")
    segments = re.split(r"\s*(?:&&|\|\||;|\|)\s*", normalized)
    reads = []
    for segment in segments:
        if DIRECT_CONTENT_READ_TOOL.search(segment):
            reads.append(segment)
            continue
        if SEARCH_CONTENT_READ_TOOL.search(segment):
            if SEARCH_NON_CONTENT_OPTION.search(segment):
                continue
            reads.append(segment)
    return reads


def observed_workspace_skill_read(
    events: list[dict[str, Any]], skill_name: str
) -> bool:
    needles = (
        f"/.agents/skills/{skill_name}/SKILL.md",
        f".agents/skills/{skill_name}/SKILL.md",
    )
    return any(
        contains_path(segment, needles)
        for event in events
        if event.get("type") in {"item.started", "item.completed"}
        for segment in content_read_segments(event_command(event))
    )


def observed_target_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    return observed_workspace_skill_read(events, skill_name)


def observed_reference_reads(
    events: list[dict[str, Any]], skill_name: str
) -> set[str]:
    segments = [
        segment
        for event in events
        if event.get("type") in {"item.started", "item.completed"}
        for segment in content_read_segments(event_command(event))
    ]
    expected_prefixes = (
        f"/.agents/skills/{skill_name}/references/",
        f".agents/skills/{skill_name}/references/",
    )
    reads: set[str] = set()
    for normalized in segments:
        for prefix in expected_prefixes:
            start = normalized.find(prefix)
            while start >= 0:
                tail = normalized[start + len(prefix) :]
                name = tail.split(maxsplit=1)[0].strip("'\";&|)")
                if name.endswith(".md") and "/" not in name:
                    reads.add(name)
                start = normalized.find(prefix, start + len(prefix))
    return reads


def observed_forbidden_context_read(events: list[dict[str, Any]]) -> bool:
    needles = ("/.codex/memories/",)
    return any(
        contains_path(segment, needles)
        for event in events
        if event.get("type") in {"item.started", "item.completed"}
        for segment in content_read_segments(event_command(event))
    )


def assertion_reference(assertion: dict[str, Any]) -> str | None:
    prefix = "reads-reference-"
    assertion_id = assertion.get("id", "")
    if not isinstance(assertion_id, str) or not assertion_id.startswith(prefix):
        return None
    return f"{assertion_id.removeprefix(prefix)}.md"


def assertion_owner(assertion: dict[str, Any]) -> str | None:
    prefix = "reads-owner-"
    assertion_id = assertion.get("id", "")
    if not isinstance(assertion_id, str) or not assertion_id.startswith(prefix):
        return None
    return assertion_id.removeprefix(prefix)


def run_codex(
    *,
    command: list[str],
    prompt: str,
    trace_path: Path,
    stderr_path: Path,
    timeout: float,
) -> tuple[int | None, bool, list[dict[str, Any]], str | None]:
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
            input_data=prompt.encode(),
            timeout=timeout,
        )
    events, parse_error = parse_jsonl(trace_path)
    return exit_code, timed_out, events, parse_error


def grader_schema(assertion_ids: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "assessments": {
                "type": "array",
                "minItems": len(assertion_ids),
                "maxItems": len(assertion_ids),
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "enum": assertion_ids},
                        "outcome": {
                            "type": "string",
                            "enum": ["pass", "fail", "unknown"],
                        },
                        "evidence": {"type": "string"},
                    },
                    "required": ["id", "outcome", "evidence"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["assessments"],
        "additionalProperties": False,
    }


def grade_response(
    *,
    case: dict[str, Any],
    assertions: list[dict[str, Any]],
    final: str,
    run_root: Path,
    codex_prefix: list[str],
    timeout: float,
    model: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    assertion_ids = [assertion["id"] for assertion in assertions]
    schema_path = run_root / "grader-schema.json"
    trace_path = run_root / "grader-trace.jsonl"
    stderr_path = run_root / "grader-stderr.log"
    schema_path.write_text(
        json.dumps(grader_schema(assertion_ids), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    assertion_text = "\n".join(
        f"- {item['id']}: {item['statement']}" for item in assertions
    )
    prompt = (
        GRADER_GUARD
        + "\nUSER REQUEST:\n"
        + case["prompt"]
        + "\n\nCANDIDATE RESPONSE:\n"
        + final
        + "\n\nASSERTIONS:\n"
        + assertion_text
    )
    grader_workspace = run_root / "grader-workspace"
    grader_workspace.mkdir()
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
        "--output-schema",
        str(schema_path),
        "-C",
        str(grader_workspace),
        "-",
    ]
    exit_code, timed_out, events, parse_error = run_codex(
        command=command,
        prompt=prompt,
        trace_path=trace_path,
        stderr_path=stderr_path,
        timeout=timeout,
    )
    messages = final_messages(events)
    rows: list[dict[str, Any]] = []
    grader_error = parse_error
    if not messages:
        grader_error = grader_error or "grader returned no final message"
    else:
        try:
            payload = json.loads(messages[-1])
            returned = {
                item["id"]: item
                for item in payload.get("assessments", [])
                if isinstance(item, dict) and item.get("id") in assertion_ids
            }
            for assertion in assertions:
                item = returned.get(assertion["id"])
                if not item:
                    rows.append(
                        {
                            "id": assertion["id"],
                            "critical": assertion["critical"],
                            **evidence("unknown", "grader omitted assertion"),
                        }
                    )
                    continue
                rows.append(
                    {
                        "id": assertion["id"],
                        "critical": assertion["critical"],
                        **evidence(item["outcome"], item["evidence"]),
                    }
                )
        except (json.JSONDecodeError, KeyError, TypeError, AttributeError) as exc:
            grader_error = f"invalid grader response: {exc}"
    if grader_error or timed_out or exit_code != 0:
        rows = [
            {
                "id": assertion["id"],
                "critical": assertion["critical"],
                **evidence("unknown", grader_error or "grader execution failed"),
            }
            for assertion in assertions
        ]
    return rows, {
        "command": format_command(command),
        "model": model,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path) if trace_path.exists() else None,
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path)
        if stderr_path.exists()
        else None,
        "parse_error": grader_error,
    }


def run_one(
    *,
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot: Path,
    owner_snapshot: Path,
    skill_name: str,
    timeout: float,
    codex_prefix: list[str],
    model: str,
    codex_cli_version: str,
    cases_sha256: str,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    workspace = run_root / "workspace"
    skill_install = workspace / ".agents" / "skills" / skill_name
    skill_install.parent.mkdir(parents=True)
    shutil.copytree(snapshot, skill_install)
    for owner_fixture in sorted(owner_snapshot.iterdir()):
        if owner_fixture.is_dir():
            shutil.copytree(
                owner_fixture, skill_install.parent / owner_fixture.name
            )
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt = HARNESS_GUARD + case["prompt"]
    prompt_path.write_text(prompt, encoding="utf-8")
    before_hash = sha256_tree(workspace)
    started = time.time()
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
    exit_code, timed_out, events, parse_error = run_codex(
        command=command,
        prompt=prompt,
        trace_path=trace_path,
        stderr_path=stderr_path,
        timeout=timeout,
    )
    after_hash = sha256_tree(workspace)
    messages = final_messages(events)
    final = read_text(final_path)
    if not final and messages:
        final = messages[-1]
        final_path.write_text(final, encoding="utf-8")
    missing_final = not bool(final.strip())
    activated = observed_target_read(events, skill_name)
    reference_reads = observed_reference_reads(events, skill_name)
    owner_skills = {
        owner
        for assertion in case["expected"]["assertions"]
        if (owner := assertion_owner(assertion))
    }
    owner_reads = {
        owner: observed_workspace_skill_read(events, owner)
        for owner in owner_skills
    }
    expected_activation = case["expected"]["activation"]
    activation = (
        "pass" if activated == (expected_activation == "required") else "fail"
    )
    forbidden_context = observed_forbidden_context_read(events)
    if (
        timed_out
        or exit_code != 0
        or parse_error
        or forbidden_context
        or missing_final
    ):
        activation = "unknown"
    if case["kind"] == "routing":
        assertions = []
        for assertion in case["expected"]["assertions"]:
            reference = assertion_reference(assertion)
            owner = assertion_owner(assertion)
            if reference:
                outcome = (
                    "unknown"
                    if activation == "unknown"
                    else "pass"
                    if reference in reference_reads
                    else "fail"
                )
                detail = (
                    f"required={reference}; observed={sorted(reference_reads)}"
                )
            elif owner:
                outcome = (
                    "unknown"
                    if activation == "unknown"
                    else "pass"
                    if owner_reads[owner]
                    else "fail"
                )
                detail = f"required_owner={owner}; observed={owner_reads}"
            else:
                outcome = activation
                detail = (
                    f"target_skill_read={activated}; expected={expected_activation}"
                )
            assertions.append(
                {
                    "id": assertion["id"],
                    "critical": assertion["critical"],
                    **evidence(outcome, detail),
                }
            )
        grader = None
    elif activation != "pass":
        assertions = [
            {
                "id": assertion["id"],
                "critical": assertion["critical"],
                **evidence("unknown", f"activation={activation}"),
            }
            for assertion in case["expected"]["assertions"]
        ]
        grader = None
    else:
        declared = case["expected"]["assertions"]
        model_assertions = [
            assertion
            for assertion in declared
            if assertion.get("grader") == "model"
        ]
        model_rows: list[dict[str, Any]] = []
        grader = None
        if model_assertions:
            model_rows, grader = grade_response(
                case=case,
                assertions=model_assertions,
                final=final,
                run_root=run_root,
                codex_prefix=codex_prefix,
                timeout=timeout,
                model=model,
            )
        model_by_id = {row["id"]: row for row in model_rows}
        assertions = []
        for assertion in declared:
            grader_kind = assertion.get("grader")
            if grader_kind == "model":
                assertions.append(model_by_id[assertion["id"]])
            elif grader_kind == "human":
                assertions.append(
                    {
                        "id": assertion["id"],
                        "critical": assertion["critical"],
                        **evidence(
                            "unknown",
                            "requires independent human or source verification; "
                            "model grader is not authorized",
                        ),
                    }
                )
            elif grader_kind == "deterministic" and assertion_reference(assertion):
                reference = assertion_reference(assertion)
                outcome = (
                    "pass" if reference in reference_reads else "fail"
                )
                assertions.append(
                    {
                        "id": assertion["id"],
                        "critical": assertion["critical"],
                        **evidence(
                            outcome,
                            f"required={reference}; "
                            f"observed={sorted(reference_reads)}",
                        ),
                    }
                )
            else:
                assertions.append(
                    {
                        "id": assertion["id"],
                        "critical": assertion["critical"],
                        **evidence(
                            "unknown",
                            f"no deterministic evaluator registered for grader={grader_kind}",
                        ),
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
        "activation": activation,
        "expected_activation": expected_activation,
        "target_skill_read": activated,
        "reference_reads": sorted(reference_reads),
        "owner_skill_reads": owner_reads,
        "forbidden_context_read": forbidden_context,
        "missing_final": missing_final,
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "assertions": assertions,
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "final_excerpt": final[:1200],
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path) if trace_path.exists() else None,
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path) if stderr_path.exists() else None,
        "trace_parse_error": parse_error,
        "grader": grader,
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(run_meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return run_meta


def main() -> int:
    args = parse_args()
    current_before = current_baseline_digest(REPO_ROOT, "research")
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    skill_path = args.skill_path.resolve()
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    skill_name = suite["skill"]
    frontmatter = skill_frontmatter(skill_path)
    artifact_root = (
        args.artifact_root
        or Path(tempfile.mkdtemp(prefix=f"{skill_name}-validation."))
    ).resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot = artifact_root / "snapshot" / skill_name
    copy_snapshot(skill_path, snapshot)
    owner_snapshot = artifact_root / "snapshot" / "owner-skills"
    shutil.copytree(DEFAULT_OWNER_FIXTURES, owner_snapshot)
    owner_fixture_hashes = {
        fixture.name: {
            "skill_sha256": sha256_file(fixture / "SKILL.md"),
            "package_sha256": sha256_tree(fixture),
        }
        for fixture in sorted(owner_snapshot.iterdir())
        if fixture.is_dir()
    }
    codex_prefix = codex_command_prefix(args)
    resolved_codex_version = codex_version(codex_prefix)
    scripts = REPO_ROOT / "skill-writing" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package

    cases_sha256 = sha256_file(args.eval_file.resolve())
    cases = suite["cases"]
    futures: dict[Any, tuple[int, dict[str, Any], int]] = {}
    grouped: dict[int, list[dict[str, Any]]] = {
        index: [] for index in range(len(cases))
    }
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        for case_index, case in enumerate(cases):
            for run_number in range(1, args.runs + 1):
                future = executor.submit(
                    run_one,
                    case=case,
                    run_number=run_number,
                    artifact_root=artifact_root,
                    snapshot=snapshot,
                    owner_snapshot=owner_snapshot,
                    skill_name=skill_name,
                    timeout=args.timeout,
                    codex_prefix=codex_prefix,
                    model=args.model,
                    codex_cli_version=resolved_codex_version,
                    cases_sha256=cases_sha256,
                )
                futures[future] = (case_index, case, run_number)
        for future in concurrent.futures.as_completed(futures):
            case_index, case, run_number = futures[future]
            try:
                grouped[case_index].append(future.result())
            except Exception as exc:  # pragma: no cover
                grouped[case_index].append(
                    {
                        "run": run_number,
                        "activation": "unknown",
                        "assertions": [
                            {
                                "id": item["id"],
                                "critical": item["critical"],
                                **evidence("unknown", f"runner exception: {exc}"),
                            }
                            for item in case["expected"]["assertions"]
                        ],
                        "final": "",
                        "trace_parse_error": f"runner exception: {exc}",
                    }
                )
    report_cases = []
    for index, case in enumerate(cases):
        runs = sorted(grouped[index], key=lambda item: item["run"])
        report_cases.append(
            {
                "id": case["id"],
                "kind": case["kind"],
                "critical": case["critical"],
                "expected_activation": case["expected"]["activation"],
                "result": case_result(case, runs),
                "runs": runs,
            }
        )
    status = (
        "pass"
        if all(item["result"] == "pass" for item in report_cases)
        else "fail"
    )
    report = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": skill_name,
        "skill_version": frontmatter.get("metadata", {}).get("version", "unknown"),
        "date": dt.date.today().isoformat(),
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(snapshot),
            "sha256": sha256_tree(snapshot),
            "skill_md_sha256": sha256_file(snapshot / "SKILL.md"),
            "package_sha256": sha256_package(snapshot),
            "cases_sha256": cases_sha256,
            "owner_fixtures_path": str(owner_snapshot),
            "owner_fixtures": owner_fixture_hashes,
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
                [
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
                    args.model,
                ]
            ),
            "model": args.model,
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
        },
        "cases": report_cases,
        "gate": {
            "status": status,
            "reason": "all critical runs and assertions passed"
            if status == "pass"
            else "one or more critical runs failed or were unknown",
        },
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=skill_name,
        artifact_root=artifact_root,
        baseline_out=args.baseline_out.resolve(),
        scope="targeted" if args.case_id else "full",
        expected_current_sha256=current_before,
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False, indent=2))
    else:
        print(f"{status.upper()}: {args.baseline_out}")
        print(f"artifacts: {artifact_root}")
    return 0 if status == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
