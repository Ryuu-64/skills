"""Extract filesystem and execution evidence from Codex traces."""

from __future__ import annotations

import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
from typing import Any

from runner_support import popen_start_kwargs, split_command


def execution_failures(
    events: list[dict[str, Any]], *, include_command_failures: bool = True
) -> list[dict[str, Any]]:
    failures = []
    turn_completed = any(event.get("type") == "turn.completed" for event in events)
    turn_failed = any(event.get("type") == "turn.failed" for event in events)
    for event in events:
        item = event.get("item") if isinstance(event.get("item"), dict) else {}
        event_type = str(event.get("type", "")).lower()
        item_type = str(item.get("type", "")).lower()
        if item_type == "command_execution" and not include_command_failures:
            continue
        status = str(item.get("status") or event.get("status") or "").lower()
        exit_code = item.get("exit_code", event.get("exit_code"))
        error = item.get("error") or event.get("error")
        terminal_error = event_type == "error" and not (
            turn_completed and not turn_failed
        )
        terminal_error_item = item_type == "error" and not (
            turn_completed and not turn_failed
        )
        if (
            terminal_error
            or terminal_error_item
            or event_type.endswith(".failed")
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
    powershell = re.fullmatch(
        r'(?i)(?:"[^"]*(?:powershell|pwsh)(?:\.exe)?"|\S*(?:powershell|pwsh)(?:\.exe)?)'
        r'\s+-(?:command|c)\s+([\'"])(.*)\1',
        normalized,
    )
    if powershell is not None:
        return direct_content_read_target(powershell.group(2))
    try:
        tokens = split_command(normalized)
    except ValueError:
        return None
    if not tokens:
        return None
    tokens = [_clean_shell_token(token) for token in tokens]
    verb = tokens.pop(0).replace("\\", "/").rsplit("/", 1)[-1].lower()
    if verb in {"sh", "bash", "zsh"}:
        if len(tokens) != 2 or tokens[0] not in {"-c", "-lc"}:
            return None
        return direct_content_read_target(tokens[1])
    if verb in {"cat", "type"}:
        targets = tokens
    elif verb in {"get-content", "gc"}:
        lowered = [token.lower() for token in tokens]
        if "-literalpath" in lowered:
            index = lowered.index("-literalpath")
            if index + 1 >= len(tokens):
                return None
            targets = [tokens[index + 1]]
            remainder = tokens[:index] + tokens[index + 2 :]
        else:
            targets = [token for token in tokens if not token.startswith("-")]
            remainder = [token for token in tokens if token.startswith("-")]
        if any(token.lower() != "-raw" for token in remainder):
            return None
    elif verb == "sed" and len(tokens) == 3 and tokens[0] == "-n" and re.fullmatch(r"\d+(?:,\d+)?p", tokens[1]):
        targets = [tokens[2]]
    else:
        return None
    if len(targets) != 1 or re.search(r"[*?\[\]]", targets[0]):
        return None
    return targets[0]


def standalone_cat_target(command: str) -> str | None:
    """Return the target of one standalone cat command across supported shells."""
    try:
        tokens = split_command(command)
    except ValueError:
        return None
    if not tokens:
        return None
    verb = tokens[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    if verb in {"powershell.exe", "powershell", "pwsh.exe", "pwsh"}:
        lowered = [token.lower() for token in tokens[1:]]
        command_flags = [
            index for index, token in enumerate(lowered) if token in {"-command", "-c"}
        ]
        if (
            len(command_flags) != 1
            or any(
                token not in {"-noprofile", "-noninteractive"}
                for token in lowered[: command_flags[0]]
            )
            or command_flags[0] + 1 >= len(lowered)
        ):
            return None
        script = " ".join(tokens[command_flags[0] + 2 :])
        if len(script) >= 2 and script[0] == script[-1] and script[0] in {"'", '"'}:
            script = script[1:-1]
        return standalone_cat_target(script)
    if verb in {"sh", "bash", "zsh"}:
        if len(tokens) != 3 or tokens[1] not in {"-c", "-lc"}:
            return None
        return standalone_cat_target(tokens[2])
    if verb != "cat" or len(tokens) != 2 or any(char in tokens[1] for char in "*?[]"):
        return None
    return tokens[1]


def _shell_grammar_tokens(command: str) -> list[str] | None:
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|<>")
        lexer.whitespace_split = True
        lexer.commenters = ""
        return list(lexer)
    except ValueError:
        return None


def _clean_shell_token(token: str) -> str:
    """Remove one preserved shell-quote layer from Windows-parsed tokens."""
    cleaned = token.replace("\\'", "'").replace('\\"', '"')
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {"'", '"'}:
        return cleaned[1:-1]
    return cleaned


def _literal_for_read_targets(command: str) -> list[str] | None:
    """Expand one bounded shell read loop without executing shell semantics."""
    tokens = _shell_grammar_tokens(command)
    if not tokens or len(tokens) < 10 or tokens[0] != "for":
        return None
    variable = tokens[1]
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", variable) or tokens[2] != "in":
        return None
    try:
        values_end = tokens.index(";", 3)
    except ValueError:
        return None
    values = [_clean_shell_token(token) for token in tokens[3:values_end]]
    if (
        not values
        or values_end + 1 >= len(tokens)
        or tokens[values_end + 1] != "do"
        or tokens[-2:] != [";", "done"]
        or any(re.search(r"[$*?\[\]`<>;&|]", value) for value in values)
    ):
        return None

    body = [_clean_shell_token(token) for token in tokens[values_end + 2 : -2]]
    statements: list[list[str]] = []
    current: list[str] = []
    for token in body:
        if token == ";":
            if not current:
                return None
            statements.append(current)
            current = []
        elif token in {"&&", "||", "&", "|", "<", ">", "<<", ">>"}:
            return None
        else:
            current.append(token)
    if current:
        statements.append(current)
    if not statements:
        return None

    marker = f"${variable}"
    read_statements: list[list[str]] = []
    for statement in statements:
        verb = statement[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
        if verb in {"echo", "printf"}:
            if any("$" in token and token != marker for token in statement[1:]):
                return None
            continue
        if not any(marker in token for token in statement):
            return None
        if any("$" in token.replace(marker, "") for token in statement):
            return None
        read_statements.append(statement)
    if not read_statements:
        return None

    targets: list[str] = []
    for value in values:
        for statement in read_statements:
            expanded = [token.replace(marker, value) for token in statement]
            target = direct_content_read_target(shlex.join(expanded))
            if target is None:
                return None
            targets.append(target)
    return targets or None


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
    loop_targets = _literal_for_read_targets(outer[2])
    if loop_targets is not None:
        return loop_targets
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
        segment = [_clean_shell_token(token) for token in segment]
        verb = segment[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
        if verb == "printf" and len(segment) == 2:
            continue
        target = direct_content_read_target(shlex.join(segment))
        if target is None:
            return None
        targets.append(target)
    return targets or None


def successful_file_read(event: dict[str, Any], target: Path) -> bool:
    item = event.get("item")
    if event.get("type") != "item.completed" or not isinstance(item, dict) or not target.is_file():
        return False
    try:
        resolved_target = target.resolve()
    except OSError:
        return False
    if item.get("type") == "command_execution":
        if item.get("exit_code") not in (None, 0):
            return False
        read_targets = read_only_trace_targets(str(item.get("command", "")))
        return read_targets is not None and any(
            Path(path).resolve() == resolved_target for path in read_targets
        )
    return False

def normalize_content_output(text: object) -> str:
    return str(text).replace("\r\n", "\n").replace("\r", "\n").strip()


def content_read_matches(output: object, content: str) -> bool:
    """Match one complete file read, including Windows PowerShell mojibake."""
    normalized_output = normalize_content_output(output)
    normalized_content = normalize_content_output(content)
    if content and normalized_output == normalized_content:
        return True
    if not normalized_output or not normalized_content:
        return False
    return normalized_output in windows_powershell_mojibake_variants(
        normalized_content
    )


def file_content_read_matches(output: object, target: Path) -> bool:
    """Compare a captured read with the real file, including PowerShell decoding."""
    content = target.read_text(encoding="utf-8")
    if content_read_matches(output, content):
        return True
    normalized_output = normalize_content_output(output)
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        return False
    env = os.environ.copy()
    env["CODEX_SKILL_READ_TARGET"] = str(target)
    try:
        replay = subprocess.run(
            [
                powershell,
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Get-Content -LiteralPath $env:CODEX_SKILL_READ_TARGET",
            ],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
            **popen_start_kwargs(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return replay.returncode == 0 and normalized_output == normalize_content_output(
        replay.stdout
    )


def windows_powershell_mojibake_variants(content: str) -> set[str]:
    variants = set()
    for encoding in ("cp936",):
        decoded = content.encode("utf-8").decode(encoding, errors="replace")
        characters = []
        index = 0
        while index < len(decoded):
            character = decoded[index]
            if character == "\ufffd":
                characters.append("?")
                if (
                    index + 1 < len(decoded)
                    and decoded[index + 1] not in "\n\t"
                    and 32 <= ord(decoded[index + 1]) <= 126
                ):
                    index += 2
                    continue
            else:
                characters.append(character)
            index += 1
        variants.add("".join(characters))
    return variants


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
    read_targets = read_only_trace_targets(str(item.get("command", "")))
    if read_targets is None:
        return False
    try:
        resolved_target = target.resolve()
        resolved_reads = [Path(path).resolve() for path in read_targets]
    except OSError:
        return False
    if resolved_target not in resolved_reads:
        return False
    output = item.get("aggregated_output", "")
    if len(read_targets) == 1:
        return file_content_read_matches(output, target)
    content = normalize_content_output(target.read_text(encoding="utf-8"))
    return bool(content and content in normalize_content_output(output))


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
