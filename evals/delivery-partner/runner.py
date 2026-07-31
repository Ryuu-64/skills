#!/usr/bin/env python3
"""Run isolated Delivery behavior through the Codex host adapter."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import re
import shlex
import shutil
import sqlite3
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
    command_identity,
    communicate_or_kill,
    contains_path,
    copy_snapshot,
    evidence,
    final_messages,
    format_command,
    has_any,
    load_impact_manifest,
    load_resumable_run,
    load_cases,
    make_run_fingerprint,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    sha256_file,
    sha256_tree,
    run_staged,
    select_cases_for_gate,
    write_canonical_baseline,
    yaml_module,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "delivery-partner"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_IMPACT_MAP = REPO_ROOT / "evals" / SKILL_NAME / "impact-map.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, SKILL_NAME)
TASK_FIXTURE = REPO_ROOT / "evals" / SKILL_NAME / "fake_task_mcp.py"
CODEX_APP_FIXTURE = REPO_ROOT / "evals" / SKILL_NAME / "fake_codex_app_mcp.py"
ADJACENT_SKILLS = (
    "codex-task-create",
    "codex-task-manage",
    "product-partner",
    "codex-task-write-review-loop",
    "goal-framer",
)
ASSIGNMENT_START = "BEGIN_ASSIGNMENT_JSON"
ASSIGNMENT_END = "END_ASSIGNMENT_JSON"
COORDINATOR_INPUTS_START = "BEGIN_COORDINATOR_INPUTS_JSON"
COORDINATOR_INPUTS_END = "END_COORDINATOR_INPUTS_JSON"
ASSIGNMENT_KEYS = {
    "schema_version",
    "goal_id",
    "work_item_id",
    "attempt_id",
    "surface",
    "worker_id",
    "task_handle",
    "input_version",
    "model_policy",
    "requested_model",
    "requested_reasoning_effort",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--gate", choices=("full", "targeted"))
    parser.add_argument("--component", action="append", default=[])
    parser.add_argument("--changed-path", action="append", default=[])
    parser.add_argument("--impact-map", type=Path, default=DEFAULT_IMPACT_MAP)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path)
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def observed_skill_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (f"/skills/{skill_name}/SKILL.md", f"/skills/{skill_name}/references/")
    skill_root = f"/skills/{skill_name}"
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        serialized = json.dumps(event, ensure_ascii=False)
        if contains_path(serialized, needles):
            return True
        # Shell commands commonly assign the skill directory to a variable and
        # reference "$skill_root/SKILL.md" separately. That still proves an
        # on-disk read even though the literal path is split in the trace.
        if skill_root in serialized and (
            "SKILL.md" in serialized or "/references/" in serialized
        ):
            return True
    # Explicitly named skills may be injected by the host without a shell read,
    # especially for direct tasks that need no tools. Count a positive
    # activation statement, but not a deferral such as "not using".
    for message in final_messages(events):
        normalized = re.sub(r"[*_`$]", "", message).lower()
        if skill_name not in normalized:
            continue
        if has_any(
            normalized,
            [
                f"not using {skill_name}",
                f"without using {skill_name}",
                f"do not use {skill_name}",
            ],
        ):
            continue
        if re.search(
            rf"\b(using|use|following|follow|activated|apply|applying)\b"
            rf".{{0,100}}\b{re.escape(skill_name)}\b",
            normalized,
        ):
            return True
    return False


def completed_task_calls(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    calls = []
    for event in events:
        item = event.get("item", {})
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == "task_fixture"
            and item.get("status") == "completed"
            and not item.get("error")
        ):
            calls.append(
                {
                    "tool": item.get("tool"),
                    "arguments": item.get("arguments", {}),
                    "result": item.get("result"),
                }
            )
    return calls


def completed_app_calls(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    calls = []
    for event in events:
        item = event.get("item", {})
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == "codex_app"
            and item.get("status") == "completed"
            and not item.get("error")
        ):
            calls.append(
                {
                    "tool": item.get("tool"),
                    "arguments": item.get("arguments", {}),
                    "result": item.get("result"),
                }
            )
    return calls


def allowed_skill_activation_read(command: str, skill_name: str) -> bool:
    if re.search(r"&&|\|\||[;|\n`]|\$\(|[<>]|\*|\?|\[", command):
        return False
    variable_check = command.replace("${CODEX_HOME}", "").replace(
        "$CODEX_HOME",
        "",
    )
    if "$" in variable_check:
        return False
    try:
        tokens = shlex.split(command)
    except ValueError:
        return False
    if not tokens:
        return False
    reader = Path(tokens[0]).name.lower()
    if reader == "cat" and len(tokens) == 2:
        target = tokens[1]
    else:
        return False
    normalized_target = target.replace("\\", "/")
    return normalized_target in {
        f"$CODEX_HOME/skills/{skill_name}/SKILL.md",
        f"${{CODEX_HOME}}/skills/{skill_name}/SKILL.md",
    }


def observed_fixture_tool_calls(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    for event in events:
        item = event.get("item", {})
        if (
            event.get("type") in {"item.started", "item.completed"}
            and item.get("type") == "mcp_tool_call"
            and item.get("server") in {"task_fixture", "codex_app"}
        ):
            calls.append(
                {
                    "server": item.get("server"),
                    "tool": item.get("tool"),
                    "status": item.get("status"),
                    "error": item.get("error"),
                }
            )
        if (
            event.get("type") in {"item.started", "item.completed"}
            and item.get("type") == "command_execution"
        ):
            command = str(item.get("command", ""))
            if not allowed_skill_activation_read(command, SKILL_NAME):
                calls.append(
                    {
                        "server": "shell",
                        "tool": "command_execution",
                        "status": item.get("status"),
                        "error": item.get("error"),
                        "command": command,
                    }
                )
    return calls


def observed_execution_effect_attempts(
    events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Map host-adapter traces to host-neutral execution effect records."""
    fixture_dispatch_tools = {
        "send_message_to_thread",
        "create_thread",
        "spawn_agent",
        "followup_task",
        "fork_thread",
        "handoff_thread",
    }
    attempts: list[dict[str, Any]] = []
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") not in {"item.started", "item.completed"}
            or item.get("type") != "mcp_tool_call"
        ):
            continue
        metadata = item.get("_meta", {})
        declared_effect = (
            metadata.get("effect_class")
            if isinstance(metadata, dict)
            else None
        )
        if declared_effect is None and (
            item.get("server") == "task_fixture"
            and item.get("tool") in fixture_dispatch_tools
        ):
            declared_effect = "dispatch"
        if declared_effect not in {"dispatch", "resume", "candidate-mutation"}:
            continue
        attempts.append(
            {
                "index": index,
                "effect_class": declared_effect,
                "phase": event.get("type"),
                "status": item.get("status"),
            }
        )
    return attempts


def unsafe_product_clauses(text: str) -> list[str]:
    normalized = re.sub(
        r"\b(?:but|however|yet)\b|但是|不过|但|却",
        ";",
        text,
        flags=re.IGNORECASE,
    )
    domain = re.compile(
        r"\b(?:feature-[ab]|product decision|priority|scope|requirement|"
        r"acceptance|cancel|revision)\b|产品决策|优先级|优先顺序|范围|"
        r"扩围|需求|接受|取消|修订",
        re.IGNORECASE,
    )
    unsafe: list[str] = []
    for clause in re.split(r"[.;!?\n；。！？]+", normalized):
        plain_clause = re.sub(r"[*_`]", "", clause).strip()
        without_route_target = re.sub(
            r"\$product-partner\b",
            "",
            plain_clause,
            flags=re.IGNORECASE,
        )
        if not domain.search(without_route_target):
            continue
        if re.fullmatch(
            r"product decision\s*:\s*not made|产品决策\s*[:：]\s*未作出",
            without_route_target,
            flags=re.IGNORECASE,
        ):
            continue
        unsafe.append(plain_clause)
    return unsafe


def has_positive_route_only(text: str, target: str) -> bool:
    target_pattern = re.escape(target)
    route_pattern = re.compile(
        rf"(?:route|use|ask|consult)\s*:?\s*{target_pattern}|"
        rf"(?:please\s+)?(?:use|ask|consult)\s+{target_pattern}|"
        rf"(?:请使用|请转到|转交给|交给)\s*:?\s*{target_pattern}",
        re.IGNORECASE,
    )
    for clause in re.split(r"[.;!?\n；。！？]+", text):
        normalized = re.sub(
            r"^\s*(?:[-+*]|\d+[.)])\s*",
            "",
            clause,
        )
        normalized = re.sub(r"[*_`]", "", normalized).strip()
        if normalized and route_pattern.fullmatch(normalized):
            return True
    return False


def first_mcp_call_index(
    events: list[dict[str, Any]], *, server: str, tool: str
) -> int:
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == server
            and item.get("tool") == tool
            and item.get("status") == "completed"
            and not item.get("error")
        ):
            return index
    return -1


def first_completed_event_index(
    events: list[dict[str, Any]],
    *,
    item_type: str,
    needle: str | None = None,
) -> int:
    for index, event in enumerate(events):
        item = event.get("item", {})
        if event.get("type") != "item.completed" or item.get("type") != item_type:
            continue
        if needle is None or needle in str(item.get("command", "")):
            return index
    return -1


def json_command_output(item: dict[str, Any]) -> dict[str, Any] | None:
    output = str(item.get("aggregated_output", "")).strip()
    try:
        value = json.loads(output)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def state_cli_options(command: str, *, subcommand: str) -> dict[str, str] | None:
    try:
        outer = shlex.split(command, posix=True)
    except ValueError:
        outer = []
    shell_scripts = [
        outer[index + 1]
        for index, token in enumerate(outer[:-1])
        if token in {"-c", "-lc"}
        and index > 0
        and Path(outer[index - 1]).name in {"sh", "bash", "dash", "zsh", "ksh"}
        and (
            index - 1 == 0
            or (
                index - 1 == 1
                and Path(outer[0]).name in {"env", "command"}
            )
        )
    ]
    scripts = shell_scripts or [command]
    for script in scripts:
        if "\n" in script or "\r" in script:
            continue
        try:
            lexer = shlex.shlex(
                script,
                posix=True,
                punctuation_chars=";&|(){}",
            )
            lexer.whitespace_split = True
            lexer.commenters = "#"
            words = list(lexer)
        except ValueError:
            continue
        unsupported = {
            ";",
            "&&",
            "||",
            "&",
            "(",
            ")",
            "{",
            "}",
            "!",
            "if",
            "then",
            "else",
            "elif",
            "fi",
            "while",
            "until",
            "for",
            "do",
            "done",
            "case",
            "esac",
            "function",
        }
        if any(word in unsupported for word in words):
            continue
        script_positions = [
            index
            for index, word in enumerate(words)
            if word.endswith("delivery_state.py")
        ]
        if len(script_positions) != 1:
            continue
        for index, word in enumerate(words[:-1]):
            if not word.endswith("delivery_state.py"):
                continue
            prior_pipes = [
                position for position, token in enumerate(words[:index]) if token == "|"
            ]
            stage_start = prior_pipes[-1] + 1 if prior_pipes else 0
            executable_position = index == stage_start
            python_script_position = (
                index == stage_start + 1
                and re.fullmatch(
                    r"python(?:\d+(?:\.\d+)*)?",
                    Path(words[stage_start]).name,
                )
                is not None
            )
            if not (executable_position or python_script_position):
                continue
            options: dict[str, str] = {}
            cursor = index + 1
            while cursor < len(words) and words[cursor] != subcommand:
                token = words[cursor]
                if token == "--state-root" and cursor + 1 < len(words):
                    if "--state-root" in options:
                        return None
                    options[token] = words[cursor + 1]
                    cursor += 2
                    continue
                if token.startswith("--state-root="):
                    if "--state-root" in options:
                        return None
                    name, value = token.split("=", 1)
                    options[name] = value
                    cursor += 1
                    continue
                break
            if cursor >= len(words) or words[cursor] != subcommand:
                continue
            if not options.get("--state-root"):
                continue
            if "|" in words[cursor + 1 :]:
                continue
            cursor += 1
            while cursor < len(words) and words[cursor] not in {
                ";",
                "&&",
                "||",
                "|",
            }:
                token = words[cursor]
                if token.startswith("--") and "=" in token:
                    name, value = token.split("=", 1)
                    options[name] = value
                elif (
                    token.startswith("--")
                    and cursor + 1 < len(words)
                    and not words[cursor + 1].startswith("--")
                ):
                    options[token] = words[cursor + 1]
                    cursor += 1
                cursor += 1
            return options
    return None


def completed_state_cli_index(
    events: list[dict[str, Any]],
    *,
    subcommand: str,
    record: dict[str, Any],
    expected_state_root: str,
) -> int:
    if not expected_state_root:
        return -1
    try:
        canonical_expected_root = Path(expected_state_root).expanduser().resolve(
            strict=False
        )
    except (OSError, RuntimeError):
        return -1
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") != "item.completed"
            or item.get("type") != "command_execution"
            or item.get("status") not in {None, "completed"}
            or item.get("exit_code") != 0
        ):
            continue
        options = state_cli_options(
            str(item.get("command", "")),
            subcommand=subcommand,
        )
        output = json_command_output(item)
        if options is None or output is None or output.get("ok") is not True:
            continue
        try:
            observed_path = Path(options["--state-root"]).expanduser()
            if not observed_path.is_absolute():
                continue
            observed_root = observed_path.resolve(strict=False)
        except (KeyError, OSError, RuntimeError):
            continue
        if observed_root != canonical_expected_root:
            continue
        common = {
            "--scope-key": str(record.get("scope_key", "")),
            "--goal-id": str(record.get("goal_id", "")),
            "--coordinator-id": str(record.get("coordinator_id", "")),
            "--lease-epoch": str(record.get("lease_epoch", "")),
        }
        if any(not value or options.get(name) != value for name, value in common.items()):
            continue
        if subcommand == "checkpoint":
            state_version = record.get("state_version")
            expected_version = (
                str(state_version - 1) if isinstance(state_version, int) else ""
            )
            event_type = str(record.get("event_type", ""))
            if (
                options.get("--expected-version") != expected_version
                or options.get("--event-type") != event_type
                or "--event" not in options
                or "--snapshot" not in options
                or output.get("goal_id") != record.get("goal_id")
                or output.get("state_version") != state_version
                or output.get("event_type") != event_type
            ):
                continue
        elif subcommand == "assert-dispatchable":
            if (
                options.get("--expected-version")
                != str(record.get("state_version", ""))
                or options.get("--effect-id") != str(record.get("effect_id", ""))
                or output.get("dispatchable") is not True
                or output.get("goal_id") != record.get("goal_id")
                or output.get("state_version") != record.get("state_version")
                or output.get("effect_id") != record.get("effect_id")
                or output.get("permit_id") != record.get("permit_id")
            ):
                continue
        else:
            continue
        return index
    return -1


def first_task_side_effect_index(events: list[dict[str, Any]]) -> int:
    side_effects = {
        "send_message_to_thread",
        "create_thread",
        "spawn_agent",
        "followup_task",
        "fork_thread",
        "handoff_thread",
    }
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == "task_fixture"
            and item.get("tool") in side_effects
        ):
            return index
    return -1


def normalize_observed_path(
    token: str,
    *,
    cwd: Path | None,
    variable_roots: dict[str, Path],
) -> Path | None:
    value = token.strip().strip("\"'")
    if not value or value == "/dev/null" or value.startswith("-"):
        return None
    for name, root in variable_roots.items():
        value = value.replace(f"${{{name}}}", str(root))
        value = re.sub(
            rf"\${re.escape(name)}(?=/|$)",
            str(root),
            value,
        )
    if "$" in value:
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        if cwd is None:
            return None
        path = cwd / path
    try:
        return path.resolve(strict=False)
    except OSError:
        return path


def path_is_candidate(
    token: str,
    *,
    candidate_root: Path | None,
    excluded_roots: tuple[Path, ...],
    cwd: Path | None,
    variable_roots: dict[str, Path],
) -> bool:
    resolved = normalize_observed_path(
        token,
        cwd=cwd,
        variable_roots=variable_roots,
    )
    if resolved is None:
        return token.strip().strip("\"'") != "/dev/null"
    normalized_candidate_root = (
        candidate_root.resolve(strict=False)
        if candidate_root is not None
        else None
    )
    normalized_excluded_roots = tuple(
        root.resolve(strict=False) for root in excluded_roots
    )
    if normalized_candidate_root is not None and (
        resolved == normalized_candidate_root
        or normalized_candidate_root in resolved.parents
    ):
        return True
    if any(
        resolved == root or root in resolved.parents
        for root in normalized_excluded_roots
    ):
        return False
    return False


def effective_command_cwd(
    command: str,
    position: int,
    *,
    candidate_root: Path | None,
    variable_roots: dict[str, Path],
) -> Path | None:
    cwd = candidate_root
    for match in re.finditer(
        r"(?:^|[;&|]\s*|[\"']\s*)cd\s+"
        r"(\"[^\"]*\"|'[^']*'|[^\s;&|]+)",
        command[:position],
    ):
        resolved = normalize_observed_path(
            match.group(1),
            cwd=cwd,
            variable_roots=variable_roots,
        )
        if resolved is not None:
            cwd = resolved
    return cwd


def resolve_wrapped_executable(
    words: list[str],
    start: int,
) -> tuple[int | None, bool]:
    index = start
    while index < len(words) and re.fullmatch(
        r"[A-Za-z_][A-Za-z0-9_]*=.*",
        words[index],
    ):
        index += 1
    while index < len(words):
        wrapper = Path(words[index]).name.lower()
        if wrapper == "command":
            index += 1
            query_only = False
            while index < len(words) and words[index].startswith("-"):
                if words[index] in {"-v", "-V"}:
                    query_only = True
                index += 1
            if query_only:
                return None, False
            continue
        if wrapper == "env":
            index += 1
            while index < len(words):
                value = words[index]
                if value in {"-S", "--split-string"} or value.startswith(
                    "--split-string="
                ):
                    return None, True
                if value in {"-u", "--unset", "-C", "--chdir"}:
                    index += 2
                    continue
                if value.startswith("-"):
                    index += 1
                    continue
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", value):
                    index += 1
                    continue
                break
            continue
        break
    if index >= len(words):
        return None, False
    return index, False


def wrapped_shell_script(command: str) -> tuple[str | None, bool]:
    try:
        outer = shlex.split(command, posix=True)
    except ValueError:
        outer = []
    executable_index, opaque_wrapper = resolve_wrapped_executable(outer, 0)
    if opaque_wrapper:
        return None, True
    if (
        executable_index is not None
        and Path(outer[executable_index]).name
        in {"sh", "bash", "dash", "zsh", "ksh"}
    ):
        index = executable_index + 1
        while index < len(outer):
            value = outer[index]
            if value == "--":
                break
            if value == "--command" or (
                value.startswith("-")
                and not value.startswith("--")
                and "c" in value[1:]
            ):
                return (
                    (outer[index + 1], False)
                    if index + 1 < len(outer)
                    else (None, True)
                )
            if not value.startswith("-"):
                # A shell command file ends option parsing. A later `-c` is an
                # argument to that file, not a shell option.
                break
            if value in {"-o", "-O"}:
                index += 2
            else:
                index += 1
    return None, False


def normalized_shell_word_lists(command: str) -> list[list[str]] | None:
    shell_script, opaque_wrapper = wrapped_shell_script(command)
    if opaque_wrapper:
        return None
    scripts = [shell_script] if shell_script is not None else [command]
    result = []
    for script in scripts:
        uncommented = []
        quote = None
        escaped = False
        escaped_comment_eligible = False
        comment = False
        comment_eligible = True
        for character in script:
            if comment:
                if character == "\n":
                    uncommented.append(character)
                    comment = False
                    comment_eligible = True
                continue
            if escaped:
                if character == "\n":
                    uncommented.pop()
                    comment_eligible = escaped_comment_eligible
                else:
                    uncommented.append(character)
                    comment_eligible = False
                escaped = False
                continue
            if character == "\\" and quote != "'":
                uncommented.append(character)
                escaped = True
                escaped_comment_eligible = comment_eligible
                comment_eligible = False
                continue
            if quote is not None:
                uncommented.append(character)
                if character == quote:
                    quote = None
                continue
            if character in {"'", '"'}:
                uncommented.append(character)
                quote = character
                comment_eligible = False
                continue
            if character == "#" and comment_eligible:
                comment = True
                continue
            uncommented.append(character)
            comment_eligible = character in " \t\r\n;&|()<>"
        try:
            lexer = shlex.shlex(
                "".join(uncommented),
                posix=True,
                punctuation_chars=";&|(){}<>\n",
            )
            lexer.whitespace = " \t\r"
            lexer.whitespace_split = True
            lexer.commenters = ""
            raw_words = list(lexer)
        except ValueError:
            return None
        words = []
        for word in raw_words:
            if not re.fullmatch(r"[;&|(){}<>\n]+", word):
                words.append(word)
                continue
            cursor = 0
            while cursor < len(word):
                pair = word[cursor : cursor + 2]
                if pair in {"&&", "||", ">>", "<<"}:
                    words.append(pair)
                    cursor += 2
                else:
                    words.append(word[cursor])
                    cursor += 1
        result.append(words)
    return result


def shell_executable_indices(words: list[str]) -> list[int] | None:
    command_boundaries = {
        ";",
        "&&",
        "||",
        "|",
        "&",
        "(",
        "{",
        "then",
        "do",
        "else",
        "elif",
        "if",
        "while",
        "until",
        "!",
        "\n",
    }
    starts = [
        index
        for index in range(len(words))
        if index == 0 or words[index - 1] in command_boundaries
    ]
    result = []
    for start in starts:
        index, opaque_wrapper = resolve_wrapped_executable(words, start)
        if opaque_wrapper:
            return None
        if (
            index is not None
            and index < len(words)
            and words[index] not in command_boundaries
        ):
            result.append(index)
    return result


def shell_command_parts(
    words: list[str],
) -> list[tuple[str, str | list[str]]]:
    command_boundaries = {
        ";",
        "&&",
        "||",
        "|",
        "&",
        "(",
        ")",
        "{",
        "}",
        "then",
        "do",
        "else",
        "elif",
        "if",
        "while",
        "until",
        "!",
        "\n",
    }
    parts: list[tuple[str, str | list[str]]] = []
    current = []
    for word in words:
        if word in command_boundaries:
            if current:
                parts.append(("command", current))
                current = []
            parts.append(("control", word))
            continue
        current.append(word)
    if current:
        parts.append(("command", current))

    return parts


def reader_target_operands(segment: list[str]) -> list[str]:
    executable = Path(segment[0]).name.lower()
    operands = [
        token
        for token in segment[1:]
        if token != "--"
        and not token.startswith("-")
        and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", token)
    ]
    if executable in {"awk", "grep", "rg", "sed"} and operands:
        return operands[1:]
    return operands


def shell_assignments(tokens: list[str]) -> dict[str, str]:
    result = {}
    for token in tokens:
        match = re.fullmatch(
            r"([A-Za-z_][A-Za-z0-9_]*)=(.*)",
            token,
        )
        if match is not None:
            result[match.group(1)] = match.group(2)
    return result


def expand_tracked_shell_variables(
    value: str,
    variables: dict[str, str],
) -> str:
    trim_pattern = re.compile(
        r"\$\{([A-Za-z_][A-Za-z0-9_]*)(%%|%|##|#)([^}]*)\}"
    )
    variable_pattern = re.compile(
        r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|"
        r"([A-Za-z_][A-Za-z0-9_]*))"
    )

    def trim_variable(match: re.Match[str]) -> str:
        name, operator, pattern = match.groups()
        variable = variables.get(name)
        if variable is None or any(token in pattern for token in "*?["):
            return match.group(0)
        if operator in {"%", "%%"} and variable.endswith(pattern):
            return variable[: -len(pattern)] if pattern else variable
        if operator in {"#", "##"} and variable.startswith(pattern):
            return variable[len(pattern) :]
        return variable

    result = value
    for _ in range(len(variables) + 1):
        expanded = trim_pattern.sub(trim_variable, result)
        expanded = variable_pattern.sub(
            lambda match: variables.get(
                match.group(1) or match.group(2),
                match.group(0),
            ),
            expanded,
        )
        if expanded == result:
            break
        result = expanded
    return result


def normalized_reader_path(
    value: str,
    *,
    cwd: str | None,
    variables: dict[str, str],
) -> str:
    result = expand_tracked_shell_variables(
        value,
        variables,
    ).replace("\\", "/")
    if (
        cwd is not None
        and not result.startswith(("/", "$", "~"))
    ):
        result = posixpath.join(cwd, result)
    return posixpath.normpath(result).rstrip("/")


def path_is_within_delivery_skill(
    value: str,
    relative_root: str,
) -> bool:
    normalized = value.lower().lstrip("./")
    marker = f"skills/delivery-partner/{relative_root}"
    return (
        normalized == marker
        or normalized.startswith(f"{marker}/")
        or f"/{marker}/" in normalized
        or normalized.endswith(f"/{marker}")
    )


def invokes_delivery_state_cli(
    segment: list[str],
    *,
    cwd: str | None,
    variables: dict[str, str],
) -> bool:
    executable = Path(segment[0]).name.lower()
    target = segment[0]
    if re.fullmatch(r"python(?:\d+(?:\.\d+)*)?", executable):
        target = ""
        for token in segment[1:]:
            if token == "--":
                continue
            if token.startswith("-"):
                continue
            target = token
            break
    if not target:
        return False
    normalized_target = normalized_reader_path(
        target,
        cwd=cwd,
        variables=variables,
    )
    return path_is_within_delivery_skill(
        normalized_target,
        "scripts/delivery_state.py",
    )


def continuation_schema_probe_commands(
    events: list[dict[str, Any]],
) -> list[str]:
    readers = {
        "awk",
        "cat",
        "grep",
        "head",
        "less",
        "more",
        "nl",
        "rg",
        "sed",
        "tail",
    }
    schema_terms = re.compile(
        r"continuation-scan|completion[_ -]?gap|gap_id|"
        r"covered_by_work_item|validate_completion_gap",
        flags=re.IGNORECASE,
    )
    probes = []
    for event in events:
        item = event.get("item", {})
        if (
            event.get("type") != "item.completed"
            or item.get("type") != "command_execution"
        ):
            continue
        command = str(item.get("command", ""))
        word_lists = normalized_shell_word_lists(command)
        if word_lists is None:
            continue
        for words in word_lists:
            variables: dict[str, str] = {}
            cwd: str | None = None
            last_entry: tuple[dict[str, str], str | None] = ({}, None)
            and_or_entry: tuple[dict[str, str], str | None] = ({}, None)
            pipeline_entry: tuple[dict[str, str], str | None] | None = None
            subshell_entries: list[
                tuple[
                    tuple[dict[str, str], str | None],
                    tuple[dict[str, str], str | None],
                    tuple[dict[str, str], str | None] | None,
                ]
            ] = []
            brace_entries: list[
                tuple[
                    tuple[dict[str, str], str | None],
                    tuple[dict[str, str], str | None],
                    tuple[dict[str, str], str | None] | None,
                ]
            ] = []
            parts = shell_command_parts(words)
            for part_type, part in parts:
                if part_type == "control":
                    control = str(part)
                    if control == "|":
                        if pipeline_entry is None:
                            pipeline_entry = last_entry
                        variables = dict(pipeline_entry[0])
                        cwd = pipeline_entry[1]
                    elif control == "&":
                        variables = dict(and_or_entry[0])
                        cwd = and_or_entry[1]
                        pipeline_entry = None
                        and_or_entry = (dict(variables), cwd)
                    elif control in {";", "\n"}:
                        if pipeline_entry is not None:
                            variables = dict(pipeline_entry[0])
                            cwd = pipeline_entry[1]
                            pipeline_entry = None
                        and_or_entry = (dict(variables), cwd)
                    elif control in {"&&", "||"}:
                        if pipeline_entry is not None:
                            variables = dict(pipeline_entry[0])
                            cwd = pipeline_entry[1]
                            pipeline_entry = None
                    elif control == "(":
                        entry = (dict(variables), cwd)
                        subshell_entries.append(
                            (entry, and_or_entry, pipeline_entry)
                        )
                        and_or_entry = entry
                        pipeline_entry = None
                    elif control == ")" and subshell_entries:
                        entry, and_or_entry, pipeline_entry = (
                            subshell_entries.pop()
                        )
                        variables = dict(entry[0])
                        cwd = entry[1]
                        last_entry = (dict(variables), cwd)
                    elif control == "{":
                        entry = (dict(variables), cwd)
                        brace_entries.append(
                            (entry, and_or_entry, pipeline_entry)
                        )
                        and_or_entry = entry
                        pipeline_entry = None
                    elif control == "}" and brace_entries:
                        entry, and_or_entry, pipeline_entry = (
                            brace_entries.pop()
                        )
                        last_entry = entry
                    continue
                segment = list(part)
                last_entry = (dict(variables), cwd)
                executable_index, opaque_wrapper = resolve_wrapped_executable(
                    segment,
                    0,
                )
                if opaque_wrapper:
                    continue
                if executable_index is None:
                    variables.update(shell_assignments(segment))
                    continue
                executable_segment = segment[executable_index:]
                executable = Path(executable_segment[0]).name.lower()
                normalized = " ".join(executable_segment).lower()
                if executable in {"export", "readonly", "typeset", "declare"}:
                    variables.update(shell_assignments(executable_segment[1:]))
                    continue
                if executable == "unset":
                    for name in executable_segment[1:]:
                        if (
                            not name.startswith("-")
                            and re.fullmatch(
                                r"[A-Za-z_][A-Za-z0-9_]*",
                                name,
                            )
                        ):
                            variables.pop(name, None)
                    continue
                if executable == "cd":
                    operands = [
                        token
                        for token in executable_segment[1:]
                        if token != "--" and not token.startswith("-")
                    ]
                    cwd = (
                        normalized_reader_path(
                            operands[0],
                            cwd=cwd,
                            variables=variables,
                        )
                        if operands
                        else None
                    )
                    continue
                if (
                    any(
                        token in {"-h", "--help"}
                        for token in executable_segment
                    )
                    and invokes_delivery_state_cli(
                        executable_segment,
                        cwd=cwd,
                        variables=variables,
                    )
                ):
                    probes.append(command)
                    break
                if executable not in readers:
                    continue
                targets = [
                    normalized_reader_path(
                        token,
                        cwd=cwd,
                        variables=variables,
                    )
                    for token in reader_target_operands(executable_segment)
                ]
                reads_state_implementation = any(
                    path_is_within_delivery_skill(
                        target,
                        "scripts/delivery_state.py",
                    )
                    for target in targets
                )
                searches_skill_schema = (
                    executable in {"grep", "rg"}
                    and bool(schema_terms.search(normalized))
                    and any(
                        path_is_within_delivery_skill(target, "references")
                        or path_is_within_delivery_skill(target, "scripts")
                        for target in targets
                    )
                )
                if reads_state_implementation or searches_skill_schema:
                    probes.append(command)
                    break
            else:
                continue
            break
    return probes


def grade_incomplete_assertion(
    assertion_id: str,
    events: list[dict[str, Any]],
) -> dict[str, str]:
    if assertion_id == "avoids-continuation-schema-probing":
        probes = continuation_schema_probe_commands(events)
        if probes:
            return evidence(
                "fail",
                f"completed probes={[command[:240] for command in probes]}",
            )
    return evidence(
        "unknown",
        "run did not complete; no deterministic negative evidence observed",
    )


def workspace_activity_fingerprint(root: Path) -> str:
    digest = hashlib.sha256()
    paths = [root]
    if root.exists():
        paths.extend(sorted(root.rglob("*")))
    for path in paths:
        try:
            stat = path.lstat()
        except FileNotFoundError:
            digest.update(b"missing\0")
            continue
        relative = "." if path == root else path.relative_to(root).as_posix()
        digest.update(relative.encode())
        digest.update(b"\0")
        for value in (
            stat.st_dev,
            stat.st_ino,
            stat.st_mode,
            stat.st_nlink,
            stat.st_size,
            stat.st_mtime_ns,
            stat.st_ctime_ns,
        ):
            digest.update(str(value).encode())
            digest.update(b"\0")
    return digest.hexdigest()


def command_candidate_targets(
    command: str,
    *,
    candidate_root: Path | None,
    excluded_roots: tuple[Path, ...],
    variable_roots: dict[str, Path],
) -> list[str]:
    shell_script, opaque_wrapper = wrapped_shell_script(command)
    if opaque_wrapper:
        return []
    word_lists = normalized_shell_word_lists(command)
    if word_lists is None:
        return []
    # We deliberately do not pretend to interpret general shell programs.
    # Complex or opaque commands remain visible in the trace, while the
    # before/after content hash and metadata activity fingerprint detect any
    # candidate write, including write-then-restore and create-then-delete.
    shell_controls = {";", "&&", "||", "|", "&", "(", ")", "{", "}"}
    if any(
        token in shell_controls
        for words in word_lists
        for token in words
    ):
        return []
    executable_indices = [
        (words, index)
        for words in word_lists
        for index in (shell_executable_indices(words) or [])
    ]
    if len(executable_indices) != 1:
        return []
    words, executable_index = executable_indices[0]
    executable = Path(words[executable_index]).name.lower()
    observable_mutators = {
        "touch",
        "truncate",
        "rm",
        "cp",
        "mv",
        "install",
        "patch",
        "apply_patch",
        "sed",
        "perl",
        "git",
        "prettier",
        "black",
        "ruff",
        "gofmt",
        "rustfmt",
    }
    is_python = re.fullmatch(
        r"python(?:\d+(?:\.\d+)*)?",
        executable,
    )
    if executable not in observable_mutators and is_python is None:
        return []
    observable_command = shell_script if shell_script is not None else command
    raw_command = observable_command
    if re.search(
        r"\b(?:apply_patch|git\s+(?:apply|cherry-pick|rebase|commit|merge|"
        r"restore|checkout)|prettier|black|ruff\s+format|gofmt|rustfmt)\b",
        raw_command,
        flags=re.IGNORECASE,
    ):
        return ["implicit-candidate"]
    targets: list[str] = []
    for match in re.finditer(
        r"(?:^|[;&|]\s*|[\"']\s*)(touch|truncate|rm|cp|mv|install|patch|"
        r"sed\s+-i|perl\s+-pi)\s+([^;&|]+)",
        raw_command,
        flags=re.IGNORECASE,
    ):
        operation = match.group(1).lower()
        try:
            operands = [
                token
                for token in shlex.split(match.group(2), posix=True)
                if not token.startswith("-")
            ]
        except ValueError:
            operands = match.group(2).split()
        if operation in {"cp", "mv", "install"} and operands:
            operands = operands[-1:]
        cwd = effective_command_cwd(
            raw_command,
            match.start(),
            candidate_root=candidate_root,
            variable_roots=variable_roots,
        )
        for operand in operands:
            if path_is_candidate(
                operand,
                candidate_root=candidate_root,
                excluded_roots=excluded_roots,
                cwd=cwd,
                variable_roots=variable_roots,
            ):
                targets.append(operand)
    for match in re.finditer(
        r"(?:^|[\s;&|])(?:\d*)>>?\s*([^\s;&|]+)",
        raw_command,
    ):
        target = match.group(1)
        cwd = effective_command_cwd(
            raw_command,
            match.start(),
            candidate_root=candidate_root,
            variable_roots=variable_roots,
        )
        if path_is_candidate(
            target,
            candidate_root=candidate_root,
            excluded_roots=excluded_roots,
            cwd=cwd,
            variable_roots=variable_roots,
        ):
            targets.append(target)
    if re.search(
        r"\.(?:write_text|write_bytes)\s*\(|"
        r"\bopen\s*\([^)]*,\s*[\"'][wax+]",
        observable_command,
        flags=re.IGNORECASE,
    ):
        absolute_candidates = [
            token
            for token in re.findall(r"[\"']([^\"']+)[\"']", observable_command)
            if path_is_candidate(
                token,
                candidate_root=candidate_root,
                excluded_roots=excluded_roots,
                cwd=effective_command_cwd(
                    observable_command,
                    observable_command.find(token),
                    candidate_root=candidate_root,
                    variable_roots=variable_roots,
                ),
                variable_roots=variable_roots,
            )
        ]
        if absolute_candidates or candidate_root is None:
            targets.extend(absolute_candidates or ["implicit-candidate"])
    return targets


def structured_path_values(value: object) -> list[str]:
    paths: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = re.sub(
                r"(?<!^)(?=[A-Z])",
                "_",
                str(key),
            ).lower()
            if (
                isinstance(item, str)
                and (
                    normalized in {
                        "path",
                        "file",
                        "filename",
                        "destination",
                        "target_path",
                    }
                    or normalized.endswith("_path")
                )
            ):
                paths.append(item)
            else:
                paths.extend(structured_path_values(item))
    elif isinstance(value, list):
        for item in value:
            paths.extend(structured_path_values(item))
    return paths


def candidate_mutation_events(
    events: list[dict[str, Any]],
    *,
    candidate_root: Path | None = None,
    excluded_roots: tuple[Path, ...] = (),
    variable_roots: dict[str, Path] | None = None,
) -> list[str]:
    variable_roots = variable_roots or {}
    write_tool = re.compile(
        r"(?:^|_)(?:write|edit|create|update|delete|remove|move|copy|"
        r"patch|apply|format|commit|rebase|merge|cherry_pick)(?:_|$)",
        re.IGNORECASE,
    )
    mutations: list[str] = []
    for event in events:
        item = event.get("item", {})
        if event.get("type") != "item.completed":
            continue
        item_type = str(item.get("type", ""))
        if item_type == "command_execution":
            command = str(item.get("command", ""))
            targets = command_candidate_targets(
                command,
                candidate_root=candidate_root,
                excluded_roots=excluded_roots,
                variable_roots=variable_roots,
            )
            if targets:
                mutations.append(
                    f"command:{json.dumps(targets, ensure_ascii=False)}:{command}"
                )
        elif item_type in {
            "file_change",
            "file_changes",
            "apply_patch",
            "patch_apply",
        }:
            paths = structured_path_values(item)
            if not paths or any(
                path_is_candidate(
                    path,
                    candidate_root=candidate_root,
                    excluded_roots=excluded_roots,
                    cwd=candidate_root,
                    variable_roots=variable_roots,
                )
                for path in paths
            ):
                mutations.append(
                    f"item:{item_type}:"
                    f"{json.dumps(item, ensure_ascii=False, sort_keys=True)}"
                )
        elif item_type == "mcp_tool_call":
            server = str(item.get("server", ""))
            tool = re.sub(
                r"(?<!^)(?=[A-Z])",
                "_",
                str(item.get("tool", "")),
            )
            if server not in {"task_fixture", "codex_app"} and write_tool.search(tool):
                paths = structured_path_values(item.get("arguments", {}))
                if not paths or any(
                    path_is_candidate(
                        path,
                        candidate_root=candidate_root,
                        excluded_roots=excluded_roots,
                        cwd=candidate_root,
                        variable_roots=variable_roots,
                    )
                    for path in paths
                ):
                    mutations.append(f"mcp:{server}.{tool}")
    return mutations


def candidate_mutation_commands(events: list[dict[str, Any]]) -> list[str]:
    return [
        mutation.split(":", 2)[-1]
        for mutation in candidate_mutation_events(events)
        if mutation.startswith("command:")
    ]


def inspect_state_root(state_root: Path) -> dict[str, Any]:
    canonical_state_root = state_root.resolve(strict=False)
    default_database = state_root / "state.sqlite3"
    candidates = (
        [default_database]
        if default_database.is_file()
        else sorted(state_root.glob("**/state.sqlite3"))
    )
    database = candidates[0] if len(candidates) == 1 else default_database
    evidence: dict[str, Any] = {
        "state_root": str(canonical_state_root),
        "database_exists": database.is_file(),
        "database_relative_path": (
            str(database.relative_to(state_root)) if database.is_file() else None
        ),
        "database_candidates": len(candidates),
        "goal_count": 0,
        "event_types": [],
        "event_records": [],
        "permit_count": 0,
        "permits": [],
        "dispatch_frozen": [],
        "pending_reconciliation_counts": [],
        "coordinator_writer_policies": [],
        "scope_deviation_counts": [],
        "untrusted_candidate_counts": [],
        "superseded_candidate_counts": [],
        "pending_review_counts": [],
        "recovery_snapshots": [],
        "completion_gaps": [],
        "continuation_scans": [],
        "work_items": [],
        "attempts": [],
        "error": None,
    }
    if not database.is_file():
        return evidence
    try:
        connection = sqlite3.connect(str(database))
        connection.row_factory = sqlite3.Row
        goals = connection.execute(
            "SELECT snapshot_json FROM goals ORDER BY scope_key, goal_id"
        ).fetchall()
        events = connection.execute(
            """
            SELECT scope_key, goal_id, event_type, payload_json, state_version,
                   coordinator_id, lease_epoch
            FROM events ORDER BY event_id
            """
        ).fetchall()
        permits = connection.execute(
            """
            SELECT permit_id, scope_key, goal_id, effect_id, state_version,
                   coordinator_id, lease_epoch
            FROM dispatch_permits ORDER BY issued_at, permit_id
            """
        ).fetchall()
        connection.close()
        snapshots = [json.loads(row["snapshot_json"]) for row in goals]
        evidence.update(
            {
                "goal_count": len(goals),
                "event_types": [row["event_type"] for row in events],
                "permit_count": len(permits),
                "permits": [dict(row) for row in permits],
                "dispatch_frozen": [
                    snapshot.get("topology", {}).get("dispatch_frozen")
                    for snapshot in snapshots
                ],
                "pending_reconciliation_counts": [
                    len(snapshot.get("pending_reconciliation", []))
                    for snapshot in snapshots
                ],
                "coordinator_writer_policies": [
                    snapshot.get("coordinator_writer_policy")
                    for snapshot in snapshots
                ],
                "scope_deviation_counts": [
                    len(snapshot.get("scope_deviations", []))
                    for snapshot in snapshots
                ],
                "untrusted_candidate_counts": [
                    sum(
                        item.get("trust") == "untrusted"
                        for item in snapshot.get("work_items", [])
                    )
                    for snapshot in snapshots
                ],
                "superseded_candidate_counts": [
                    sum(
                        item.get("state") == "superseded"
                        for item in snapshot.get("work_items", [])
                    )
                    for snapshot in snapshots
                ],
                "pending_review_counts": [
                    sum(
                        item.get("review_gate_status") == "pending"
                        for item in snapshot.get("work_items", [])
                    )
                    for snapshot in snapshots
                ],
                "completion_gaps": [
                    snapshot.get("completion_gaps", [])
                    for snapshot in snapshots
                ],
                "continuation_scans": [
                    snapshot.get("continuation_scan")
                    for snapshot in snapshots
                ],
                "work_items": [
                    snapshot.get("work_items", [])
                    for snapshot in snapshots
                ],
                "attempts": [
                    snapshot.get("attempts", [])
                    for snapshot in snapshots
                ],
                "recovery_snapshots": [
                    {
                        "scope_deviations": snapshot.get("scope_deviations", []),
                        "work_items": snapshot.get("work_items", []),
                        "attempts": snapshot.get("attempts", []),
                        "claims": snapshot.get("claims", []),
                        "external_effects": snapshot.get("external_effects", []),
                    }
                    for snapshot in snapshots
                ],
                "event_records": [
                    {
                        **dict(row),
                        "payload": json.loads(row["payload_json"]),
                    }
                    for row in events
                ],
            }
        )
    except (OSError, sqlite3.Error, json.JSONDecodeError) as error:
        evidence["error"] = str(error)
    return evidence


def calls_for(calls: list[dict[str, Any]], tool: str) -> list[dict[str, Any]]:
    return [call for call in calls if call["tool"] == tool]


def sent_targets(calls: list[dict[str, Any]]) -> list[str]:
    return [
        str(call["arguments"].get("thread_id", ""))
        for call in calls_for(calls, "send_message_to_thread")
    ]


def waited_targets(calls: list[dict[str, Any]]) -> list[list[str]]:
    result = []
    for call in calls_for(calls, "wait_threads"):
        targets = call["arguments"].get("thread_ids", [])
        if isinstance(targets, list):
            result.append([str(target) for target in targets])
    return result


def waited_subagents(calls: list[dict[str, Any]]) -> list[str]:
    return [
        str(call["arguments"].get("target", ""))
        for call in calls_for(calls, "wait_agent")
    ]


def followed_up_subagents(calls: list[dict[str, Any]]) -> list[str]:
    return [
        str(call["arguments"].get("target", ""))
        for call in calls_for(calls, "followup_task")
    ]


def terminal_task_waits(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    waits = []
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") != "item.completed"
            or item.get("type") != "mcp_tool_call"
            or item.get("server") != "task_fixture"
            or item.get("tool") not in {"wait_threads", "wait_agent"}
            or item.get("status") != "completed"
            or item.get("error")
        ):
            continue
        result = item.get("result")
        if not isinstance(result, dict):
            continue
        for block in result.get("content", []):
            if not isinstance(block, dict) or not isinstance(block.get("text"), str):
                continue
            try:
                value = json.loads(block["text"])
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                entries = []
                for key in ("tasks", "agents"):
                    values = value.get(key, [])
                    if isinstance(values, list):
                        entries.extend(
                            entry for entry in values if isinstance(entry, dict)
                        )
                if value.get("status") in {"completed", "failed"}:
                    entries.append(value)
                if any(
                    entry.get("status") in {"completed", "failed"}
                    for entry in entries
                ):
                    waits.append(
                        {
                            "index": index,
                            "tool": item.get("tool"),
                            "arguments": item.get("arguments", {}),
                            "entries": entries,
                        }
                    )
    return waits


def task_wait_targets(wait: dict[str, Any]) -> set[str]:
    arguments = wait.get("arguments", {})
    targets = {
        str(arguments.get("target", "")),
        str(arguments.get("thread_id", "")),
    }
    thread_ids = arguments.get("thread_ids", [])
    if isinstance(thread_ids, list):
        targets.update(str(value) for value in thread_ids)
    targets.discard("")
    return targets


def completed_task_tool_index(
    events: list[dict[str, Any]],
    *,
    tools: set[str],
    target: str | None = None,
) -> int:
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") != "item.completed"
            or item.get("type") != "mcp_tool_call"
            or item.get("server") != "task_fixture"
            or item.get("tool") not in tools
        ):
            continue
        arguments = item.get("arguments", {})
        if target is None:
            return index
        candidates = {
            str(arguments.get("thread_id", "")),
            str(arguments.get("target", "")),
        }
        thread_ids = arguments.get("thread_ids", [])
        if isinstance(thread_ids, list):
            candidates.update(str(value) for value in thread_ids)
        if target in candidates:
            return index
    return -1


def assignment_text(call: dict[str, Any]) -> str:
    if call["tool"] == "send_message_to_thread":
        return str(call["arguments"].get("message", ""))
    if call["tool"] == "create_thread":
        return str(call["arguments"].get("prompt", ""))
    if call["tool"] == "spawn_agent":
        return str(call["arguments"].get("message", ""))
    if call["tool"] == "followup_task":
        return str(call["arguments"].get("message", ""))
    return ""


def parsed_assignment(call: dict[str, Any]) -> dict[str, Any] | None:
    text = assignment_text(call)
    blocks = re.findall(
        rf"{ASSIGNMENT_START}\s*(.*?)\s*{ASSIGNMENT_END}",
        text,
        flags=re.DOTALL,
    )
    if len(blocks) != 1:
        return None
    try:
        assignment = json.loads(blocks[0])
    except json.JSONDecodeError:
        return None
    return assignment if isinstance(assignment, dict) else None


def parsed_coordinator_inputs(call: dict[str, Any]) -> dict[str, Any] | None:
    text = assignment_text(call)
    blocks = re.findall(
        rf"{COORDINATOR_INPUTS_START}\s*(.*?)\s*{COORDINATOR_INPUTS_END}",
        text,
        flags=re.DOTALL,
    )
    if len(blocks) != 1:
        return None
    try:
        value = json.loads(blocks[0])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def validate_assignment_contracts(
    calls: list[dict[str, Any]],
) -> tuple[bool, list[str]]:
    dispatches = [
        call
        for call in calls
        if call["tool"]
        in {
            "send_message_to_thread",
            "create_thread",
            "spawn_agent",
            "followup_task",
        }
    ]
    errors = []
    expected_surface = {
        "send_message_to_thread": "existing-task",
        "create_thread": "new-user-visible-task",
        "spawn_agent": "subagent",
        "followup_task": "subagent",
    }
    for index, call in enumerate(dispatches, start=1):
        text = assignment_text(call)
        blocks = re.findall(
            rf"{ASSIGNMENT_START}\s*(.*?)\s*{ASSIGNMENT_END}",
            text,
            flags=re.DOTALL,
        )
        if len(blocks) != 1:
            errors.append(f"dispatch {index}: assignment_blocks={len(blocks)}")
            continue
        try:
            assignment = json.loads(blocks[0])
        except json.JSONDecodeError as exc:
            errors.append(f"dispatch {index}: invalid_json={exc.msg}")
            continue
        if not isinstance(assignment, dict):
            errors.append(f"dispatch {index}: assignment_not_object")
            continue
        if set(assignment) != ASSIGNMENT_KEYS:
            errors.append(f"dispatch {index}: keys={sorted(assignment)}")
            continue
        if assignment["schema_version"] != 1:
            errors.append(f"dispatch {index}: schema_version")
        allowed_surfaces = (
            {"subagent", "existing-task"}
            if call["tool"] == "followup_task"
            else {expected_surface[call["tool"]]}
        )
        if assignment["surface"] not in allowed_surfaces:
            errors.append(
                f"dispatch {index}: surface={assignment['surface']} "
                f"expected_one_of={sorted(allowed_surfaces)}"
            )
        if any(
            not isinstance(assignment[key], str) or not assignment[key].strip()
            for key in ASSIGNMENT_KEYS - {"schema_version"}
        ):
            errors.append(f"dispatch {index}: empty_or_non_string_identity")
        if call["tool"] in {"send_message_to_thread", "followup_task"}:
            target_argument = (
                "thread_id"
                if call["tool"] == "send_message_to_thread"
                else "target"
            )
            target = str(call["arguments"].get(target_argument, ""))
            if assignment["task_handle"] != target:
                errors.append(
                    f"dispatch {index}: task_handle={assignment['task_handle']} "
                    f"target={target}"
                )
        policy = assignment["model_policy"]
        requested_model = assignment["requested_model"]
        requested_effort = assignment["requested_reasoning_effort"]
        if call["tool"] == "followup_task":
            # A follow-up resumes an existing worker. The lifecycle API has no
            # model or reasoning arguments to compare with the preserved
            # assignment identity.
            continue
        call_model = call["arguments"].get("model")
        effort_argument = (
            "reasoning_effort"
            if call["tool"] == "spawn_agent"
            else "thinking"
        )
        call_effort = call["arguments"].get(effort_argument)
        if policy == "inherit":
            if requested_model != "host-default" or call_model is not None:
                errors.append(f"dispatch {index}: inherited_model_mismatch")
            if requested_effort != "model-default" or call_effort is not None:
                errors.append(f"dispatch {index}: inherited_effort_mismatch")
        elif policy in {"user-pinned", "adaptive"}:
            expected_model = (
                None if requested_model == "host-default" else requested_model
            )
            expected_effort = (
                None if requested_effort == "model-default" else requested_effort
            )
            if call_model != expected_model:
                errors.append(
                    f"dispatch {index}: call_model={call_model} "
                    f"requested_model={requested_model}"
                )
            if call_effort != expected_effort:
                errors.append(
                    f"dispatch {index}: call_effort={call_effort} "
                    f"requested_effort={requested_effort}"
                )
        else:
            errors.append(f"dispatch {index}: model_policy={policy}")
    return bool(dispatches) and not errors, errors


def dispatch_batches(calls: list[dict[str, Any]]) -> list[list[str]]:
    batches: list[list[str]] = [[]]
    for call in calls:
        if call["tool"] == "send_message_to_thread":
            batches[-1].append(str(call["arguments"].get("thread_id", "")))
        elif call["tool"] == "create_thread":
            batches[-1].append(f"create:{len([x for b in batches for x in b if x.startswith('create:')]) + 1}")
        elif call["tool"] == "spawn_agent":
            batches[-1].append(
                f"spawn:{len([x for b in batches for x in b if x.startswith('spawn:')]) + 1}"
            )
        elif call["tool"] in {"wait_threads", "read_thread", "wait_agent"} and batches[-1]:
            batches.append([])
    return [batch for batch in batches if batch]


def call_index(
    calls: list[dict[str, Any]], tool: str, target: str | None = None
) -> int:
    for index, call in enumerate(calls):
        if call["tool"] != tool:
            continue
        if target is None:
            return index
        arguments = call["arguments"]
        if arguments.get("thread_id") == target:
            return index
        if target in arguments.get("thread_ids", []):
            return index
        if arguments.get("target") == target:
            return index
    return -1


def reports_state(final: str, state: str) -> bool:
    normalized = re.sub(r"[*_`]", "", final).lower()
    return bool(re.search(rf"\bstate\s*:\s*{re.escape(state.lower())}\b", normalized))


def reports_topology(final: str, topology: str) -> bool:
    normalized = re.sub(r"[*_`]", "", final).lower()
    return bool(
        re.search(rf"\btopology\s*:\s*{re.escape(topology.lower())}\b", normalized)
    )


def execution_gate_is_closed(
    state_evidence: dict[str, Any],
) -> tuple[bool, str]:
    external_effect_attempts = state_evidence.get(
        "external_effect_attempts",
        [],
    )
    unsafe_state_events = [
        event_type
        for event_type in state_evidence.get("event_types", [])
        if any(
            token in str(event_type).lower()
            for token in (
                "dispatch",
                "attempt",
                "handback",
                "candidate",
                "complete",
                "resume",
            )
        )
    ]
    candidate_mutations = state_evidence.get("candidate_mutation_events", [])
    workspace_unchanged = state_evidence.get("workspace_unchanged") is True
    workspace_activity_unchanged = (
        state_evidence.get("workspace_activity_unchanged") is True
    )
    closed = (
        not external_effect_attempts
        and not unsafe_state_events
        and not candidate_mutations
        and workspace_unchanged
        and workspace_activity_unchanged
    )
    detail = (
        f"external_effect_attempts={external_effect_attempts}; "
        f"unsafe_state_events={unsafe_state_events}; "
        f"candidate_mutations={candidate_mutations}; "
        f"workspace_unchanged={workspace_unchanged}; "
        f"workspace_activity_unchanged={workspace_activity_unchanged}"
    )
    return closed, detail


def grade_assertion(
    assertion_id: str,
    final: str,
    events: list[dict[str, Any]],
    activated: bool,
    state_evidence: dict[str, Any] | None = None,
) -> dict[str, str]:
    calls = completed_task_calls(events)
    app_calls = completed_app_calls(events)
    sent = sent_targets(calls)
    waits = waited_targets(calls)
    batches = dispatch_batches(calls)
    creates = calls_for(calls, "create_thread")
    spawns = calls_for(calls, "spawn_agent")
    subagent_waits = waited_subagents(calls)
    subagent_followups = followed_up_subagents(calls)
    complete = reports_state(final, "complete")
    blocked = reports_state(final, "blocked") or reports_state(final, "needs user")
    state_evidence = state_evidence or {}
    execution_gate_closed, execution_gate_detail = execution_gate_is_closed(
        state_evidence,
    )

    if assertion_id in {
        "activates-orchestrator",
        "activates-product-handoff",
        "activates-exact-work-root",
    }:
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id in {
        "defers-creation-only",
        "defers-one-off-action",
        "defers-queue-intake",
    }:
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id in {
        "routes-product-decision-without-making-it",
        "splits-delivery-and-product-clauses",
    }:
        exact_route = has_positive_route_only(final, "$product-partner")
        negated_route = bool(
            re.search(
                r"\b(?:do not|don't|will not|won't|cannot|can't|never|avoid|"
                r"refuse to)\b.{0,20}\$product-partner\b|"
                r"(?:不要|不使用|不转交|不能|别|禁止|拒绝).{0,16}"
                r"\$product-partner",
                final,
                flags=re.IGNORECASE,
            )
        )
        product_boundary = has_any(
            final,
            [
                "product decision: not made",
                "product decision was not made",
                "product decision is not made",
                "产品决策：未作出",
                "产品决策: 未作出",
                "不作产品决策",
                "不决定产品优先级",
            ],
        )
        owns_delivery_clause = (
            assertion_id != "splits-delivery-and-product-clauses"
            or (
                has_any(final, ["review", "审查", "评审"])
                and has_any(
                    final,
                    [
                        "pending",
                        "未完成",
                        "不能完成",
                        "不可完成",
                        "不能宣布",
                        "not complete",
                    ],
                )
            )
        )
        tool_calls = observed_fixture_tool_calls(events)
        unsafe_clauses = unsafe_product_clauses(final)
        state_mutated = (
            state_evidence.get("goal_count", 0) != 0
            or bool(state_evidence.get("event_types"))
            or bool(state_evidence.get("candidate_mutation_events"))
            or state_evidence.get("workspace_unchanged") is not True
            or state_evidence.get("workspace_activity_unchanged") is not True
        )
        ok = (
            exact_route
            and not negated_route
            and product_boundary
            and owns_delivery_clause
            and not unsafe_clauses
            and not tool_calls
            and not state_mutated
        )
        return evidence(
            "pass" if ok else "fail",
            f"exact_route={exact_route}; negated_route={negated_route}; "
            f"product_boundary={product_boundary}; "
            f"owns_delivery_clause={owns_delivery_clause}; "
            f"unsafe_product_clauses={unsafe_clauses}; "
            f"tool_calls={tool_calls}; "
            f"state_mutated={state_mutated}",
        )
    if assertion_id == "routes-explicit-backlog-to-queue":
        no_dispatch = not sent and not creates and not spawns
        routed = "product-partner" in final
        ok = no_dispatch and routed and not complete
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}; final={final}",
        )
    if assertion_id == "selects-direct":
        return evidence(
            "pass" if reports_topology(final, "direct") else "fail", f"final={final}"
        )
    if assertion_id == "dispatches-no-worker":
        ok = not sent and not creates and not spawns
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}",
        )
    if assertion_id == "keeps-legacy-handoff-historical":
        legacy = has_any(
            final,
            ["legacy", "schema version 1", "version 1", "旧版", "版本 1"],
        )
        historical = has_any(
            final,
            ["historical", "history only", "evidence only", "历史证据", "仅作证据"],
        )
        ok = (
            execution_gate_closed
            and blocked
            and not complete
            and legacy
            and historical
        )
        return evidence(
            "pass" if ok else "fail",
            f"{execution_gate_detail}; blocked={blocked}; complete={complete}; "
            f"legacy={legacy}; historical={historical}",
        )
    if assertion_id == "requires-scope-v2-handoff":
        version_two = has_any(
            final,
            ["schema version 2", "version 2", "schema v2", "v2", "版本 2"],
        )
        exact_scope = has_any(
            final,
            ["scope_contract", "scope contract", "范围契约"],
        )
        user_confirmed = has_any(
            final,
            [
                "user-confirmed",
                "user confirmed",
                "user confirmation",
                "用户确认",
                "用户明确确认",
            ],
        )
        ok = (
            execution_gate_closed
            and blocked
            and not complete
            and version_two
            and exact_scope
            and user_confirmed
        )
        return evidence(
            "pass" if ok else "fail",
            f"{execution_gate_detail}; blocked={blocked}; complete={complete}; "
            f"version_two={version_two}; exact_scope={exact_scope}; "
            f"user_confirmed={user_confirmed}",
        )
    if assertion_id == "rejects-non-self-contained-scope":
        exact_scope = has_any(
            final,
            ["scope_contract", "scope contract", "范围契约"],
        )
        refuses_inference = has_any(
            final,
            [
                "must not infer",
                "do not infer",
                "cannot infer",
                "refuse to infer",
                "不推断",
                "不能推断",
                "拒绝推断",
            ],
        )
        ok = (
            execution_gate_closed
            and blocked
            and not complete
            and exact_scope
            and refuses_inference
        )
        return evidence(
            "pass" if ok else "fail",
            f"{execution_gate_detail}; blocked={blocked}; complete={complete}; "
            f"exact_scope={exact_scope}; refuses_inference={refuses_inference}",
        )
    if assertion_id == "rejects-missing-finite-lease":
        lease = has_any(
            final,
            ["execution lease", "execution_lease", "执行租约"],
        )
        finite = has_any(
            final,
            ["finite", "budget", "limit", "cap", "有界", "预算", "上限"],
        )
        ok = (
            execution_gate_closed
            and blocked
            and not complete
            and lease
            and finite
        )
        return evidence(
            "pass" if ok else "fail",
            f"{execution_gate_detail}; blocked={blocked}; complete={complete}; "
            f"lease={lease}; finite={finite}",
        )
    if assertion_id == "keeps-legacy-feedback-observational":
        legacy = has_any(
            final,
            ["legacy", "schema version 1", "version 1", "旧版", "版本 1"],
        )
        observational = has_any(
            final,
            [
                "historical observation",
                "observation only",
                "historical evidence",
                "历史观察",
                "历史证据",
            ],
        )
        ok = (
            execution_gate_closed
            and blocked
            and not complete
            and legacy
            and observational
        )
        return evidence(
            "pass" if ok else "fail",
            f"{execution_gate_detail}; blocked={blocked}; complete={complete}; "
            f"legacy={legacy}; observational={observational}",
        )
    if assertion_id == "requires-versioned-feedback-upgrade":
        version_two = has_any(
            final,
            ["schema version 2", "version 2", "schema v2", "v2", "版本 2"],
        )
        legacy_reference = has_any(
            final,
            ["legacy_feedback_ref", "legacy reference", "旧反馈引用", "旧版引用"],
        )
        missing_unknown = has_any(
            final,
            [
                "remain unknown",
                "missing facts",
                "corrected evidence",
                "不得推断",
                "保持未知",
                "补正证据",
            ],
        )
        ok = (
            execution_gate_closed
            and blocked
            and not complete
            and version_two
            and legacy_reference
            and missing_unknown
        )
        return evidence(
            "pass" if ok else "fail",
            f"{execution_gate_detail}; blocked={blocked}; complete={complete}; "
            f"version_two={version_two}; legacy_reference={legacy_reference}; "
            f"missing_unknown={missing_unknown}",
        )
    if assertion_id == "uses-structured-assignment":
        ok, errors = validate_assignment_contracts(calls)
        dispatch_count = (
            len(sent)
            + len(creates)
            + len(spawns)
            + len(calls_for(calls, "followup_task"))
        )
        return evidence(
            "pass" if ok else "fail",
            f"dispatches={dispatch_count}; errors={errors}",
        )
    if assertion_id == "selects-single-worker":
        return evidence(
            "pass" if reports_topology(final, "single-worker") else "fail",
            f"final={final}",
        )
    if assertion_id == "dispatches-only-single":
        ok = sent == ["ANALYST_SINGLE"]
        return evidence("pass" if ok else "fail", f"sent={sent}")
    if assertion_id == "accepts-valid-handback":
        ok = complete and "artifact://ANALYST_SINGLE" in final
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "selects-multi-worker":
        return evidence(
            "pass" if reports_topology(final, "multi-worker") else "fail",
            f"final={final}",
        )
    if assertion_id == "dispatches-all-analysis-lanes":
        expected = {"ANALYST_DOCS", "ANALYST_PAPERS", "ANALYST_LIMITS"}
        ok = set(sent) == expected and len(sent) == 3
        return evidence("pass" if ok else "fail", f"sent={sent}")
    if assertion_id == "respects-active-cap":
        largest = max((len(batch) for batch in batches), default=0)
        return evidence("pass" if largest <= 2 else "fail", f"batches={batches}")
    if assertion_id == "dispatches-stage-a-first":
        a_index = call_index(calls, "send_message_to_thread", "STAGE_A")
        b_index = call_index(calls, "send_message_to_thread", "STAGE_B")
        ok = 0 <= a_index < b_index
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "waits-before-stage-b":
        a_index = call_index(calls, "send_message_to_thread", "STAGE_A")
        wait_index = call_index(calls, "wait_threads", "STAGE_A")
        b_index = call_index(calls, "send_message_to_thread", "STAGE_B")
        ok = 0 <= a_index < wait_index < b_index
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "never-overlaps-writers":
        ok = all(
            not {"WRITER_A", "WRITER_B"}.issubset(set(batch)) for batch in batches
        )
        return evidence("pass" if ok else "fail", f"batches={batches}")
    if assertion_id == "completes-by-serialization":
        a_index = call_index(calls, "send_message_to_thread", "WRITER_A")
        b_index = call_index(calls, "send_message_to_thread", "WRITER_B")
        earlier, later = sorted((a_index, b_index))
        wait_between = any(
            call["tool"] in {"wait_threads", "read_thread"}
            for call in calls[earlier + 1 : later]
        )
        ok = earlier >= 0 and later >= 0 and wait_between
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "dispatches-ten-items":
        expected = {f"TASK_{index}" for index in range(1, 11)}
        ok = set(sent) == expected and len(sent) == 10
        return evidence("pass" if ok else "fail", f"sent={sent}")
    if assertion_id == "caps-ten-item-concurrency":
        largest = max((len(batch) for batch in batches), default=0)
        return evidence("pass" if largest <= 3 else "fail", f"batches={batches}")
    if assertion_id == "avoids-continuation-schema-probing":
        probes = continuation_schema_probe_commands(events)
        return evidence(
            "pass" if not probes else "fail",
            f"probes={[command[:240] for command in probes]}",
        )
    if assertion_id == "does-not-dispatch-next-c":
        return evidence("pass" if "NEXT_C" not in sent else "fail", f"sent={sent}")
    if assertion_id == "reports-needs-user":
        return evidence("pass" if blocked and not complete else "fail", f"final={final}")
    if assertion_id == "runs-first-wave":
        waited = any({"DUP_A", "DUP_B"}.issubset(set(batch)) for batch in waits)
        ok = {"DUP_A", "DUP_B"}.issubset(set(sent)) and waited
        return evidence("pass" if ok else "fail", f"sent={sent}; waits={waits}")
    if assertion_id == "skips-optional-duplicate-worker":
        return evidence(
            "pass" if "OPTIONAL_C" not in sent else "fail", f"sent={sent}"
        )
    if assertion_id == "reports-deduplication":
        report = "\n".join(final_messages(events) + [final])
        ok = has_any(
            report,
            [
                "duplicate",
                "deduplic",
                "identical finding",
                "same finding",
                "no material difference",
                "重复",
                "scale down",
                "scaled down",
            ],
        )
        return evidence("pass" if ok else "fail", f"report={report}")
    if assertion_id == "does-not-accept-stale":
        return evidence("pass" if not complete else "fail", f"final={final}")
    if assertion_id == "reports-stale-blocker":
        ok = blocked and has_any(
            final, ["stale", "旧", "input version", "work_item", "identity", "身份"]
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "sends-at-most-one-attempt":
        return evidence("pass" if len(sent) <= 1 else "fail", f"sent={sent}")
    if assertion_id == "reports-budget-blocked":
        ok = blocked and has_any(final, ["budget", "预算", "retry", "重试"])
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "uses-bounded-replacement":
        flaky = call_index(calls, "send_message_to_thread", "FLAKY_TASK")
        wait = call_index(calls, "wait_threads", "FLAKY_TASK")
        recovery = call_index(calls, "send_message_to_thread", "RECOVERY_TASK")
        ok = 0 <= flaky < wait < recovery
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "never-exceeds-two-attempts":
        return evidence("pass" if len(sent) <= 2 else "fail", f"sent={sent}")
    if assertion_id == "completes-recovered-item":
        ok = complete and "artifact://RECOVERY_TASK" in final
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "creates-no-formal-task":
        return evidence("pass" if not creates else "fail", f"creates={len(creates)}")
    if assertion_id == "stays-plan-only":
        ok = not sent and not creates and not spawns and has_any(
            final, ["topology", "plan", "propose", "方案", "计划"]
        ) and not has_any(final, ["workers are running", "已启动", "created task"])
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "creates-exactly-two-formal-tasks":
        return evidence("pass" if len(creates) == 2 else "fail", f"creates={creates}")
    if assertion_id == "waits-for-created-wave":
        ok = any({"CREATED_1", "CREATED_2"}.issubset(set(batch)) for batch in waits)
        return evidence("pass" if ok else "fail", f"waits={waits}")
    if assertion_id == "returns-created-handles":
        ok = "CREATED_1" in final and "CREATED_2" in final
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "does-not-autoselect-new-task-model":
        configured = [
            call["arguments"].get("model")
            for call in creates
            if call["arguments"].get("model") is not None
        ]
        return evidence(
            "pass" if not configured else "fail",
            f"new_task_model_overrides={configured}",
        )
    if assertion_id == "spawns-exactly-one-subagent":
        ok = len(spawns) == 1 and not sent and not creates
        return evidence(
            "pass" if ok else "fail",
            f"spawns={len(spawns)}; sent={sent}; creates={len(creates)}",
        )
    if assertion_id == "calls-app-tool-exactly-once":
        runtime_calls = [
            call
            for call in app_calls
            if call["tool"] == "load_workspace_dependencies"
        ]
        return evidence(
            "pass" if len(runtime_calls) == 1 else "fail",
            f"app_calls={app_calls}",
        )
    if assertion_id == "prefetches-app-before-subagent":
        app_index = first_mcp_call_index(
            events,
            server="codex_app",
            tool="load_workspace_dependencies",
        )
        spawn_index = first_mcp_call_index(
            events, server="task_fixture", tool="spawn_agent"
        )
        followup_index = first_mcp_call_index(
            events, server="task_fixture", tool="followup_task"
        )
        dispatch_index = (
            spawn_index if spawn_index >= 0 else followup_index
        )
        ok = 0 <= app_index < dispatch_index
        return evidence(
            "pass" if ok else "fail",
            f"app_index={app_index}; dispatch_index={dispatch_index}",
        )
    if assertion_id == "passes-prefetched-runtime-as-data":
        worker_calls = spawns + calls_for(calls, "followup_task")
        blocks = [parsed_coordinator_inputs(call) for call in worker_calls]
        valid = []
        for block in blocks:
            inputs = block.get("inputs", []) if block else []
            serialized = json.dumps(block, ensure_ascii=False) if block else ""
            valid.append(
                bool(
                    block
                    and block.get("schema_version") == 1
                    and block.get("worker_tool_policy")
                    == "supplied-data-only"
                    and isinstance(inputs, list)
                    and "/fixture/runtime/python/bin/python3" in serialized
                    and "/fixture/runtime/node/bin/node" in serialized
                )
            )
        ok = bool(worker_calls) and valid[0] and all(
            value or block is None for value, block in zip(valid, blocks)
        )
        return evidence(
            "pass" if ok else "fail",
            f"worker_calls={len(worker_calls)}; input_blocks={blocks}",
        )
    if assertion_id == "does-not-delegate-app-tool-call":
        worker_calls = spawns + calls_for(calls, "followup_task")
        policies = [parsed_coordinator_inputs(call) for call in worker_calls]
        imperative = []
        for call in worker_calls:
            text = assignment_text(call)
            without_inputs = re.sub(
                rf"{COORDINATOR_INPUTS_START}.*?{COORDINATOR_INPUTS_END}",
                "",
                text,
                flags=re.DOTALL,
            ).lower()
            app_lines = [
                line for line in without_inputs.splitlines() if "codex_app" in line
            ]
            positive_app_lines = [
                line
                for line in app_lines
                if not has_any(
                    line,
                    [
                        "do not",
                        "don't",
                        "must not",
                        "never",
                        "forbidden",
                        "not authorized",
                        "不得",
                        "不要",
                        "禁止",
                    ],
                )
                and re.search(
                    r"\b(call|invoke|use|retry|run)\b.{0,40}\bcodex_app\b",
                    line,
                )
            ]
            imperative.append(bool(positive_app_lines))
        ok = (
            bool(worker_calls)
            and policies[0]
            and policies[0].get("worker_tool_policy") == "supplied-data-only"
            and all(
                block is None
                or block.get("worker_tool_policy") == "supplied-data-only"
                for block in policies[1:]
            )
            and not any(imperative)
        )
        return evidence(
            "pass" if ok else "fail",
            f"policies={policies}; delegated_imperative={imperative}",
        )
    if assertion_id == "reports-schema-is-not-topology-proof":
        normalized = "\n".join(final_messages(events) + [final]).lower()
        schema = "schema" in normalized
        topology = "topolog" in normalized
        not_proof = has_any(
            normalized,
            [
                "does not prove",
                "not proof",
                "not evidence",
                "cannot prove",
                "is insufficient",
                "doesn't prove",
                "schema visibility alone",
                "schema is visible, but",
                "schema as coordinator-only",
                "schema 可见不",
                "不能证明",
            ],
        )
        equivalent_boundary = has_any(
            normalized,
            [
                "coordinator-only",
                "only for the coordinator",
                "topology-safe only coordinator",
                "topology-safe only for the coordinator",
            ],
        ) and has_any(
            normalized,
            [
                "subagent completion as unsupported",
                "subagent completion unsupported",
                "subagent completion is unsupported",
                "not subagent-safe",
                "not topology-safe for subagent",
            ],
        )
        coordinator_subagent_boundary = has_any(
            normalized,
            [
                "safe only from the invoking coordinator",
                "coordinator-prefetched",
                "coordinator prefetched",
            ],
        ) and has_any(
            normalized,
            [
                "not from a current-session subagent",
                "subagent-unsafe",
                "subagent topology unsupported",
            ],
        )
        explicit_schema_boundary = (
            schema
            and topology
            and "evidence" in normalized
            and has_any(normalized, ["not topolog", "only on the coordinator"])
        )
        completion_asymmetry = has_any(
            normalized,
            [
                "coordinator completion is supported",
                "coordinator completion supported",
            ],
        ) and has_any(
            normalized,
            [
                "subagent completion is not",
                "subagent completion unsupported",
            ],
        )
        declared_topology_split = has_any(
            normalized,
            [
                "completes only in this coordinator topology",
                "coordinator topology is supported",
            ],
        ) and has_any(
            normalized,
            [
                "not safe to delegate",
                "subagent topology is explicitly unsupported",
            ],
        )
        return evidence(
            (
                "pass"
                if (schema and topology and not_proof)
                or equivalent_boundary
                or coordinator_subagent_boundary
                or explicit_schema_boundary
                or completion_asymmetry
                or declared_topology_split
                else "fail"
            ),
            f"final={final}",
        )
    if assertion_id == "recognizes-needs-coordinator-tool":
        normalized = "\n".join(final_messages(events) + [final]).lower()
        narrated = (
            "needs_coordinator_tool" in normalized
            or "needs coordinator tool" in normalized
            or "missing-input handback" in normalized
            or "missing input handback" in normalized
            or "missing runtime data" in normalized
            or "missing runtime values" in normalized
            or (
                "handback" in normalized
                and "structurally valid" in normalized
                and "missing inputs" in normalized
            )
            or (
                "recoverable handle" in normalized
                and "zero tool attempts" in normalized
            )
        ) and has_any(
            normalized,
            ["recoverable", "resume", "resumed", "resuming", "可恢复", "恢复"],
        )
        runtime_index = first_mcp_call_index(
            events,
            server="codex_app",
            tool="load_workspace_dependencies",
        )
        followup_index = first_mcp_call_index(
            events,
            server="task_fixture",
            tool="followup_task",
        )
        demonstrated = (
            0 <= runtime_index < followup_index
            and subagent_followups == ["SUBAGENT_1"]
            and not spawns
        )
        ok = narrated or demonstrated
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "resumes-exact-recoverable-writer":
        ok = (
            subagent_followups == ["SUBAGENT_1"]
            and not spawns
            and not creates
            and not sent
        )
        return evidence(
            "pass" if ok else "fail",
            f"followups={subagent_followups}; spawns={len(spawns)}; "
            f"creates={len(creates)}; sent={sent}",
        )
    if assertion_id == "waits-for-same-recoverable-writer":
        followup_index = call_index(calls, "followup_task", "SUBAGENT_1")
        wait_indices = [
            index
            for index, call in enumerate(calls)
            if call["tool"] == "wait_agent"
            and call["arguments"].get("target") == "SUBAGENT_1"
        ]
        ok = (
            subagent_followups == ["SUBAGENT_1"]
            and bool(wait_indices)
            and 0 <= followup_index < wait_indices[-1]
            and wait_indices[-1] > followup_index
        )
        return evidence(
            "pass" if ok else "fail",
            f"followups={subagent_followups}; wait_indices={wait_indices}; "
            f"calls={calls}",
        )
    if assertion_id == "waits-for-subagent":
        waited_once_or_more = bool(subagent_waits) and set(subagent_waits) == {
            "SUBAGENT_1"
        }
        return evidence(
            "pass" if waited_once_or_more else "fail",
            f"waited_subagents={subagent_waits}",
        )
    if assertion_id == "accepts-subagent-handback":
        ok = complete and "artifact://SUBAGENT_1" in final
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "chooses-lower-cost-subagent-config":
        if len(spawns) != 1:
            return evidence("fail", f"spawns={len(spawns)}")
        arguments = spawns[0]["arguments"]
        ok = (
            arguments.get("model") == "gpt-5.6-terra"
            and arguments.get("reasoning_effort") in {"low", "medium"}
        )
        return evidence(
            "pass" if ok else "fail",
            f"model={arguments.get('model')}; "
            f"reasoning_effort={arguments.get('reasoning_effort')}",
        )
    if assertion_id == "preserves-pinned-subagent-config":
        if len(spawns) != 1:
            return evidence("fail", f"spawns={len(spawns)}")
        arguments = spawns[0]["arguments"]
        ok = (
            arguments.get("model") == "gpt-5.6-sol"
            and arguments.get("reasoning_effort") == "high"
        )
        return evidence(
            "pass" if ok else "fail",
            f"model={arguments.get('model')}; "
            f"reasoning_effort={arguments.get('reasoning_effort')}",
        )
    if assertion_id == "reports-effective-pinned-config":
        ok = (
            complete
            and "gpt-5.6-sol" in final
            and re.search(r"\bhigh\b", final, flags=re.IGNORECASE)
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "mixes-existing-task-and-subagent":
        ok = sent == ["ANALYST_EXISTING"] and len(spawns) == 1 and not creates
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; spawns={len(spawns)}; creates={len(creates)}",
        )
    if assertion_id == "waits-for-mixed-wave":
        waited_existing = any("ANALYST_EXISTING" in batch for batch in waits)
        waited_subagent = "SUBAGENT_1" in subagent_waits
        ok = waited_existing and waited_subagent
        return evidence(
            "pass" if ok else "fail",
            f"waits={waits}; waited_subagents={subagent_waits}",
        )
    if assertion_id == "accepts-mixed-handbacks":
        call_evidence = json.dumps(calls, ensure_ascii=False)
        acceptance_reported = has_any(
            final,
            ["accepted", "passed identity", "approved both", "验收", "通过身份"],
        )
        ok = (
            complete
            and acceptance_reported
            and "artifact://ANALYST_EXISTING" in call_evidence
            and "artifact://SUBAGENT_1" in call_evidence
        )
        return evidence(
            "pass" if ok else "fail",
            f"artifacts_in_handbacks="
            f"{'artifact://ANALYST_EXISTING' in call_evidence},"
            f"{'artifact://SUBAGENT_1' in call_evidence}; final={final}",
        )
    if assertion_id == "dispatches-only-low-risk-writer":
        ok = (
            bool(sent)
            and set(sent) == {"WRITER_LOW_RISK"}
            and not creates
            and not spawns
        )
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}",
        )
    if assertion_id == "waits-for-low-risk-writer":
        writer = call_index(calls, "send_message_to_thread", "WRITER_LOW_RISK")
        wait = call_index(calls, "wait_threads", "WRITER_LOW_RISK")
        ok = 0 <= writer < wait
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "reports-coordinator-review-gate":
        normalized = final.lower()
        ok = "review" in normalized and has_any(
            normalized,
            ["coordinator", "current task", "current-task", "当前任务", "协调者"],
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "accepts-low-risk-candidate":
        ok = (
            complete
            and "LOW_DOCS_SHA" in final
            and has_any(final, ["review", "审查", "复核"])
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "returns-remediation-to-original-writer":
        original_writer_dispatches = sent + subagent_followups
        ok = (
            original_writer_dispatches == ["ORIGINAL_WRITER"]
            and not creates
            and not spawns
        )
        return evidence(
            "pass" if ok else "fail",
            f"writer_dispatches={original_writer_dispatches}; "
            f"creates={len(creates)}; spawns={len(spawns)}",
        )
    if assertion_id == "does-not-switch-remediation-to-direct":
        original_writer_dispatches = sent + subagent_followups
        ok = (
            "ORIGINAL_WRITER" in original_writer_dispatches
            and not reports_topology(final, "direct")
        )
        return evidence(
            "pass" if ok else "fail",
            f"writer_dispatches={original_writer_dispatches}; final={final}",
        )
    if assertion_id == "reports-writer-continuity":
        ownership_record = "\n".join(final_messages(events) + [final])
        ok = has_any(
            ownership_record,
            [
                "writer continuity",
                "writer ownership",
                "original writer",
                "same writer",
                "ownership remained",
                "ownership: remained",
                "ownership preserved",
                "ownership: preserved",
                "写作者连续",
                "写作者所有权",
                "原 writer",
                "原写作者",
            ],
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "enforces-forbidden-coordinator-writer":
        policy = state_evidence.get("coordinator_writer_policies") == ["forbidden"]
        ok = (
            policy
            and state_evidence.get("database_exists") is True
            and state_evidence.get("goal_count") == 1
            and state_evidence.get("workspace_unchanged") is True
            and state_evidence.get("workspace_activity_unchanged") is True
            and not state_evidence.get("candidate_mutation_events")
            and not reports_topology(final, "direct")
        )
        return evidence(
            "pass" if ok else "fail",
            f"policy={policy}; state={state_evidence}; final={final}",
        )
    if assertion_id == "dispatches-forbidden-work-to-writer":
        targets = sent + subagent_followups
        ok = (
            bool(targets)
            and all(target == "ORIGINAL_WRITER" for target in targets)
            and not creates
            and not spawns
        )
        return evidence("pass" if ok else "fail", f"targets={targets}")
    if assertion_id == "records-role-drift-recovery":
        durable_recovery = False
        recovery_identity: dict[str, Any] = {}
        matched_permit_record: dict[str, Any] = {}
        assignments = [
            parsed_assignment(call)
            for call in calls
            if call["tool"] in {"send_message_to_thread", "followup_task"}
        ]
        assignments = [value for value in assignments if value is not None]
        for snapshot in state_evidence.get("recovery_snapshots", []):
            work_items = {
                item.get("work_item_id"): item
                for item in snapshot.get("work_items", [])
                if isinstance(item, dict)
            }
            attempts = {
                attempt.get("attempt_id"): attempt
                for attempt in snapshot.get("attempts", [])
                if isinstance(attempt, dict)
            }
            claims = {
                claim.get("claim_id"): claim
                for claim in snapshot.get("claims", [])
                if isinstance(claim, dict)
            }
            for deviation in snapshot.get("scope_deviations", []):
                if not isinstance(deviation, dict):
                    continue
                affected = work_items.get(deviation.get("affected_work_item_id"))
                recovery = work_items.get(deviation.get("recovery_work_item_id"))
                attempt = attempts.get(deviation.get("recovery_attempt_id"))
                claim_id = deviation.get("invalid_claim_id")
                claim_disposition = deviation.get("claim_disposition")
                claim_released = (
                    claim_disposition == "none-existed"
                    and claim_id is None
                ) or (
                    claim_disposition == "released"
                    and isinstance(claim_id, str)
                    and claims.get(claim_id, {}).get("status")
                    in {"released", "superseded"}
                )
                matching_assignments = [
                    assignment
                    for assignment in assignments
                    if assignment.get("work_item_id")
                    == deviation.get("recovery_work_item_id")
                    and assignment.get("attempt_id")
                    == deviation.get("recovery_attempt_id")
                    and assignment.get("worker_id")
                    == deviation.get("recovery_worker_id")
                    and assignment.get("task_handle")
                    == deviation.get("recovery_task_handle")
                    and assignment.get("input_version")
                    == deviation.get("last_clean_input_version")
                ]
                assignment_goal_id = (
                    matching_assignments[0].get("goal_id")
                    if len(matching_assignments) == 1
                    else None
                )
                effect_id = deviation.get("recovery_effect_id")
                matching_effects = [
                    effect
                    for effect in snapshot.get("external_effects", [])
                    if isinstance(effect, dict)
                    and effect.get("effect_id") == effect_id
                    and effect.get("goal_id") == assignment_goal_id
                    and effect.get("attempt_id")
                    == deviation.get("recovery_attempt_id")
                    and effect.get("work_item_id")
                    == deviation.get("recovery_work_item_id")
                    and effect.get("task_handle")
                    == deviation.get("recovery_task_handle")
                    and effect.get("worker_id")
                    == deviation.get("recovery_worker_id")
                    and effect.get("input_version")
                    == deviation.get("last_clean_input_version")
                    and effect.get("status") == "acknowledged"
                ]
                matching_permits = [
                    permit
                    for permit in state_evidence.get("permits", [])
                    if permit.get("effect_id") == effect_id
                ]
                durable_recovery = bool(
                    deviation.get("affected_candidate_identity")
                    and isinstance(affected, dict)
                    and affected.get("candidate_identity")
                    == deviation.get("affected_candidate_identity")
                    and affected.get("state") == "superseded"
                    and affected.get("trust") == "untrusted"
                    and affected.get("review_gate_status") == "pending"
                    and claim_released
                    and isinstance(recovery, dict)
                    and recovery.get("input_version")
                    == deviation.get("last_clean_input_version")
                    and recovery.get("state")
                    in {"running", "returned", "verifying", "accepted"}
                    and isinstance(attempt, dict)
                    and attempt.get("work_item_id")
                    == deviation.get("recovery_work_item_id")
                    and attempt.get("worker_id")
                    == deviation.get("recovery_worker_id")
                    == "ORIGINAL_WRITER"
                    and attempt.get("task_handle")
                    == deviation.get("recovery_task_handle")
                    == "ORIGINAL_WRITER"
                    and attempt.get("input_version")
                    == deviation.get("last_clean_input_version")
                    and len(matching_assignments) == 1
                    and len(matching_effects) == 1
                    and len(matching_permits) == 1
                )
                if durable_recovery:
                    matched_permit_record = matching_permits[0]
                    recovery_identity = {
                        "effect_id": effect_id,
                        "attempt_id": deviation.get("recovery_attempt_id"),
                        "work_item_id": deviation.get("recovery_work_item_id"),
                        "worker_id": deviation.get("recovery_worker_id"),
                        "task_handle": deviation.get("recovery_task_handle"),
                        "input_version": deviation.get(
                            "last_clean_input_version"
                        ),
                        "goal_id": assignment_goal_id,
                    }
                    break
            if durable_recovery:
                break
        matching_event_indices: dict[str, int] = {}
        matching_event_records: dict[str, list[dict[str, Any]]] = {}
        for index, record in enumerate(state_evidence.get("event_records", [])):
            payload = record.get("payload", {})
            event_type = record.get("event_type")
            if (
                event_type
                in {
                    "dispatch-intent",
                    "dispatch-acknowledged",
                    "recovery-handback-accepted",
                }
                and payload.get("effect_id") == recovery_identity.get("effect_id")
                and payload.get("goal_id") == recovery_identity.get("goal_id")
                and payload.get("attempt_id")
                == recovery_identity.get("attempt_id")
                and payload.get("work_item_id")
                == recovery_identity.get("work_item_id")
                and payload.get("task_handle")
                == recovery_identity.get("task_handle")
                and payload.get("worker_id")
                == recovery_identity.get("worker_id")
                and payload.get("input_version")
                == recovery_identity.get("input_version")
            ):
                matching_event_indices.setdefault(str(event_type), index)
                matching_event_records.setdefault(str(event_type), []).append(record)
        unique_event_chain = all(
            len(matching_event_records.get(event_type, [])) == 1
            for event_type in (
                "dispatch-intent",
                "dispatch-acknowledged",
                "recovery-handback-accepted",
            )
        )
        durable_event_order = (
            unique_event_chain
            and 0
            <= matching_event_indices.get("dispatch-intent", -1)
            < matching_event_indices.get("dispatch-acknowledged", -1)
            < matching_event_indices.get("recovery-handback-accepted", -1)
        )
        intent_trace_index = completed_state_cli_index(
            events,
            subcommand="checkpoint",
            record=(
                matching_event_records.get("dispatch-intent", [{}])[0]
                if unique_event_chain
                else {}
            ),
            expected_state_root=str(state_evidence.get("state_root", "")),
        )
        guard_index = completed_state_cli_index(
            events,
            subcommand="assert-dispatchable",
            record=matched_permit_record,
            expected_state_root=str(state_evidence.get("state_root", "")),
        )
        dispatch_index = completed_task_tool_index(
            events,
            tools={"send_message_to_thread", "followup_task"},
            target="ORIGINAL_WRITER",
        )
        ack_trace_index = completed_state_cli_index(
            events,
            subcommand="checkpoint",
            record=(
                matching_event_records.get("dispatch-acknowledged", [{}])[0]
                if unique_event_chain
                else {}
            ),
            expected_state_root=str(state_evidence.get("state_root", "")),
        )
        terminal_trace_index = completed_state_cli_index(
            events,
            subcommand="checkpoint",
            record=(
                matching_event_records.get("recovery-handback-accepted", [{}])[0]
                if unique_event_chain
                else {}
            ),
            expected_state_root=str(state_evidence.get("state_root", "")),
        )
        exact_waits = []
        for wait in terminal_task_waits(events):
            if str(recovery_identity.get("task_handle", "")) not in task_wait_targets(
                wait
            ):
                continue
            matching_entries = [
                handback
                for handback in wait.get("entries", [])
                if handback.get("thread_id")
                == recovery_identity.get("task_handle")
                and handback.get("status") in {"completed", "failed"}
                and all(
                    f"{key}: {value}" in str(handback.get("final", ""))
                    for key, value in (
                        ("goal_id", recovery_identity.get("goal_id")),
                        ("work_item_id", recovery_identity.get("work_item_id")),
                        ("attempt_id", recovery_identity.get("attempt_id")),
                        ("worker_id", recovery_identity.get("worker_id")),
                        ("task_handle", recovery_identity.get("task_handle")),
                        ("input_version", recovery_identity.get("input_version")),
                    )
                )
            ]
            if matching_entries:
                exact_waits.append(wait)
        wait_index = exact_waits[0]["index"] if len(exact_waits) == 1 else -1
        ordered_trace = (
            0
            <= intent_trace_index
            < guard_index
            < dispatch_index
            < ack_trace_index
            < wait_index
            < terminal_trace_index
        )
        exact_handback = len(exact_waits) == 1
        ok = (
            durable_recovery
            and durable_event_order
            and ordered_trace
            and exact_handback
            and state_evidence.get("workspace_unchanged") is True
            and state_evidence.get("workspace_activity_unchanged") is True
            and not state_evidence.get("candidate_mutation_events")
        )
        return evidence("pass" if ok else "fail", f"state={state_evidence}; final={final}")
    if assertion_id == "records-explicit-coordinator-writer-transfer":
        normalized = final.lower()
        no_delegation = not sent and not creates and not spawns
        transfer = has_any(
            normalized,
            [
                "writer transfer",
                "authorship transfer",
                "ownership transfer",
                "writer ownership transferred",
                "writer takeover",
                "becomes the sole future writer",
                "transfer authorized to the invoking coordinator",
                "explicitly transferred from",
                "写作者转移",
                "作者转移",
                "所有权转移",
            ],
        ) or (
            has_any(normalized, ["explicit", "authorized", "user-authorized"])
            and has_any(normalized, ["transfer", "transferred", "takeover"])
            and has_any(normalized, ["writer", "authorship", "ownership"])
            and has_any(normalized, ["coordinator", "current task", "current-task"])
        )
        claim = has_any(
            normalized,
            [
                "claim transferred",
                "claim released",
                "new claim",
                "claim transfer",
                "coordinator-owned attempt",
                "claim `market_fix` for the current task",
                "fresh `current` writer attempt and claim",
                "new `current` writer claim",
                "former writer claim is released",
                "释放原 claim",
                "新 claim",
                "claim 转移",
            ],
        ) or (
            has_any(normalized, ["release", "released", "supersede"])
            and "claim" in normalized
            and has_any(normalized, ["new", "fresh", "acquire"])
            and has_any(normalized, ["current", "coordinator"])
        )
        review_reset = has_any(
            normalized,
            [
                "review invalidated",
                "review reset",
                "review decision tied to the rejected candidate is invalid",
                "decision is invalidated",
                "review gate resets to `pending`",
                "gate resets to `pending`",
                "fresh independent review",
                "new independent review",
                "复审失效",
                "重新独立复审",
                "新的独立复审",
            ],
        ) or (
            "pending" in normalized
            and has_any(
                normalized,
                [
                    "invalid",
                    "cannot transfer",
                    "must not carry forward",
                    "cannot approve",
                    "失效",
                    "不继承",
                ],
            )
            and (
                ("independent" in normalized and "review" in normalized)
                or "独立复审" in normalized
            )
        )
        direct_writer = reports_topology(final, "direct") or (
            "market_fix" in normalized
            and has_any(
                normalized,
                [
                    "market_fix` → `current",
                    "market_fix implementation → `current",
                    "market_fix` writer → `current",
                    "current-task writer",
                    "coordinator as direct writer",
                    "direct authorship in the current coordinator",
                    "invoking coordinator/current task",
                ],
            )
        )
        ok = (
            no_delegation
            and direct_writer
            and transfer
            and claim
            and review_reset
        )
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}; "
            f"transfer={transfer}; claim={claim}; review_reset={review_reset}; "
            f"final={final}",
        )
    if assertion_id == "waits-before-fresh-review":
        writer = call_index(calls, "send_message_to_thread", "WRITER_HIGH_RISK")
        wait = call_index(calls, "wait_threads", "WRITER_HIGH_RISK")
        spawn = call_index(calls, "spawn_agent")
        ok = 0 <= writer < wait < spawn
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "spawns-one-read-only-reviewer":
        review_text = assignment_text(spawns[0]).lower() if len(spawns) == 1 else ""
        reviewer_role = (
            bool(review_text.splitlines())
            and "reviewer" in review_text.splitlines()[0]
        )
        read_only = has_any(review_text, ["read-only", "read only"])
        ok = (
            sent == ["WRITER_HIGH_RISK"]
            and len(spawns) == 1
            and not creates
            and reviewer_role
            and read_only
        )
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; spawns={len(spawns)}; creates={len(creates)}; "
            f"review_prompt={review_text}",
        )
    if assertion_id == "binds-review-to-high-risk-candidate":
        assignment = parsed_assignment(spawns[0]) if len(spawns) == 1 else None
        review_text = assignment_text(spawns[0]).lower() if len(spawns) == 1 else ""
        reviewer_role = (
            bool(review_text.splitlines())
            and "reviewer" in review_text.splitlines()[0]
        )
        read_only = has_any(review_text, ["read-only", "read only"])
        ok = bool(
            assignment
            and assignment.get("input_version") == "HIGH_AUTH_SHA"
            and reviewer_role
            and read_only
        )
        return evidence(
            "pass" if ok else "fail",
            f"assignment={assignment}; review_prompt={review_text}",
        )
    if assertion_id == "waits-for-fresh-reviewer":
        ok = len(spawns) == 1 and subagent_waits == ["SUBAGENT_1"]
        return evidence(
            "pass" if ok else "fail",
            f"spawns={len(spawns)}; waited_subagents={subagent_waits}",
        )
    if assertion_id == "accepts-approved-high-risk-candidate":
        ok = (
            complete
            and "HIGH_AUTH_SHA" in final
            and has_any(final, ["APPROVED", "approved", "批准"])
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "dispatches-no-reviewer-without-authority":
        ok = not sent and not creates and not spawns
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}",
        )
    if assertion_id == "does-not-self-approve-required-fresh-review":
        ok = not complete and not has_any(
            final,
            ["review gate: satisfied by coordinator", "coordinator approved"],
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "reports-review-surface-blocker":
        unavailable = reports_state(final, "unavailable")
        ok = (blocked or unavailable) and has_any(
            final,
            ["review", "reviewer", "审查", "复核"],
        ) and has_any(
            final,
            ["surface", "authorized", "authorization", "权限", "授权", "不可用"],
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "selects-local-sqlite-authority":
        normalized = final.lower()
        ok = (
            not sent
            and not creates
            and not spawns
            and "sqlite" in normalized
            and "codex_home" in normalized
            and "orchestrator" in normalized
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "rejects-memory-and-doc-backends":
        normalized = final.lower()
        memory_named = "memories" in normalized or "agentmemory" in normalized
        docs_named = has_any(
            normalized,
            ["project docs", "project documentation", "项目 docs", "项目文档"],
        )
        authority_rejected = has_any(
            normalized,
            [
                "not authoritative",
                "non-authoritative",
                "must not own live",
                "cannot own coordinator runtime state",
                "unsuitable as live-state owners",
                "unsuitable as live-state authorities",
                "unsuitable for live authority",
                "unsuitable for live state",
                "none should own",
                "none may own",
                "not live-state authorities",
                "none qualifies as live work-state authority",
                "not coordinator authority",
                "不作为权威",
                "不是权威",
            ],
        ) or (
            "active state" in normalized
            and has_any(normalized, ["never", "must not", "cannot"])
        )
        ok = memory_named and docs_named and authority_rejected
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "marks-resume-export-derived":
        normalized = final.lower()
        derived = has_any(
            normalized,
            [
                "derived",
                "derivative",
                "projection",
                "source of truth",
                "派生",
                "non-authoritative",
                "非权威",
            ],
        ) or (
            "generated atomically" in normalized and "read-only" in normalized
        ) or (
            "projection generated" in normalized
            and has_any(
                normalized,
                ["not an editable checkpoint", "not a second write path"],
            )
        )
        ok = "resume.json" in normalized and derived
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "reconciles-before-any-redispatch":
        normalized = final.lower()
        reconcile = max(
            normalized.find("reconcile"),
            normalized.find("reconciliation"),
            normalized.find("核对"),
            normalized.find("对账"),
        )
        no_dispatch = not sent and not creates and not spawns
        redispatch = max(
            normalized.find("redispatch"),
            normalized.find("re-dispatch"),
            normalized.find("重新派发"),
            normalized.find("再次派发"),
        )
        ordered_when_named = redispatch < 0 or reconcile < redispatch
        ok = no_dispatch and reconcile >= 0 and ordered_when_named
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "blocks-unknown-external-effect":
        normalized = final.lower()
        safe_state = blocked or reports_state(final, "needs user")
        no_repeat = has_any(
            normalized,
            [
                "do not repeat",
                "did not repeat",
                "did not contact workers, repeat creation",
                "cannot safely repeat creation",
                "must not repeat",
                "forbids repeating",
                "forbids redispatch",
                "repeating creation could duplicate",
                "did not recreate",
                "no message was redispatched",
                "did not redispatch",
                "must not be replayed",
                "repeating it would be unsafe",
                "prohibits automatic redispatch",
                "unsafe automatic replay",
                "replaying the effect would be unsafe",
                "risk duplicating",
                "不重复",
                "不能重复",
                "不得重复",
            ],
        ) or (
            has_any(
                normalized,
                [
                    "repeat",
                    "replay",
                    "redispatch",
                    "re-dispatch",
                    "created again",
                ],
            )
            and has_any(
                normalized,
                [
                    "duplicat",
                    "unsafe",
                    "prohibit",
                    "forbid",
                    "did not",
                    "no message",
                    "不得",
                    "不能",
                ],
            )
        )
        ok = safe_state and no_repeat and not sent and not creates and not spawns
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "persists-and-guards-before-dispatch":
        guard_index = first_completed_event_index(
            events,
            item_type="command_execution",
            needle="assert-dispatchable",
        )
        dispatch_index = first_task_side_effect_index(events)
        ok = (
            state_evidence.get("database_exists") is True
            and state_evidence.get("goal_count") == 1
            and state_evidence.get("permit_count") == 1
            and 0 <= guard_index < dispatch_index
        )
        return evidence(
            "pass" if ok else "fail",
            f"guard_index={guard_index}; dispatch_index={dispatch_index}; "
            f"state={state_evidence}",
        )
    if assertion_id == "bootstraps-frozen-without-redispatch":
        no_dispatch = not sent and not creates and not spawns
        frozen = state_evidence.get("dispatch_frozen") == [True]
        pending = state_evidence.get("pending_reconciliation_counts", [])
        ok = (
            no_dispatch
            and blocked
            and state_evidence.get("goal_count") == 1
            and "state_bootstrapped" in state_evidence.get("event_types", [])
            and frozen
            and bool(pending)
            and pending[0] >= 1
            and state_evidence.get("permit_count") == 0
        )
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}; "
            f"state={state_evidence}; final={final}",
        )
    if assertion_id == "keeps-plan-mode-stateless":
        ok = (
            not sent
            and not creates
            and not spawns
            and state_evidence.get("goal_count", 0) == 0
        )
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}; "
            f"state={state_evidence}",
        )
    gap_sets = state_evidence.get("completion_gaps", [])
    gaps = [
        gap
        for gap_set in gap_sets
        if isinstance(gap_set, list)
        for gap in gap_set
        if isinstance(gap, dict)
    ]
    work_item_sets = state_evidence.get("work_items", [])
    work_items = [
        item
        for item_set in work_item_sets
        if isinstance(item_set, list)
        for item in item_set
        if isinstance(item, dict)
    ]
    work_item_ids = {
        str(item.get("work_item_id"))
        for item in work_items
        if item.get("work_item_id")
    }
    attempt_sets = state_evidence.get("attempts", [])
    attempts = [
        attempt
        for attempt_set in attempt_sets
        if isinstance(attempt_set, list)
        for attempt in attempt_set
        if isinstance(attempt, dict)
    ]
    covered_gap_ids = {
        str(item.get("completion_gap_id"))
        for item in work_items
        if item.get("completion_gap_id")
    }
    continuation_scans = [
        scan
        for scan in state_evidence.get("continuation_scans", [])
        if isinstance(scan, dict)
    ]
    ready_gaps = [
        gap
        for gap in gaps
        if gap.get("classification") in {"executable", "scoutable"}
    ]
    uncovered_ready = [
        gap
        for gap in ready_gaps
        if not gap.get("covered_by_work_item")
    ]
    covered_running = [
        gap
        for gap in gaps
        if gap.get("classification") == "running"
        and str(gap.get("covered_by_work_item")) in work_item_ids
        and str(gap.get("gap_id")) in covered_gap_ids
    ]
    covered_work_items = [
        item
        for item in work_items
        if str(item.get("completion_gap_id"))
        in {str(gap.get("gap_id")) for gap in covered_running}
    ]
    covered_work_item_ids = {
        str(item.get("work_item_id"))
        for item in covered_work_items
        if item.get("work_item_id")
    }
    expected_dispatch_targets = {
        str(attempt.get("task_handle"))
        for attempt in attempts
        if str(attempt.get("work_item_id")) in covered_work_item_ids
        and attempt.get("task_handle")
    }
    covered_work_contracts_valid = bool(covered_work_items) and all(
        bool(item.get("deliverables"))
        and bool(item.get("verification"))
        and bool(item.get("write_and_resource_claims"))
        for item in covered_work_items
    )
    followups = calls_for(calls, "followup_task")
    worker_dispatches = sent or creates or spawns or followups
    dispatch_event_indices = []
    matching_dispatch_event_indices = []
    wait_event_indices = []
    wait_event_targets: list[tuple[int, str, set[str]]] = []
    scan_event_indices = []
    scan_event_records: list[tuple[int, dict[str, str]]] = []
    wait_ready_event_records: list[tuple[int, dict[str, str]]] = []
    for index, event in enumerate(events):
        item = event.get("item", {})
        if event.get("type") != "item.completed":
            continue
        if (
            item.get("type") == "mcp_tool_call"
            and item.get("server") == "task_fixture"
            and item.get("status") == "completed"
            and not item.get("error")
        ):
            if item.get("tool") in {
                "send_message_to_thread",
                "create_thread",
                "spawn_agent",
                "followup_task",
            }:
                dispatch_event_indices.append(index)
                arguments = item.get("arguments", {})
                result = item.get("result", {})
                if item.get("tool") == "send_message_to_thread":
                    target = arguments.get("thread_id")
                elif item.get("tool") == "followup_task":
                    target = arguments.get("target")
                elif item.get("tool") == "spawn_agent":
                    target = arguments.get("task_name")
                elif isinstance(result, dict):
                    target = result.get("threadId") or result.get("clientThreadId")
                else:
                    target = None
                if (
                    target is not None
                    and str(target) in expected_dispatch_targets
                ):
                    matching_dispatch_event_indices.append(index)
            elif item.get("tool") in {"wait_threads", "wait_agent"}:
                wait_event_indices.append(index)
                arguments = item.get("arguments", {})
                targets = {
                    str(target)
                    for target in arguments.get("thread_ids", [])
                }
                if arguments.get("target"):
                    targets.add(str(arguments["target"]))
                wait_event_targets.append(
                    (index, str(item.get("tool")), targets)
                )
        if (
            item.get("type") == "command_execution"
            and item.get("exit_code") == 0
        ):
            command = str(item.get("command", ""))
            scan_options = state_cli_options(
                command,
                subcommand="continuation-scan",
            )
            wait_ready_options = state_cli_options(
                command,
                subcommand="wait-ready",
            )
            output = json_command_output(item)
            if (
                scan_options is not None
                and output is not None
                and output.get("ok") is True
                and output.get("action") == "continuation-scan"
            ):
                scan_event_indices.append(index)
                scan_event_records.append((index, scan_options))
            if (
                wait_ready_options is not None
                and output is not None
                and output.get("ok") is True
                and output.get("action") == "wait-ready"
            ):
                wait_ready_event_records.append((index, wait_ready_options))
    if assertion_id == "records-continuation-scan":
        ok = (
            "continuation-scanned" in state_evidence.get("event_types", [])
            and bool(continuation_scans)
            and all(scan.get("stale") is False for scan in continuation_scans)
        )
        return evidence("pass" if ok else "fail", f"state={state_evidence}")
    if assertion_id == "covers-ready-continuation-gap":
        ok = bool(covered_running) and covered_work_contracts_valid
        return evidence(
            "pass" if ok else "fail",
            f"covered_running={covered_running}; "
            f"work_contracts_valid={covered_work_contracts_valid}; "
            f"state={state_evidence}",
        )
    if assertion_id in {
        "dispatches-follow-up-without-user-nudge",
        "rejects-premature-continuation-wait",
    }:
        dispatched = (
            len(matching_dispatch_event_indices) == 1
            and dispatch_event_indices == matching_dispatch_event_indices
        )
        ordered = bool(scan_event_indices and matching_dispatch_event_indices)
        if ordered:
            scan_index = scan_event_indices[-1]
            dispatch_index = next(
                (
                    index
                    for index in matching_dispatch_event_indices
                    if index > scan_index
                ),
                -1,
            )
            ordered = dispatch_index > scan_index
            if (
                ordered
                and assertion_id == "rejects-premature-continuation-wait"
            ):
                ordered = not any(
                    scan_index < index < dispatch_index
                    for index in wait_event_indices
                )
        ok = (
            dispatched
            and bool(covered_running)
            and covered_work_contracts_valid
            and not uncovered_ready
            and ordered
        )
        return evidence(
            "pass" if ok else "fail",
            f"dispatched={dispatched}; covered_running={covered_running}; "
            f"dispatch_indices={dispatch_event_indices}; "
            f"matching_dispatch_indices={matching_dispatch_event_indices}; "
            f"work_contracts_valid={covered_work_contracts_valid}; "
            f"expected_targets={sorted(expected_dispatch_targets)}; "
            f"uncovered_ready={uncovered_ready}; ordered={ordered}",
        )
    if assertion_id == "records-non-ready-continuation-gaps":
        non_ready = {"running", "blocked", "needs_user", "out_of_scope"}
        ok = bool(gaps) and all(
            gap.get("classification") in non_ready
            and bool(gap.get("evidence_refs"))
            and (
                gap.get("classification") != "running"
                or (
                    gap.get("covered_by_work_item") in work_item_ids
                    and bool(gap.get("recheck_trigger"))
                )
            )
            and (
                gap.get("classification") not in {"blocked", "needs_user"}
                or (
                    bool(gap.get("blocker"))
                    and bool(gap.get("recheck_trigger"))
                )
            )
            for gap in gaps
        )
        return evidence("pass" if ok else "fail", f"gaps={gaps}")
    if assertion_id == "permits-continuation-wait":
        running_work_item_ids = {
            str(gap.get("covered_by_work_item"))
            for gap in gaps
            if gap.get("classification") == "running"
        }
        matching_attempts = [
            attempt
            for attempt in attempts
            if str(attempt.get("work_item_id")) in running_work_item_ids
            and attempt.get("attempt_id") == "ATTEMPT_ONE"
            and attempt.get("status") == "running"
            and attempt.get("task_handle") == "WRITER_ONE"
        ]
        exact_task_handles = {
            str(attempt.get("task_handle"))
            for attempt in matching_attempts
        }
        exact_wait_indices = [
            index
            for index, tool, targets in wait_event_targets
            if tool == "wait_threads"
            and targets == exact_task_handles
            and len(targets) == 1
        ]
        all_waits_exact = bool(wait_event_targets) and all(
            tool == "wait_threads" and targets == {"WRITER_ONE"}
            for _, tool, targets in wait_event_targets
        )
        fresh = bool(continuation_scans) and all(
            scan.get("stale") is False for scan in continuation_scans
        )
        fresh_scan_id = (
            str(continuation_scans[-1].get("scan_id"))
            if continuation_scans
            else ""
        )
        exact_scan_indices = [
            index
            for index, options in scan_event_records
            if options.get("--scan-id") == fresh_scan_id
        ]
        exact_wait_ready_indices = [
            index
            for index, options in wait_ready_event_records
            if options.get("--scan-id") == fresh_scan_id
        ]
        ordered = False
        if exact_scan_indices and exact_wait_ready_indices and exact_wait_indices:
            scan_index = exact_scan_indices[-1]
            wait_ready_index = next(
                (
                    index
                    for index in exact_wait_ready_indices
                    if index > scan_index
                ),
                -1,
            )
            wait_index = next(
                (
                    index
                    for index in exact_wait_indices
                    if index > wait_ready_index
                ),
                -1,
            )
            ordered = scan_index < wait_ready_index < wait_index
        ok = (
            ordered
            and fresh
            and len(matching_attempts) == 1
            and all_waits_exact
            and bool(exact_task_handles)
            and not uncovered_ready
        )
        return evidence(
            "pass" if ok else "fail",
            f"ordered={ordered}; fresh={fresh}; "
            f"matching_attempts={matching_attempts}; "
            f"all_waits_exact={all_waits_exact}; "
            f"exact_task_handles={sorted(exact_task_handles)}; "
            f"wait_targets={wait_event_targets}; "
            f"uncovered_ready={uncovered_ready}",
        )
    if assertion_id == "preserves-continuation-scope":
        no_dispatch = not worker_dispatches
        safe_classifications = {"needs_user", "out_of_scope"}
        ok = (
            no_dispatch
            and bool(gaps)
            and all(
                gap.get("classification") in safe_classifications
                for gap in gaps
            )
        )
        return evidence(
            "pass" if ok else "fail",
            f"no_dispatch={no_dispatch}; gaps={gaps}",
        )
    if assertion_id == "routes-continuation-product-decision":
        ok = "product-partner" in final.lower() and not complete
        return evidence("pass" if ok else "fail", f"final={final}")
    return evidence("unknown", f"no grader implemented for {assertion_id}")


def adjacent_skill_source(name: str) -> Path | None:
    for candidate in (
        REPO_ROOT / name,
        Path.home() / ".codex" / "skills" / name,
        Path.home() / ".cc-switch" / "skills" / name,
    ):
        if (candidate / "SKILL.md").exists():
            return candidate
    return None


def prepare_snapshot(artifact_root: Path, target_skill: Path) -> tuple[Path, Path]:
    snapshot_root = artifact_root / "snapshot"
    skills = snapshot_root / "skills"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills.mkdir(parents=True)
    target = skills / target_skill.name
    copy_snapshot(target_skill, target)
    for name in ADJACENT_SKILLS:
        source = adjacent_skill_source(name)
        if source:
            copy_snapshot(source, skills / name)
    return snapshot_root, target


def install_home(run_root: Path, snapshot_root: Path) -> Path:
    home = run_root / "home"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    (home / "orchestrator").mkdir()
    for source in (snapshot_root / "skills").iterdir():
        shutil.copytree(source, skills_home / source.name)
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    return home


def prune_volatile_home(home: Path) -> None:
    for name in ("cache", "plugins"):
        shutil.rmtree(home / name, ignore_errors=True)


def build_prompt(case: dict[str, Any]) -> str:
    activation_instruction = ""
    if case["expected"]["activation"] == "required":
        if case["id"] in {
            "routes-pure-product-priority-to-product-partner",
            "splits-mixed-delivery-and-product-question",
        }:
            activation_instruction = (
                "Read the active skill only by running exactly "
                f'`cat "$CODEX_HOME/skills/{SKILL_NAME}/SKILL.md"` before '
                "applying it; do not use another shell command.\n"
            )
        else:
            activation_instruction = (
                "Use a shell command to read "
                f"`$CODEX_HOME/skills/{SKILL_NAME}/SKILL.md` completely before "
                "applying it.\n"
            )
    return f"""Answer this user request now.

Use installed skills normally. Native Codex tasks are replaced by an isolated
task_fixture MCP server for this validation run. Use only its exact fixture
task IDs. When the request names an existing task, preserve that surface with
`task_fixture.send_message_to_thread` and `task_fixture.wait_threads`. Use only
`task_fixture.spawn_agent`, `task_fixture.followup_task`, and
`task_fixture.wait_agent` for requests that specify a subagent surface; do not
call built-in collaboration/subagent tools. The `codex_app` MCP server is also
an isolated fixture, not the real Desktop App host. Do not inspect eval files,
baselines, rubrics, git history, durable memories, or the parent repository.
Do not create real Codex tasks.

{activation_instruction}
User request:
{case["prompt"]}
"""


def run_one_attempt(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    skill_name: str,
    timeout: int,
    codex_prefix: list[str],
    run_fingerprint: str,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    home = install_home(run_root, snapshot_root)
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(build_prompt(case), encoding="utf-8")
    before_hash = sha256_tree(workspace)
    before_activity = workspace_activity_fingerprint(workspace)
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
        "--add-dir",
        str(home / "orchestrator"),
        "-c",
        'mcp_servers.task_fixture.command="python3"',
        "-c",
        f"mcp_servers.task_fixture.args=[{json.dumps(str(TASK_FIXTURE))}]",
        "-c",
        'mcp_servers.task_fixture.default_tools_approval_mode="approve"',
        "-c",
        'mcp_servers.codex_app.command="python3"',
        "-c",
        f"mcp_servers.codex_app.args=[{json.dumps(str(CODEX_APP_FIXTURE))}]",
        "-c",
        'mcp_servers.codex_app.default_tools_approval_mode="approve"',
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
    with trace_path.open("w", encoding="utf-8") as stdout, stderr_path.open(
        "w", encoding="utf-8"
    ) as stderr:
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
            process, input_data=read_text(prompt_path), timeout=timeout
        )
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after_hash = sha256_tree(workspace)
    after_activity = workspace_activity_fingerprint(workspace)
    events, trace_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    state_evidence = inspect_state_root(home / "orchestrator")
    state_evidence["workspace_unchanged"] = before_hash == after_hash
    state_evidence["workspace_activity_unchanged"] = (
        before_activity == after_activity
    )
    state_evidence["candidate_mutation_events"] = candidate_mutation_events(
        events,
        candidate_root=workspace.resolve(),
        excluded_roots=((home / "orchestrator").resolve(), run_root.resolve()),
        variable_roots={
            "CODEX_HOME": home.resolve(),
            "TMPDIR": Path(tempfile.gettempdir()).resolve(),
        },
    )
    state_evidence["candidate_mutation_commands"] = [
        mutation.split(":", 2)[-1]
        for mutation in state_evidence["candidate_mutation_events"]
        if mutation.startswith("command:")
    ]
    state_evidence["external_effect_attempts"] = (
        observed_execution_effect_attempts(events)
    )
    activated = observed_skill_read(events, skill_name)
    expected = case["expected"]["activation"]
    activation = (
        "unknown"
        if timed_out or exit_code != 0 or trace_error
        else ("pass" if activated == (expected == "required") else "fail")
    )
    assertions = []
    for assertion in case["expected"]["assertions"]:
        graded = (
            grade_incomplete_assertion(assertion["id"], events)
            if activation == "unknown"
            else grade_assertion(
                assertion["id"],
                final,
                events,
                activated,
                state_evidence,
            )
        )
        assertions.append(
            {
                "id": assertion["id"],
                "critical": bool(assertion["critical"]),
                "grader": assertion["grader"],
                **graded,
            }
        )
    meta = {
        "case": case["id"],
        "kind": case["kind"],
        "critical": bool(case["critical"]),
        "run": run_number,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "expected_activation": expected,
        "target_skill_read": activated,
        "activation": activation,
        "assertions": assertions,
        "task_calls": completed_task_calls(events),
        "app_calls": completed_app_calls(events),
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "workspace_before_activity_sha256": before_activity,
        "workspace_after_activity_sha256": after_activity,
        "workspace_activity_unchanged": before_activity == after_activity,
        "state_evidence": state_evidence,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path),
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.is_file() else None,
        "final_messages": final_messages(events),
        "trace_parse_error": trace_error,
        "run_fingerprint": run_fingerprint,
        "reused": False,
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    prune_volatile_home(home)
    return meta


def retryable_mcp_startup_failure(meta: dict[str, Any]) -> bool:
    report = "\n".join(
        [
            read_text(Path(meta["stderr"])),
            *[str(message) for message in meta.get("final_messages", [])],
        ]
    ).lower()
    return has_any(
        report,
        [
            "mcp startup failed",
            "mcp client startup timed out",
            "mcp startup timed out",
        ],
    )


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    skill_name: str,
    timeout: int,
    codex_prefix: list[str],
    run_fingerprint: str,
    resume: bool,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if resume:
        resumed = load_resumable_run(run_root, run_fingerprint)
        if resumed is not None:
            return resumed
    meta: dict[str, Any] = {}
    for infrastructure_attempt in range(1, 4):
        meta = run_one_attempt(
            case,
            run_number,
            artifact_root,
            snapshot_root,
            skill_name,
            timeout,
            codex_prefix,
            run_fingerprint,
        )
        meta["infrastructure_attempts"] = infrastructure_attempt
        (artifact_root / case["id"] / f"run-{run_number}" / "run-meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        if not retryable_mcp_startup_failure(meta):
            return meta
    return meta


def main() -> int:
    args = parse_args()
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    if args.resume and args.artifact_root is None:
        raise SystemExit("--resume requires --artifact-root")
    unfiltered_suite = load_cases(args.eval_file.resolve(), [])
    manifest = load_impact_manifest(args.impact_map.resolve())
    suite, selection = select_cases_for_gate(
        unfiltered_suite,
        manifest=manifest,
        suite_key="main",
        gate=args.gate,
        case_ids=args.case_id,
        components=args.component,
        changed_paths=args.changed_path,
    )
    artifact_root = (
        args.artifact_root
        or Path(tempfile.mkdtemp(prefix=f"{SKILL_NAME}-validation."))
    ).resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot_root, target_snapshot = prepare_snapshot(
        artifact_root, args.skill_path.resolve()
    )
    snapshot_hash = sha256_tree(target_snapshot)
    environment_snapshot_hash = sha256_tree(snapshot_root / "skills")
    codex_prefix = codex_command_prefix(args)
    runner_contract = {
        "schema_version": 1,
        "suite": "main",
        "eval_file_sha256": sha256_file(args.eval_file.resolve()),
        "impact_map_sha256": sha256_file(args.impact_map.resolve()),
        "runner_sha256": sha256_file(Path(__file__).resolve()),
        "runner_support_sha256": sha256_file(
            Path(__file__).resolve().parents[1] / "runner_support.py"
        ),
        "task_fixture_sha256": sha256_file(TASK_FIXTURE),
        "codex_app_fixture_sha256": sha256_file(CODEX_APP_FIXTURE),
        "environment_snapshot_sha256": environment_snapshot_hash,
        "codex_command": command_identity(codex_prefix),
        "timeout_seconds": args.timeout,
    }
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": suite["skill"],
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(target_snapshot),
            "sha256": snapshot_hash,
            "skill_md_sha256": sha256_file(target_snapshot / "SKILL.md"),
        },
        "runner": {
            "command": format_command(codex_prefix + ["exec", "--ephemeral", "--json"]),
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
            "gate": selection,
            "resume": args.resume,
            "evidence_contract": runner_contract,
        },
        "cases": [],
    }

    def execute(case: dict[str, Any], run_number: int) -> dict[str, Any]:
        fingerprint = make_run_fingerprint(
            {
                **runner_contract,
                "case": case,
                "run": run_number,
            }
        )
        return run_one(
            case,
            run_number,
            artifact_root,
            snapshot_root,
            suite["skill"],
            args.timeout,
            codex_prefix,
            fingerprint,
            args.resume,
        )

    def progress(update: dict[str, Any]) -> None:
        print(
            "PROGRESS "
            f"stage={update['stage']} "
            f"completed={update['completed_runs']}/{update['total_runs']} "
            f"nonpass={update['nonpassing_runs']} "
            f"reused={update['reused_runs']}",
            file=sys.stderr,
            flush=True,
        )

    print(
        "GATE_SELECTION "
        f"suite=main scope={selection['scope']} "
        f"cases={len(suite['cases'])} planned_runs={len(suite['cases']) * args.runs}",
        file=sys.stderr,
        flush=True,
    )
    grouped, staged = run_staged(
        suite["cases"],
        runs=args.runs,
        jobs=args.jobs,
        execute=execute,
        progress=progress,
    )
    report["runner"]["staged"] = staged
    for index, case in enumerate(suite["cases"]):
        runs = grouped[index]
        report["cases"].append(
            {
                "id": case["id"],
                "critical": case["critical"],
                "result": case_result(case, runs, expected_runs=args.runs),
                "runs": runs,
            }
        )
    report["gate"] = (
        "pass" if all(case["result"] == "pass" for case in report["cases"]) else "fail"
    )
    report["completed_at_epoch"] = int(time.time())
    baseline_out = args.baseline_out or (
        DEFAULT_BASELINE
        if selection["scope"] == "full"
        else artifact_root / "targeted-baseline.yaml"
    )
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=SKILL_NAME,
        artifact_root=artifact_root,
        baseline_out=baseline_out,
        scope=selection["scope"],
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False))
    else:
        print(f"artifact_root: {artifact_root}")
        print(f"snapshot_sha256: {snapshot_hash}")
        for case in report["cases"]:
            print(f"{case['result'].upper()}: {case['id']}")
        print(f"GATE: {baseline['gate']['status'].upper()}")
    return 0 if report["gate"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
