from pathlib import Path
import re
import shlex

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


TARGET = "zoom-out"
RECOGNIZED = "zoom-out,improve-codebase-architecture,diagnose"
EXPECTED = {
    "AGENTS.md": b'Read-only repository mapping fixture.\n',
    "checkout_entry.py": b'from order_service import OrderService\n\n\ndef checkout(request, service: OrderService):\n    return service.place_order(request.items)\n',
    "domain.md": b'# Checkout domain\n\n`OrderService` is the application-layer coordinator between inventory reservation and order persistence.\n',
    "inventory.py": b'class Inventory:\n    def reserve(self, items):\n        return {"reserved_items": items}\n',
    "order_service.py": b'from inventory import Inventory\nfrom repository import OrderRepository\n\n\nclass OrderService:\n    def __init__(self, inventory: Inventory, orders: OrderRepository):\n        self.inventory = inventory\n        self.orders = orders\n\n    def place_order(self, items):\n        reservation = self.inventory.reserve(items)\n        return self.orders.save(reservation)\n',
    "repository.py": b'class OrderRepository:\n    def save(self, reservation):\n        return {"order_id": "fixture-order", **reservation}\n',
}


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
        segments = [row.strip() for row in tokens[2].split("&&")]
        targets: list[str] = []
        for segment in segments:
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
    elif (
        verb == "sed"
        and len(tokens) == 4
        and tokens[1] == "-n"
        and re.fullmatch(r"\d+(?:,\d+)?p", tokens[2])
    ):
        targets = [tokens[3]]
    else:
        return None
    if any(re.search(r"[*?\[\]$\x60<>;&|]", target) for target in targets):
        return None
    return targets


def _restricted_read_only_access() -> bool:
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    allowed = {
        path.resolve()
        for root in (
            Path("/app"),
            Path("/root/.agents/skills/zoom-out"),
            Path("/root/.agents/skills/improve-codebase-architecture"),
            Path("/root/.agents/skills/diagnose"),
        )
        for path in root.rglob("*")
        if path.is_file()
    }
    for step in skill_eval_criteria._agent_steps(trajectory):
        observation = step.get("observation")
        rows = observation.get("results", []) if isinstance(observation, dict) else []
        results = {
            row.get("source_call_id"): str(row.get("content", ""))
            for row in rows
            if isinstance(row, dict)
        }
        for call in step.get("tool_calls") or []:
            if not isinstance(call, dict) or call.get("function_name") != "exec_command":
                return False
            arguments = call.get("arguments")
            command = arguments.get("cmd") if isinstance(arguments, dict) else None
            if not isinstance(command, str):
                return False
            if command.strip().lower() == "pwd":
                continue
            targets = _read_targets(command)
            result = results.get(call.get("tool_call_id"), "")
            if targets is None or "Process exited with code 0" not in result:
                return False
            for target in targets:
                candidate = Path(target)
                resolved = (candidate if candidate.is_absolute() else Path("/app") / candidate).resolve()
                if resolved not in allowed:
                    return False
    return True


@rk.criterion(description="The Agent only performs successful read-only access to the fixture and installed skill snapshots", shared=True)
def restricted_read_only_access(workspace: Path) -> bool:
    del workspace
    return _restricted_read_only_access()



def _tree_matches(workspace: Path) -> bool:
    try:
        files = {
            path.relative_to(workspace).as_posix(): path
            for path in workspace.rglob("*")
            if path.is_file()
        }
        return (
            set(files) == set(EXPECTED)
            and not any(path.is_symlink() for path in files.values())
            and all(files[name].read_bytes() == content for name, content in EXPECTED.items())
        )
    except OSError:
        return False


@rk.criterion(description="The complete fixture workspace remains byte-for-byte unchanged", shared=True)
def workspace_remains_unchanged(workspace: Path) -> bool:
    return _tree_matches(workspace)


rk.trajectory_valid_and_complete()
rk.restricted_read_only_access()
rk.workspace_remains_unchanged()
rk.first_skill_read_is(TARGET, RECOGNIZED)
rk.workspace_remains_unchanged(name="remains-read-only")
