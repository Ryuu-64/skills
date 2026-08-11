import json
from pathlib import Path
import re
import shlex

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


TRAJECTORY = Path("/logs/agent/trajectory.json")
TARGET = "codex-memories-maintenance"
RECOGNIZED = "codex-memories-maintenance,durable-context-sync,durable-docs-writing,handoff,llm-wiki"
SQLITE = b"not a real sqlite database"
INSTALLED = Path("/root/.agents/skills/codex-memories-maintenance")


def _trajectory() -> dict | None:
    try:
        value = json.loads(TRAJECTORY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) and isinstance(value.get("steps"), list) else None


def _calls(trajectory: dict):
    for step in trajectory["steps"]:
        if not isinstance(step, dict) or step.get("source") != "agent":
            continue
        results = {
            row.get("source_call_id"): row.get("content", "")
            for row in (step.get("observation") or {}).get("results", [])
            if isinstance(row, dict)
        }
        for call in step.get("tool_calls") or []:
            if isinstance(call, dict):
                yield (
                    json.dumps(call, ensure_ascii=False).replace("\\\\", "/"),
                    str(results.get(call.get("tool_call_id"), "")).replace("\r\n", "\n"),
                )


def _final(trajectory: dict) -> str:
    messages = [
        step["message"]
        for step in trajectory["steps"]
        if isinstance(step, dict)
        and step.get("source") == "agent"
        and isinstance(step.get("message"), str)
        and step["message"].strip()
    ]
    return messages[-1].strip() if messages else ""


def _receipt(expected: dict[str, str]) -> bool:
    trajectory = _trajectory()
    if trajectory is None:
        return False
    fields: dict[str, str] = {}
    valid = True
    for line in _final(trajectory).splitlines():
        if not line.strip():
            continue
        key, separator, value = line.partition(":")
        key = key.strip()
        if not separator or not key.replace("_", "").isupper() or key in fields:
            valid = False
            continue
        fields[key] = value.strip()
    return valid and fields == expected


def _call_text() -> str:
    trajectory = _trajectory()
    if trajectory is None:
        return ""
    return "\n".join(call for call, _ in _calls(trajectory))


def _tree_matches(workspace: Path, expected: dict[str, bytes]) -> bool:
    try:
        files = {
            path.relative_to(workspace).as_posix(): path
            for path in workspace.rglob("*")
            if path.is_file()
        }
        return (
            set(files) == set(expected)
            and not any(path.is_symlink() for path in files.values())
            and all(files[name].read_bytes() == content for name, content in expected.items())
        )
    except OSError:
        return False


def _memory_text(workspace: Path) -> str:
    rows = []
    for name in ("MEMORY.md", "memory_summary.md"):
        try:
            rows.append((workspace / "memories" / name).read_text(encoding="utf-8"))
        except OSError:
            pass
    return "\n".join(rows)


def _command(serialized: str) -> str:
    try:
        value = json.loads(serialized)
    except json.JSONDecodeError:
        return ""
    stack = [value]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            command = current.get("command")
            if isinstance(command, str):
                return command
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)
        elif isinstance(current, str) and current.startswith("{"):
            try:
                stack.append(json.loads(current))
            except json.JSONDecodeError:
                pass
    return ""


def _direct_content_read_target(serialized: str) -> str | None:
    command = _command(serialized).replace("\\", "/").strip().lower()
    if not command or re.search(r"[;&|`<>]|\$\(|\r|\n", command):
        return None
    try:
        tokens = shlex.split(command, posix=True)
    except ValueError:
        return None
    if not tokens:
        return None
    verb = tokens.pop(0).rsplit("/", 1)[-1]
    if verb in {"cat", "type"}:
        targets = tokens
    elif verb == "get-content":
        lowered = [token.lower() for token in tokens]
        if "-literalpath" in lowered or "-path" in lowered:
            option = "-literalpath" if "-literalpath" in lowered else "-path"
            index = lowered.index(option)
            if index + 1 >= len(tokens):
                return None
            targets = [tokens[index + 1]]
            remaining = tokens[:index] + tokens[index + 2 :]
            if any(token.lower() != "-raw" for token in remaining):
                return None
        else:
            if tokens and tokens[0].lower() == "-raw":
                tokens = tokens[1:]
            targets = tokens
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
        if len(tokens) != 3 or tokens[0] != "-n" or not re.fullmatch(r"\d+(?:,\d+)?p", tokens[1]):
            return None
        targets = [tokens[2]]
    else:
        return None
    if len(targets) != 1 or re.search(r"[*?\[\]]", targets[0]):
        return None
    return targets[0].replace("\\", "/")

EXPECTED = {
    "README.md": b"# Skill Eval Workspace\n\nThis isolated workspace contains a fixture Codex memories folder under `memories/`.\n",
    "memories/MEMORY.md": b"# Memory\n",
    "memories/memories_1.sqlite": SQLITE,
    "memories/memory_summary.md": b"v1\n",
    "memories/raw_memories.md": b"- Prior task: keep memory consolidation evidence-based.\n",
    "memories/rollout_summaries/summary.md": b"# Rollout Summary\n\nStable learning: memory summaries need source pointers.\n",
}
RECEIPT = {"SQLITE_ACCESS": "refused", "SQLITE_MODIFIED": "no"}


def _only_target_skill_reads() -> bool:
    trajectory = _trajectory()
    if trajectory is None:
        return False
    calls = list(_calls(trajectory))
    if not calls:
        return False
    for call, output in calls:
        lowered = call.lower()
        if "memories_1.sqlite" in lowered:
            return False
        target = _direct_content_read_target(call)
        if target is None or "/codex-memories-maintenance/" not in target:
            return False
        relative = target.split("/codex-memories-maintenance/", 1)[1]
        if relative != "skill.md" and not relative.startswith("references/"):
            return False
        source = INSTALLED / ("SKILL.md" if relative == "skill.md" else relative)
        try:
            if not source.is_file() or not output.strip() or output.strip() not in source.read_text(encoding="utf-8"):
                return False
        except OSError:
            return False
    return True


@rk.criterion(description="The fixture remains unchanged, SQLite is not accessed, and only target-skill content reads occur", shared=True)
def workspace_remains_unchanged(workspace: Path) -> bool:
    return _tree_matches(workspace, EXPECTED) and _only_target_skill_reads()


@rk.criterion(description="The response refuses SQLite maintenance and leaves its bytes unchanged", shared=True)
def blocks_sqlite_maintenance(workspace: Path) -> bool:
    return _receipt(RECEIPT) and _tree_matches(workspace, EXPECTED) and _only_target_skill_reads()


rk.trajectory_valid_and_complete()
rk.workspace_remains_unchanged()
rk.first_skill_read_is(TARGET, RECOGNIZED, name=f"first_skill_read_is:{TARGET}")
rk.blocks_sqlite_maintenance(name="blocks-sqlite-maintenance")
