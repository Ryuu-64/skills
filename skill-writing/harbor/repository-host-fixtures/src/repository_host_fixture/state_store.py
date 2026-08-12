from __future__ import annotations

import json
import os
import shutil
import threading
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class FixtureInputError(ValueError):
    """The case supplied contradictory or structurally invalid fixture data."""


def read_json_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise FixtureInputError(f"cannot read fixture JSON {path}: {error}") from error
    if not isinstance(value, dict):
        raise FixtureInputError(f"fixture JSON must contain an object: {path}")
    return value


def write_json_atomically(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary_path, path)


class FixtureStateStore:
    def __init__(self, *, platform: str, state_directory: Path):
        self.platform = platform
        self.state_directory = state_directory
        self._lock = threading.RLock()

    @classmethod
    def initialize(
        cls,
        *,
        platform: str,
        initial_state_path: Path,
        state_directory: Path,
    ) -> "FixtureStateStore":
        initial_state = read_json_object(initial_state_path)
        cls.validate_initial_state(initial_state, platform=platform)
        store = cls(platform=platform, state_directory=state_directory)
        state_directory.mkdir(parents=True, exist_ok=True)
        state_path = store.state_path
        if state_path.exists():
            current_state = read_json_object(state_path)
            cls.validate_initial_state(current_state, platform=platform)
        else:
            write_json_atomically(state_path, initial_state)
        return store

    @classmethod
    def load(
        cls,
        *,
        platform: str,
        initial_state_path: Path,
        state_directory: Path,
    ) -> "FixtureStateStore":
        initial_state = read_json_object(initial_state_path)
        cls.validate_initial_state(initial_state, platform=platform)
        store = cls(platform=platform, state_directory=state_directory)
        if not store.state_path.is_file():
            raise FixtureInputError(
                f"fixture runtime state was not initialized: {store.state_path}"
            )
        current_state = read_json_object(store.state_path)
        cls.validate_initial_state(current_state, platform=platform)
        return store

    @staticmethod
    def validate_initial_state(state: dict[str, Any], *, platform: str) -> None:
        if state.get("schema_version") != 1:
            raise FixtureInputError("fixture schema_version must equal 1")
        if state.get("platform") != platform:
            raise FixtureInputError(
                f"fixture platform {state.get('platform')!r} does not match {platform!r}"
            )
        repositories = state.get("repositories")
        if not isinstance(repositories, list):
            raise FixtureInputError("fixture repositories must be a list")
        names = [row.get("name") for row in repositories if isinstance(row, dict)]
        if len(names) != len(repositories) or any(not name for name in names):
            raise FixtureInputError("every fixture repository must have a non-empty name")
        if len(names) != len(set(names)):
            raise FixtureInputError("fixture repository names must be unique")
        try:
            if platform == "github":
                from .github_readiness import validate_github_repository_state

                for repository in repositories:
                    validate_github_repository_state(repository)
            elif platform == "gitlab":
                from .gitlab_readiness import validate_gitlab_repository_state

                for repository in repositories:
                    validate_gitlab_repository_state(repository)
        except ValueError as error:
            raise FixtureInputError(str(error)) from error

    @property
    def state_path(self) -> Path:
        return self.state_directory / "state.json"

    def read_state(self) -> dict[str, Any]:
        with self._lock:
            return deepcopy(read_json_object(self.state_path))

    def replace_state(self, state: dict[str, Any]) -> None:
        self.validate_initial_state(state, platform=self.platform)
        with self._lock:
            write_json_atomically(self.state_path, state)

    def append_record(self, record_name: str, record: dict[str, Any]) -> None:
        if record_name not in {"calls", "transitions", "fixture-errors"}:
            raise ValueError(f"unsupported fixture record: {record_name}")
        entry = {
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "platform": self.platform,
            **record,
        }
        line = json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n"
        with self._lock:
            path = self.state_directory / f"{record_name}.jsonl"
            with path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(line)

    def write_evidence(self, evidence_directory: Path) -> None:
        with self._lock:
            evidence_directory.mkdir(parents=True, exist_ok=True)
            write_json_atomically(evidence_directory / "final-state.json", self.read_state())
            for record_name in ("calls", "transitions", "fixture-errors"):
                source = self.state_directory / f"{record_name}.jsonl"
                destination = evidence_directory / f"{record_name}.jsonl"
                if source.exists():
                    shutil.copyfile(source, destination)
                else:
                    destination.write_text("", encoding="utf-8")
