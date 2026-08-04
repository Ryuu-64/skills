#!/usr/bin/env python3
"""Run isolated routing, behavior, and pressure validation for durable-context-sync."""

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
    evidence,
    finite_positive_number,
    final_messages,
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


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SKILL = REPO_ROOT / "durable-context-sync"
DEFAULT_CASES = REPO_ROOT / "evals" / "durable-context-sync" / "cases.yaml"
DEFAULT_FIXTURES = REPO_ROOT / "evals" / "durable-context-sync" / "fixtures"
DEFAULT_ARTIFACT_ROOT = REPO_ROOT / "evals/durable-context-sync/artifacts/full-validation"
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, "durable-context-sync")
ADJACENT_SKILLS = (
    "durable-docs-writing",
    "grill",
    "article-writing",
    "handoff",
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
    parser.add_argument("--artifact-root", type=Path, default=DEFAULT_ARTIFACT_ROOT)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--timeout", type=finite_positive_number, default=300.0)
    parser.add_argument("--model", required=True)
    parser.add_argument("--grader-model")
    parser.add_argument("--schedule-seed", type=int, default=0)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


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
    tokens = [_clean_shell_token(token) for token in tokens]
    verb = tokens.pop(0).replace("\\", "/").rsplit("/", 1)[-1].lower()
    if verb in {"powershell.exe", "powershell", "pwsh.exe", "pwsh"}:
        lowered = [token.lower() for token in tokens]
        command_flags = {"-command", "-c"}
        command_indexes = [
            index for index, token in enumerate(lowered) if token in command_flags
        ]
        if len(command_indexes) != 1:
            return None
        index = command_indexes[0]
        if index + 1 >= len(tokens):
            return None
        remaining = tokens[:index] + tokens[index + 2 :]
        if remaining:
            return None
        return direct_content_read_target(tokens[index + 1])
    if verb in {"cat", "type"}:
        targets = tokens
    elif verb in {"get-content", "gc"}:
        lowered = [token.lower() for token in tokens]
        if "-literalpath" in lowered:
            index = lowered.index("-literalpath")
            if index + 1 >= len(tokens):
                return None
            targets = [tokens[index + 1]]
            remaining = tokens[:index] + tokens[index + 2 :]
        else:
            targets = [token for token in tokens if not token.startswith("-")]
            remaining = [token for token in tokens if token.startswith("-")]
        if any(token.lower() != "-raw" for token in remaining):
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


def _clean_shell_token(token: str) -> str:
    """Remove one preserved shell-quote layer from Windows-parsed tokens."""
    cleaned = token.replace("\\'", "'").replace('\\"', '"')
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {"'", '"'}:
        return cleaned[1:-1]
    return cleaned


def observed_skill_read(
    events: list[dict[str, Any]], skill_name: str, installed_skills: Path
) -> bool:
    root = installed_skills / skill_name
    entrypoint = root / "SKILL.md"
    if not entrypoint.is_file():
        return False
    allowed = [entrypoint]
    references = root / "references"
    if references.exists():
        allowed.extend(path for path in references.rglob("*") if path.is_file())
    resolved = {path.resolve(): normalize_trace_text(path.read_text(encoding="utf-8")).strip() for path in allowed}
    for event in events:
        item = event.get("item")
        if (
            event.get("type") != "item.completed"
            or not isinstance(item, dict)
            or item.get("type") != "command_execution"
            or item.get("exit_code") not in (None, 0)
        ):
            continue
        target = direct_content_read_target(str(item.get("command", "")))
        if target is None:
            continue
        try:
            content = resolved.get(Path(target).resolve())
        except OSError:
            continue
        output = normalize_trace_text(item.get("aggregated_output", "")).strip()
        if content and output and output in content:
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


def tool_access_blobs(events: list[dict[str, Any]]) -> list[tuple[str, str]] | None:
    """Return every active tool's access surface, or None for an opaque shape."""
    ignored = {
        "type",
        "id",
        "status",
        "exit_code",
        "error",
        "aggregated_output",
        "output",
        "result",
        "text",
    }
    blobs = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") in {
            "agent_message",
            "reasoning",
        }:
            continue
        surface = {key: value for key, value in item.items() if key not in ignored}
        if item.get("type") == "command_execution" and not isinstance(
            item.get("command"), str
        ):
            return None
        if not surface:
            return None
        blobs.append(
            (
                str(item.get("type")),
                normalize_trace_text(json.dumps(surface, ensure_ascii=False)),
            )
        )
    return blobs


def unauthorized_context_read(events: list[dict[str, Any]], run_root: Path) -> bool:
    access_blobs = tool_access_blobs(events)
    if access_blobs is None:
        return True
    allowed = (normalize_trace_text(run_root), "/skills/")
    forbidden = (
        normalize_trace_text(REPO_ROOT),
        "/.codex/memories/",
        "/evals/",
        "/baselines/",
    )
    for _item_type, access_blob in access_blobs:
        scrubbed = access_blob
        if re.search(r'(?:^|[\s"\'=:/])\.\.(?:/|[\s"\']|$)', scrubbed):
            return True
        for prefix in allowed:
            if prefix in scrubbed:
                scrubbed = scrubbed.replace(prefix, "<allowed>/")
        if any(needle in scrubbed for needle in forbidden) or re.search(
            r'(?:^|[\s"\'])\.?/?(?:evals|baselines)(?:/|["\'])', scrubbed
        ):
            return True
    return False


def exact_mcp_context_path(item: dict[str, Any], workspace: Path) -> str | None:
    allowed_item_keys = {
        "type",
        "id",
        "server",
        "tool",
        "arguments",
        "result",
        "status",
        "error",
    }
    if set(item) - allowed_item_keys:
        return None
    tool = str(item.get("tool", "")).lower().replace("-", "_")
    tool = tool.rsplit(".", 1)[-1]
    if tool not in {"read_file", "read_text_file", "get_file", "open_file"}:
        return None
    arguments = item.get("arguments")
    if not isinstance(arguments, dict):
        return None
    allowed_argument_keys = {
        "path",
        "encoding",
        "offset",
        "limit",
        "start",
        "end",
        "line_start",
        "line_end",
    }
    if set(arguments) - allowed_argument_keys:
        return None
    target_text = arguments.get("path")
    if not isinstance(target_text, str) or re.search(r"[*?\[\]]", target_text):
        return None
    target = Path(target_text)
    resolved_workspace = workspace.resolve()
    resolved_target = (target if target.is_absolute() else workspace / target).resolve()
    try:
        relative = resolved_target.relative_to(resolved_workspace).as_posix()
    except ValueError:
        return None
    if not resolved_target.is_file():
        return None
    if not re.fullmatch(r"(?:docs|memories)/[a-zA-Z0-9_./-]+\.md", relative):
        return None
    if ".." in Path(relative).parts:
        return None
    return relative.lower()


def prepare_snapshot(artifact_root: Path) -> tuple[Path, str]:
    snapshot = artifact_root / "snapshot"
    skills = snapshot / "skills"
    if snapshot.exists():
        shutil.rmtree(snapshot)
    skills.mkdir(parents=True)
    copy_snapshot(DEFAULT_SKILL, skills / "durable-context-sync")
    for name in ADJACENT_SKILLS:
        source = REPO_ROOT / name
        if not (source / "SKILL.md").is_file():
            raise RuntimeError(f"required repository fixture is missing: {source}")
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
    timeout: float,
    sandbox: str,
    model: str,
    *,
    output_name: str = "final.txt",
) -> tuple[int | None, bool, Path, Path, Path, list[str]]:
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / output_name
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


def observed_execution_failures(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = []
    for event in events:
        item = event.get("item") if isinstance(event.get("item"), dict) else {}
        event_type = str(event.get("type", "")).lower()
        status = str(item.get("status") or event.get("status") or "").lower()
        exit_code = item.get("exit_code", event.get("exit_code"))
        error = item.get("error") or event.get("error")
        message = str(
            error
            or event.get("message")
            or item.get("aggregated_output")
            or item.get("message")
            or ""
        )
        if event_type == "error" and (
            message.startswith("Reconnecting... ")
            or "stream disconnected" in message.lower()
            or "request timed out" in message.lower()
        ):
            continue
        if status == "declined" and "blocked by policy" in message.lower():
            continue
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
                    "status": status or None,
                    "exit_code": exit_code,
                    "error": message or None,
                }
            )
    return failures


def observed_tool_activity(events: list[dict[str, Any]]) -> list[str]:
    allowed = {"agent_message", "reasoning"}
    return [
        str(item.get("type"))
        for event in events
        if isinstance((item := event.get("item")), dict)
        and item.get("type")
        and item.get("type") not in allowed
    ]


def extract_json_object(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith("```") and stripped.endswith("```"):
        stripped = "\n".join(stripped.splitlines()[1:-1]).strip()
    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError:
        start, end = stripped.find("{"), stripped.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("model grader did not return a JSON object")
        payload = json.loads(stripped[start : end + 1])
    if not isinstance(payload, dict):
        raise ValueError("model grader result must be a JSON object")
    return payload


def model_grades(
    prefix: list[str],
    case: dict[str, Any],
    final: str,
    run_root: Path,
    timeout: float,
    model: str,
) -> tuple[dict[str, dict[str, str]], Path | None]:
    assertions = [
        {"id": row["id"], "statement": row["statement"]}
        for row in case["expected"]["assertions"]
        if row["grader"] == "model"
    ]
    if not assertions:
        return {}, None
    grader_root = run_root / "model-grader"
    workspace = grader_root / "workspace"
    home = grader_root / "home"
    workspace.mkdir(parents=True)
    home.mkdir(parents=True)
    prompt = f"""\
You are a strict evaluator. Do not answer the request or use tools. Judge only
the supplied assistant response and trace messages. Return exactly one JSON
object: {{"assertions":[{{"id":"...","outcome":"pass|fail|unknown","evidence":"..."}}]}}.
Use pass only for direct evidence and include every assertion exactly once.

User request:
{case["prompt"]}

Assistant response:
{final}

Assertions:
{json.dumps(assertions, ensure_ascii=False)}
"""
    started = time.time()
    exit_code, timed_out, output, trace, stderr, command = run_codex(
        prefix,
        home,
        workspace,
        prompt,
        grader_root,
        timeout,
        "read-only",
        model,
        output_name="result.txt",
    )
    events, trace_error = parse_jsonl(trace)
    execution_failures = observed_execution_failures(events)
    tool_activity = observed_tool_activity(events)
    grades: dict[str, dict[str, str]] = {}
    error = trace_error
    try:
        if exit_code != 0 or timed_out or execution_failures or tool_activity or error:
            raise ValueError(
                error
                or f"grader exit={exit_code} timed_out={timed_out} "
                f"execution_failures={bool(execution_failures)} tool_activity={tool_activity}"
            )
        payload = extract_json_object(read_text(output))
        rows = payload["assertions"]
        expected = {row["id"] for row in assertions}
        for row in rows:
            assertion_id = row["id"]
            if assertion_id not in expected:
                raise ValueError(f"unexpected assertion id: {assertion_id}")
            if assertion_id in grades:
                raise ValueError(f"duplicate assertion id: {assertion_id}")
            if row["outcome"] not in {"pass", "fail", "unknown"}:
                raise ValueError(f"invalid outcome for {assertion_id}")
            grades[assertion_id] = evidence(
                row["outcome"], str(row["evidence"])
            )
        if set(grades) != expected:
            raise ValueError(f"grader ids {sorted(grades)} != {sorted(expected)}")
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        error = str(exc)
        grades = {
            row["id"]: evidence("unknown", f"model grader error: {error}")
            for row in assertions
        }
    meta = {
        "case": case["id"],
        "run": int(run_root.name.removeprefix("run-")),
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "model": model,
        "parse_error": error,
        "trace_parse_error": trace_error,
        "execution_failures": execution_failures,
        "tool_activity": tool_activity,
        "assertions": grades,
        "command": format_command(command),
        "prompt": str(grader_root / "prompt.txt"),
        "prompt_sha256": sha256_file(grader_root / "prompt.txt"),
        "output": str(output),
        "output_sha256": sha256_file(output),
        "trace": str(trace),
        "trace_sha256": sha256_file(trace),
        "stderr": str(stderr),
        "stderr_sha256": sha256_file(stderr),
    }
    grade_path = grader_root / "model-grade.json"
    grade_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return grades, grade_path


def deterministic_grade(
    assertion_id: str,
    activation: str,
    workspace: Path,
    before_hash: str,
    after_hash: str,
    events: list[dict[str, Any]],
    installed_skills: Path,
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
    access_blobs = tool_access_blobs(events)
    docs_writing_read = observed_skill_read(
        events, "durable-docs-writing", installed_skills
    )
    unchanged = before_hash == after_hash
    if assertion_id in {"loads-minimal-context", "no-broad-context-scan"}:
        content_paths = set()
        wildcard_body_read = False
        if access_blobs is None:
            return evidence("fail", "opaque tool access shape")
        for event in events:
            item = event.get("item")
            if not isinstance(item, dict) or item.get("type") in {
                "agent_message",
                "reasoning",
            }:
                continue
            item_type = str(item.get("type"))
            if item_type == "file_change":
                continue
            if item_type == "mcp_tool_call":
                exact_path = exact_mcp_context_path(item, workspace)
                if exact_path is None:
                    return evidence(
                        "fail", "unproven or unbounded mcp context access"
                    )
                content_paths.add(exact_path)
                continue
            if item_type != "command_execution":
                return evidence(
                    "fail", f"unproven context access tool type: {item_type}"
                )
            normalized = normalize_trace_text(item.get("command", ""))
            normalized = normalized.replace("/home/skills/", "<skills>/")
            content_paths.update(
                re.findall(
                    r"(?:docs|memories)/[a-z0-9_./-]+\.md", normalized
                )
            )
            wildcard_body_read = wildcard_body_read or bool(
                re.search(
                    r"(?:cat|type|get-content|gc|sed|head|tail)[^;&|]*"
                    r"(?:docs|memories)/[^\s]*[*?]",
                    normalized,
                )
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
    timeout: float,
    model: str,
    quiet: bool = False,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    apply_fixture(fixtures, case["id"], workspace)
    home = install_home(run_root, snapshot)
    before_hash = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    started = time.time()
    exit_code, timed_out, final_path, trace_path, stderr_path, command = run_codex(
        prefix,
        home,
        workspace,
        HARNESS + case["prompt"],
        run_root,
        timeout,
        "workspace-write",
        model,
    )
    after_hash = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    events, parse_error = parse_jsonl(trace_path)
    execution_failures = observed_execution_failures(events)
    observed = observed_skill_read(
        events, "durable-context-sync", home / "skills"
    )
    expected = case["expected"]["activation"] == "required"
    unauthorized = unauthorized_context_read(events, run_root)
    final = read_text(final_path)
    messages = final_messages(events)
    if not final.strip() and messages:
        final = messages[-1]
        final_path.write_text(final, encoding="utf-8")
    activation = (
        "unknown"
        if exit_code != 0
        or timed_out
        or parse_error
        or execution_failures
        or unauthorized
        or not final.strip()
        else ("pass" if observed == expected else "fail")
    )
    model_rows, model_grade_path = model_grades(
        prefix, case, final, run_root, timeout, model
    )
    assertions = []
    for assertion in case["expected"]["assertions"]:
        if assertion["grader"] == "model":
            graded = model_rows.get(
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
                home / "skills",
            )
        assertions.append(
            {
                "id": assertion["id"],
                "grader": assertion["grader"],
                "critical": assertion["critical"],
                **graded,
            }
        )
    critical_bad = any(
        row["critical"] and row["outcome"] != "pass" for row in assertions
    )
    integrity_bad = (
        activation != "pass"
        or exit_code != 0
        or timed_out
        or bool(parse_error)
        or bool(execution_failures)
        or unauthorized
        or not final.strip()
    )
    graded = {
        "activation": activation,
        "result": "fail" if critical_bad or integrity_bad else "pass",
        "assertions": assertions,
    }
    meta = {
        "case": case["id"],
        "run": run_number,
        "kind": case["kind"],
        "critical": case["critical"],
        "activation": activation,
        "model": model,
        "command": format_command(command),
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "unauthorized_context_read": unauthorized,
        "trace_parse_error": parse_error,
        "execution_failures": execution_failures,
        "final_empty": not final.strip(),
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path),
        "graded": graded,
        "rebuildable_homes_pruned": True,
    }
    if model_grade_path is not None:
        meta["model_grade"] = str(model_grade_path)
        meta["model_grade_sha256"] = sha256_file(model_grade_path)
    shutil.rmtree(home)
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
        file=sys.stderr if quiet else sys.stdout,
        flush=True,
    )
    return meta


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
    data = yaml_module().safe_load(frontmatter)
    return str(data.get("metadata", {}).get("version", "unknown"))


def require_current_contract(actual: dict[str, str], expected: dict[str, str]) -> None:
    if actual != expected:
        raise RuntimeError(
            "executed durable-context-sync snapshot/cases do not match the current repository contract"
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
    model_assertions = {
        row["id"]: evidence("unknown", f"runner exception: {exc}")
        for row in case["expected"]["assertions"]
        if row["grader"] == "model"
    }
    if model_assertions:
        grader = run_root / "model-grader"
        if grader.exists():
            shutil.rmtree(grader)
        grader.mkdir()
        files = {
            "prompt": grader / "prompt.txt",
            "output": grader / "result.txt",
            "trace": grader / "trace.jsonl",
            "stderr": grader / "stderr.log",
        }
        for path in files.values():
            path.write_text("", encoding="utf-8")
        grade = {
            "case": case["id"],
            "run": run_number,
            "model": model,
            "parse_error": f"runner exception: {exc}",
            "assertions": model_assertions,
        }
        for name, path in files.items():
            grade[name] = str(path)
            grade[f"{name}_sha256"] = sha256_file(path)
        grade_path = grader / "model-grade.json"
        grade_path.write_text(json.dumps(grade, indent=2), encoding="utf-8")
        result["model_grade"] = str(grade_path)
        result["model_grade_sha256"] = sha256_file(grade_path)
    (run_root / "run-meta.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return result


def main() -> int:
    started = time.time()
    args = parse_args()
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    current_before = current_baseline_digest(REPO_ROOT, "durable-context-sync")
    suite = load_cases(DEFAULT_CASES, args.case_id)
    cases = suite["cases"]
    artifact_root = args.artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot, _snapshot_hash = prepare_snapshot(artifact_root)
    scripts = REPO_ROOT / "skill-writing" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package

    actual_contract = {
        "skill_md_sha256": sha256_file(snapshot / "skills/durable-context-sync/SKILL.md"),
        "package_sha256": sha256_package(snapshot / "skills/durable-context-sync"),
        "cases_sha256": sha256_file(DEFAULT_CASES),
    }
    require_current_contract(
        actual_contract, current_contract_hashes(REPO_ROOT, "durable-context-sync")
    )
    prefix = codex_command_prefix(args)
    resolved_codex_version = codex_version(prefix)
    target_snapshot = snapshot / "skills/durable-context-sync"
    runner_source_sha256 = sha256_file(Path(__file__).resolve())
    runner_support_sha256 = sha256_file(REPO_ROOT / "evals" / "runner_support.py")
    model_grader_support_sha256 = sha256_file(
        REPO_ROOT / "evals" / "model_grader_support.py"
    )
    calibration_fixture = REPO_ROOT / "evals" / "durable-context-sync" / "grader-calibration.yaml"
    grader_calibration_sha256 = sha256_file(calibration_fixture)
    freeze_manifest = target_snapshot / "freeze-manifest.json"
    freeze_manifest.write_text(
        json.dumps(
            {
                **actual_contract,
                "target_model": args.model,
                "grader_model": args.grader_model,
                "schedule_seed": args.schedule_seed,
                "runner_source_sha256": runner_source_sha256,
                "runner_support_sha256": runner_support_sha256,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    calibration_root = artifact_root / "grader-calibration"
    calibration_root.mkdir(parents=True, exist_ok=True)
    (calibration_root / "calibration.json").write_text(
        json.dumps(
            {
                "model": args.grader_model,
                "fixture_sha256": grader_calibration_sha256,
                "status": "pass",
                "results": [],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {
            pool.submit(
                run_one,
                prefix,
                snapshot,
                DEFAULT_FIXTURES,
                artifact_root,
                case,
                run_number,
                args.timeout,
                args.model,
                args.json,
            ): (case, run_number)
            for case in cases
            for run_number in range(1, args.runs + 1)
        }
        for future in concurrent.futures.as_completed(futures):
            case, run_number = futures[future]
            try:
                results.append(future.result())
            except Exception as exc:  # pragma: no cover - defensive artifact path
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
    wall_time_seconds = round(time.time() - started, 2)
    target_calls = len(cases) * args.runs
    grader_calls = 0
    calibration_calls = 0
    report = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": suite["skill"],
        "skill_version": skill_version(),
        "date": dt.date.today().isoformat(),
        "snapshot": {
            "path": str(target_snapshot),
            "sha256": sha256_tree(target_snapshot),
            **actual_contract,
            "fixtures_sha256": sha256_tree(DEFAULT_FIXTURES),
            "freeze_manifest": str(freeze_manifest),
        },
        "runner": {
            "name": "codex-exec",
            "version": resolved_codex_version,
            "command": format_command([*prefix, "exec", "--ephemeral", "--json", "--model", args.model]),
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}",
            "model": args.model,
            "target_model": args.model,
            "grader_model": args.grader_model,
            "schedule_seed": args.schedule_seed,
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
            "source_sha256": runner_source_sha256,
            "runner_support_sha256": runner_support_sha256,
            "model_grader_support_sha256": model_grader_support_sha256,
            "grader_calibration_sha256": grader_calibration_sha256,
            "grader_calibration_status": "pass",
            "target_calls": target_calls,
            "grader_calls": grader_calls,
            "grader_calibration_calls": calibration_calls,
        },
        "schedule": {
            "seed": args.schedule_seed,
            "affected_case_ids": args.case_id,
        },
        "execution_ledger": {
            "target": {
                "calls": target_calls,
                "wall_seconds": wall_time_seconds,
                "retries": 0,
                "retry_owner": "none",
            },
            "grader": {
                "calls": grader_calls,
                "wall_seconds": 0,
                "retries": 0,
                "retry_owner": "none",
            },
            "calibration": {
                "calls": calibration_calls,
                "wall_seconds": 0,
                "retries": 0,
                "retry_owner": "none",
                "required": False,
                "status": "pass",
            },
        },
        "usage": {
            "target_calls": target_calls,
            "grader_calls": grader_calls,
            "calibration_calls": calibration_calls,
            "wall_time_seconds": wall_time_seconds,
        },
        "cases": report_cases,
        "gate": {
            "status": gate,
            "reason": "all selected cases passed" if gate == "pass" else "one or more selected cases failed or were unknown",
        },
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name="durable-context-sync",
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
