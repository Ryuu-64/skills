from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Callable
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, TypeVar


StateChangeResult = TypeVar("StateChangeResult")
RECORD_TABLE_BY_NAME = {
    "calls": "calls",
    "transitions": "transitions",
    "fixture-errors": "fixture_errors",
}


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
    temporary_path.replace(path)


def recorded_entry(platform: str, record: dict[str, Any]) -> dict[str, Any]:
    return {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "platform": platform,
        **record,
    }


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
        state_directory.mkdir(parents=True, exist_ok=True)
        store = cls(platform=platform, state_directory=state_directory)
        with store._open_connection() as connection:
            store._create_schema(connection)
            row = connection.execute(
                "SELECT state_json FROM fixture_state WHERE id = 1"
            ).fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO fixture_state (id, state_json) VALUES (1, ?)",
                    (json.dumps(initial_state, ensure_ascii=False, sort_keys=True),),
                )
            else:
                current_state = store._decode_state(row[0])
                cls.validate_initial_state(current_state, platform=platform)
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
        if not store.database_path.is_file():
            raise FixtureInputError(
                f"fixture runtime state was not initialized: {store.database_path}"
            )
        current_state = store.read_state()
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
                authenticated_user = state.get("authenticated_user")
                if (
                    not isinstance(authenticated_user, dict)
                    or not isinstance(authenticated_user.get("login"), str)
                    or not authenticated_user["login"]
                ):
                    raise FixtureInputError(
                        "github fixture authenticated_user.login must be a non-empty string"
                    )
                from .github_issue_relationships import reject_stored_github_issue_links
                from .github_readiness import validate_github_repository_state

                for repository in repositories:
                    validate_github_repository_state(repository)
                reject_stored_github_issue_links(repositories)
            elif platform == "gitlab":
                from .gitlab_readiness import validate_gitlab_repository_state

                authenticated_user = state.get("authenticated_user")
                if (
                    not isinstance(authenticated_user, dict)
                    or not isinstance(authenticated_user.get("username"), str)
                    or not authenticated_user["username"]
                ):
                    raise FixtureInputError(
                        "gitlab fixture authenticated_user.username must be a non-empty string"
                    )

                for repository in repositories:
                    validate_gitlab_repository_state(repository)
        except ValueError as error:
            raise FixtureInputError(str(error)) from error

    @property
    def database_path(self) -> Path:
        return self.state_directory / "fixture.sqlite3"

    def read_state(self) -> dict[str, Any]:
        with self._lock, self._open_connection() as connection:
            row = connection.execute(
                "SELECT state_json FROM fixture_state WHERE id = 1"
            ).fetchone()
            if row is None:
                raise FixtureInputError("fixture database has no current state")
            return deepcopy(self._decode_state(row[0]))

    def replace_state(self, state: dict[str, Any]) -> None:
        self.validate_initial_state(state, platform=self.platform)
        with self._lock, self._open_connection() as connection:
            connection.execute(
                "UPDATE fixture_state SET state_json = ? WHERE id = 1",
                (json.dumps(state, ensure_ascii=False, sort_keys=True),),
            )

    def apply_state_change(
        self,
        change: Callable[[dict[str, Any]], StateChangeResult],
        *,
        transition: dict[str, Any],
    ) -> StateChangeResult:
        with self._lock, self._open_connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT state_json FROM fixture_state WHERE id = 1"
            ).fetchone()
            if row is None:
                raise FixtureInputError("fixture database has no current state")
            state = self._decode_state(row[0])
            result = change(state)
            self.validate_initial_state(state, platform=self.platform)
            connection.execute(
                "UPDATE fixture_state SET state_json = ? WHERE id = 1",
                (json.dumps(state, ensure_ascii=False, sort_keys=True),),
            )
            self._insert_record(connection, "transitions", transition)
            return result

    def append_record(self, record_name: str, record: dict[str, Any]) -> None:
        if record_name not in RECORD_TABLE_BY_NAME:
            raise ValueError(f"unsupported fixture record: {record_name}")
        with self._lock, self._open_connection() as connection:
            self._insert_record(connection, record_name, record)

    def write_evidence(self, evidence_directory: Path) -> None:
        with self._lock, self._open_connection() as connection:
            evidence_directory.mkdir(parents=True, exist_ok=True)
            row = connection.execute(
                "SELECT state_json FROM fixture_state WHERE id = 1"
            ).fetchone()
            if row is None:
                raise FixtureInputError("fixture database has no current state")
            write_json_atomically(
                evidence_directory / "final-state.json", self._decode_state(row[0])
            )
            for record_name, table_name in RECORD_TABLE_BY_NAME.items():
                rows = connection.execute(
                    f"SELECT record_json FROM {table_name} ORDER BY id"
                ).fetchall()
                destination = evidence_directory / f"{record_name}.jsonl"
                with destination.open("w", encoding="utf-8", newline="\n") as stream:
                    for record_row in rows:
                        stream.write(record_row[0] + "\n")

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=30)
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _open_connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @staticmethod
    def _create_schema(connection: sqlite3.Connection) -> None:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS fixture_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                state_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS calls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS transitions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS fixture_errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_json TEXT NOT NULL
            );
            """
        )

    def _insert_record(
        self,
        connection: sqlite3.Connection,
        record_name: str,
        record: dict[str, Any],
    ) -> None:
        table_name = RECORD_TABLE_BY_NAME[record_name]
        entry = recorded_entry(self.platform, record)
        connection.execute(
            f"INSERT INTO {table_name} (record_json) VALUES (?)",
            (json.dumps(entry, ensure_ascii=False, sort_keys=True),),
        )

    @staticmethod
    def _decode_state(state_json: str) -> dict[str, Any]:
        state = json.loads(state_json)
        if not isinstance(state, dict):
            raise FixtureInputError("fixture database state must be a JSON object")
        return state
