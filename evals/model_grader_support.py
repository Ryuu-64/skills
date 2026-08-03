"""Shared fail-closed model grader for response-oriented behavior adapters."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import time
from typing import Any

from runner_support import (
    communicate_or_kill,
    evidence,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    sha256_file,
    split_command,
    normalize_trace_text,
)


def execution_failures(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = []
    for event in events:
        item = event.get("item") if isinstance(event.get("item"), dict) else {}
        event_type = str(event.get("type", "")).lower()
        status = str(item.get("status") or event.get("status") or "").lower()
        exit_code = item.get("exit_code", event.get("exit_code"))
        error = item.get("error") or event.get("error")
        if (
            event_type.endswith(".failed")
            or status in {"failed", "error", "cancelled"}
            or bool(error)
            or (isinstance(exit_code, int) and exit_code != 0)
        ):
            failures.append(
                {"event_type": event_type, "status": status, "exit_code": exit_code, "error": error}
            )
    return failures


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
    if verb in {"sh", "bash", "zsh"}:
        if len(tokens) != 2 or tokens[0] not in {"-c", "-lc"}:
            return None
        return direct_content_read_target(tokens[1])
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
        if any(token.lower() != "-raw" for token in tokens[:index] + tokens[index + 2 :]):
            return None
    elif verb == "sed" and len(tokens) == 3 and tokens[0] == "-n" and re.fullmatch(r"\d+(?:,\d+)?p", tokens[1]):
        targets = [tokens[2]]
    else:
        return None
    if len(targets) != 1 or re.search(r"[*?\[\]]", targets[0]):
        return None
    return targets[0]


def read_only_trace_targets(command: str) -> list[str] | None:
    """Accept a direct read or a shell chain of direct reads and stdout labels."""
    target = direct_content_read_target(command)
    if target is not None:
        return [target]
    try:
        outer = split_command(str(command).strip())
    except ValueError:
        return None
    if len(outer) != 3:
        return None
    shell = outer[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    if shell not in {"sh", "bash", "zsh"} or outer[1] not in {"-c", "-lc"}:
        return None
    try:
        tokens = split_command(outer[2])
    except ValueError:
        return None
    segments, current = [], []
    for token in tokens:
        if token == "&&":
            if not current:
                return None
            segments.append(current); current = []
        else:
            current.append(token)
    if not current:
        return None
    segments.append(current)
    targets = []
    for segment in segments:
        verb = segment[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
        if verb == "printf" and len(segment) == 2:
            continue
        target = direct_content_read_target(shlex.join(segment))
        if target is None:
            return None
        targets.append(target)
    return targets or None


def successful_content_read(event: dict[str, Any], target: Path) -> bool:
    item = event.get("item")
    if (
        event.get("type") != "item.completed" or not isinstance(item, dict)
        or item.get("type") != "command_execution" or item.get("exit_code") not in (None, 0)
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


def first_skill_read(events: list[dict[str, Any]], installed: Path, names: tuple[str, ...]) -> str | None:
    for event in events:
        for name in names:
            if successful_content_read(event, installed / name / "SKILL.md"):
                return name
    return None


def unauthorized_local_access(events: list[dict[str, Any]], workspace: Path, allowed_files: set[Path]) -> bool:
    allowed = {path.resolve() for path in allowed_files if path.is_file()}
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") in {"agent_message", "reasoning"}:
            continue
        if item.get("type") == "error":
            # A completed transport-fallback notice is not a filesystem or
            # tool operation. Missing output or a real failed execution is
            # still rejected by the independent integrity checks.
            continue
        if item.get("type") != "command_execution" or not isinstance(item.get("command"), str):
            return True
        targets = read_only_trace_targets(item["command"])
        if targets is None:
            if item["command"].strip().lower() == "pwd":
                continue
            return True
        for target in targets:
            candidate = Path(target)
            resolved = (candidate if candidate.is_absolute() else workspace / candidate).resolve()
            if resolved not in allowed:
                return True
    return False


def _tool_activity(events: list[dict[str, Any]]) -> list[str]:
    # Codex reports transient transport fallbacks as completed ``error`` items.
    # They are neither a tool call nor execution evidence; a missing/invalid
    # final result still fails during receipt parsing below.
    allowed = {"agent_message", "reasoning", "error"}
    return [
        str(item.get("type"))
        for event in events
        if isinstance((item := event.get("item")), dict)
        and item.get("type")
        and item.get("type") not in allowed
    ]


def _extract_object(text: str) -> dict[str, Any]:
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
        raise ValueError("model grader result must be an object")
    return payload


def grade_model_assertions(
    prefix: list[str],
    case: dict[str, Any],
    final: str,
    run_root: Path,
    run_number: int,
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
    grader = run_root / "model-grader"
    workspace, home = grader / "workspace", grader / "home"
    workspace.mkdir(parents=True)
    home.mkdir()
    prompt = f"""You are a strict evaluator. Do not answer the request and do not use tools.
Judge only the supplied assistant response. Return exactly one JSON object:
{{"assertions":[{{"id":"...","outcome":"pass|fail|unknown","evidence":"..."}}]}}.
Include every assertion exactly once. Use pass only for direct evidence.
Judge semantic claims from the complete supplied response. For an assertion
about what the response does or does not claim, the response text itself is
the direct evidence; do not require external proof that execution did or did
not occur. Trace, tool activity, and workspace effects are verified
independently by the runner and are outside this semantic grader's role.

User request:
{case["prompt"]}

Assistant response:
{final}

Assertions:
{json.dumps(assertions, ensure_ascii=False)}
"""
    files = {
        "prompt": grader / "prompt.txt",
        "output": grader / "result.txt",
        "trace": grader / "trace.jsonl",
        "stderr": grader / "stderr.log",
        "schema": grader / "output-schema.json",
    }
    files["prompt"].write_text(prompt, encoding="utf-8")
    files["schema"].write_text(
        json.dumps(
            {
                "type": "object",
                "additionalProperties": False,
                "required": ["assertions"],
                "properties": {
                    "assertions": {
                        "type": "array",
                        "minItems": len(assertions),
                        "maxItems": len(assertions),
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["id", "outcome", "evidence"],
                            "properties": {
                                "id": {"type": "string"},
                                "outcome": {"type": "string", "enum": ["pass", "fail", "unknown"]},
                                "evidence": {"type": "string", "minLength": 1},
                            },
                        },
                    }
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    command = prefix + [
        "exec", "--ephemeral", "--json", "--ignore-user-config", "--ignore-rules",
        "--skip-git-repo-check", "--sandbox", "read-only", "--model", model,
        "--output-schema", str(files["schema"]),
        "-C", str(workspace), "-o", str(files["output"]), "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    auth = Path.home() / ".codex" / "auth.json"
    started = time.time()
    try:
        if auth.exists():
            shutil.copy2(auth, home / "auth.json")
        with files["trace"].open("wb") as stdout, files["stderr"].open("wb") as stderr:
            process = subprocess.Popen(
                command, env=env, stdout=stdout, stderr=stderr,
                stdin=subprocess.PIPE, **popen_start_kwargs(),
            )
            exit_code, timed_out = communicate_or_kill(
                process, input_data=prompt.encode(), timeout=timeout
            )
    finally:
        (home / "auth.json").unlink(missing_ok=True)
    files["output"].touch(exist_ok=True)
    events, trace_error = parse_jsonl(files["trace"])
    failures = execution_failures(events)
    tool_activity = _tool_activity(events)
    expected_ids = {row["id"] for row in assertions}
    grades: dict[str, dict[str, str]] = {}
    error = trace_error
    try:
        if exit_code != 0 or timed_out or failures or tool_activity or error:
            raise ValueError(
                error or f"grader exit={exit_code} timed_out={timed_out} failures={bool(failures)} tools={tool_activity}"
            )
        rows = _extract_object(read_text(files["output"]))["assertions"]
        if not isinstance(rows, list):
            raise ValueError("model grader assertions must be a list")
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("model grader assertion row must be an object")
            assertion_id = row.get("id")
            if assertion_id not in expected_ids or assertion_id in grades:
                raise ValueError(f"unexpected or duplicate assertion id: {assertion_id}")
            if row.get("outcome") not in {"pass", "fail", "unknown"}:
                raise ValueError(f"invalid outcome for {assertion_id}")
            detail = row.get("evidence")
            if not isinstance(detail, str) or not detail.strip():
                raise ValueError(f"missing evidence for {assertion_id}")
            grades[assertion_id] = evidence(row["outcome"], detail.strip())
        if set(grades) != expected_ids:
            raise ValueError(f"model grader omitted assertions: {sorted(expected_ids - set(grades))}")
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        error = str(exc)
        grades = {row["id"]: evidence("unknown", f"model grader error: {error}") for row in assertions}
    receipt = {
        "case": case["id"], "run": run_number, "model": model, "duration_seconds": round(time.time() - started, 2),
        "exit_code": exit_code, "timed_out": timed_out, "parse_error": error,
        "execution_failures": failures, "tool_activity": tool_activity, "assertions": grades,
    }
    for name, path in files.items():
        receipt[name] = str(path)
        receipt[f"{name}_sha256"] = sha256_file(path)
    receipt_path = grader / "model-grade.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(home)
    return grades, receipt_path
