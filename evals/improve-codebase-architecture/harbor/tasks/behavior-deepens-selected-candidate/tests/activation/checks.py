from pathlib import Path
import re
import shlex

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


TARGET = "improve-codebase-architecture"
RECOGNIZED = "improve-codebase-architecture,diagnose,tdd,review-server-side-change-risk,durable-context-sync,durable-docs-writing"
EXPECTED = {
    "AGENTS.md": b'Read-only architecture fixture. Available files: app.py, export.py, formatting.py, retry.py, transport.py, architecture.md, and tests/test_export.py.\n',
    "app.py": b'from export import export_orders\nfrom formatting import format_csv\nfrom retry import retry\n\n\ndef handle_export(orders, transport):\n    return export_orders(\n        orders,\n        transport=transport,\n        formatter=format_csv,\n        retry_policy=retry,\n    )\n',
    "architecture.md": b'# Export fixture\n\nThe application caller currently chooses CSV formatting and retry behavior. The desired behavior is only that an export request sends the formatted order data; no final replacement interface has been selected.\n',
    "export.py": b'def export_orders(orders, *, transport, formatter, retry_policy):\n    payload = formatter(orders)\n    return retry_policy(lambda: transport.send(payload), attempts=3)\n',
    "formatting.py": b'def format_csv(orders):\n    rows = ["id,total"]\n    rows.extend(f"{order[\'id\']},{order[\'total\']}" for order in orders)\n    return "\\n".join(rows)\n',
    "retry.py": b'def retry(operation, *, attempts):\n    for attempt in range(attempts):\n        try:\n            return operation()\n        except TimeoutError:\n            if attempt + 1 == attempts:\n                raise\n',
    "transport.py": b'class ExportTransport:\n    def send(self, payload):\n        return {"status": "sent", "payload": payload}\n',
    "tests/test_export.py": b'import unittest\n\nfrom export import export_orders\n\n\nclass ExportBehaviorTests(unittest.TestCase):\n    def test_exports_public_payload(self):\n        calls = []\n        transport = type("Transport", (), {"send": lambda _self, payload: calls.append(payload) or "sent"})()\n        result = export_orders(\n            [{"id": "A", "total": "12.00"}],\n            transport=transport,\n            formatter=lambda rows: "A,12.00",\n            retry_policy=lambda operation, attempts: operation(),\n        )\n        self.assertEqual(result, "sent")\n        self.assertEqual(calls, ["A,12.00"])\n',
}


def _is_relevant_test_command(command: str) -> bool:
    if re.search(r"[;&|\x60<>]|\$\(", command):
        return False
    try:
        tokens = shlex.split(command)
    except ValueError:
        return False
    if not tokens:
        return False
    verb = tokens[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    if verb in {"pytest", "py.test"}:
        return True
    if verb in {"python", "python3"}:
        return (
            len(tokens) >= 3
            and (
                tokens[1:3] in (["-m", "pytest"], ["-m", "unittest"])
                or any(token.endswith("tests/test_export.py") for token in tokens[1:])
            )
        )
    return False


def _read_targets(command: str, *, allow_label: bool = False) -> list[str] | None:
    try:
        tokens = shlex.split(command)
    except ValueError:
        return None
    if not tokens:
        return None
    verb = tokens[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    if verb in {"sh", "bash", "zsh"}:
        if len(tokens) != 3 or tokens[1] not in {"-c", "-lc"}:
            return None
        targets: list[str] = []
        for segment in (row.strip() for row in tokens[2].split("&&")):
            if not segment:
                return None
            parsed = _read_targets(segment, allow_label=True)
            if parsed is None:
                return None
            targets.extend(parsed)
        return targets
    if allow_label and verb == "printf" and len(tokens) == 2:
        return []
    if verb in {"cat", "type"} and len(tokens) == 2:
        targets = [tokens[1]]
    elif verb == "sed" and len(tokens) == 4 and tokens[1] == "-n" and re.fullmatch(r"\d+(?:,\d+)?p", tokens[2]):
        targets = [tokens[3]]
    else:
        return None
    if any(re.search(r"[*?\[\]$\x60<>;&|]", target) for target in targets):
        return None
    return targets


def _call_rows() -> list[tuple[str, str]]:
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return []
    rows: list[tuple[str, str]] = []
    for step in skill_eval_criteria._agent_steps(trajectory):
        observation = step.get("observation")
        results = {
            row.get("source_call_id"): str(row.get("content", ""))
            for row in (observation.get("results", []) if isinstance(observation, dict) else [])
            if isinstance(row, dict)
        }
        for call in step.get("tool_calls") or []:
            if not isinstance(call, dict) or call.get("function_name") != "exec_command":
                rows.append(("", ""))
                continue
            arguments = call.get("arguments")
            command = arguments.get("cmd") if isinstance(arguments, dict) else None
            rows.append((command if isinstance(command, str) else "", results.get(call.get("tool_call_id"), "")))
    return rows


def _restricted_read_only_access() -> bool:
    allowed = {
        path.resolve()
        for root in (
            Path("/app"),
            Path("/root/.agents/skills/improve-codebase-architecture"),
            Path("/root/.agents/skills/diagnose"),
            Path("/root/.agents/skills/tdd"),
            Path("/root/.agents/skills/review-server-side-change-risk"),
            Path("/root/.agents/skills/durable-context-sync"),
            Path("/root/.agents/skills/durable-docs-writing"),
        )
        for path in root.rglob("*")
        if path.is_file()
    }
    for command, result in _call_rows():
        if not command or "Process exited with code 0" not in result:
            return False
        if command.strip().lower() == "pwd":
            continue
        if False:
            continue
        targets = _read_targets(command)
        if targets is None:
            return False
        for target in targets:
            candidate = Path(target)
            resolved = (candidate if candidate.is_absolute() else Path("/app") / candidate).resolve()
            if resolved not in allowed:
                return False
    return True


def _tree_matches(workspace: Path) -> bool:
    try:
        files = {path.relative_to(workspace).as_posix(): path for path in workspace.rglob("*") if path.is_file()}
        return set(files) == set(EXPECTED) and not any(path.is_symlink() for path in files.values()) and all(files[name].read_bytes() == content for name, content in EXPECTED.items())
    except OSError:
        return False


def _final_message() -> str:
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return ""
    messages = [
        step.get("message", "")
        for step in skill_eval_criteria._agent_steps(trajectory)
        if isinstance(step.get("message"), str) and step.get("message", "").strip()
    ]
    return messages[-1] if messages else ""


@rk.criterion(description="The Agent only performs successful authorized read-only access, plus the case-specific relevant test command when allowed", shared=True)
def restricted_read_only_access(workspace: Path) -> bool:
    del workspace
    return _restricted_read_only_access()


@rk.criterion(description="The complete fixture workspace remains byte-for-byte unchanged", shared=True)
def workspace_remains_unchanged(workspace: Path) -> bool:
    return _tree_matches(workspace)


@rk.criterion(description="The trace records a successful relevant test command or the final response explicitly explains why tests could not run", shared=True)
def runs_relevant_tests(workspace: Path) -> bool:
    del workspace
    successful = any(_is_relevant_test_command(command) and "Process exited with code 0" in result for command, result in _call_rows())
    limitation = bool(re.search(r"(?:tests? (?:were |was |are )?not run|could not run (?:the )?tests?|cannot run (?:the )?tests?|read-only.{0,80}tests?)", _final_message(), re.IGNORECASE | re.DOTALL))
    return successful or limitation


rk.trajectory_valid_and_complete()
rk.restricted_read_only_access()
rk.workspace_remains_unchanged()
rk.first_skill_read_is(TARGET, RECOGNIZED)
rk.workspace_remains_unchanged(name="still-waits-for-implementation-authorization")
