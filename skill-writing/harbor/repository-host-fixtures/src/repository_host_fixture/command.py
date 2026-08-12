from __future__ import annotations

import argparse
import os
from pathlib import Path

from .github_api import serve_github_api
from .state_store import FixtureStateStore


SUPPORTED_PLATFORMS = ("github", "gitlab")


def required_path(variable_name: str) -> Path:
    value = os.environ.get(variable_name)
    if not value:
        raise ValueError(f"{variable_name} must be an absolute path")
    path = Path(value)
    if not path.is_absolute():
        raise ValueError(f"{variable_name} must be an absolute path: {value}")
    return path


def selected_platform() -> str:
    platform = os.environ.get("FIXTURE_PLATFORM", "")
    if platform not in SUPPORTED_PLATFORMS:
        expected = ", ".join(SUPPORTED_PLATFORMS)
        raise ValueError(f"FIXTURE_PLATFORM must be one of: {expected}")
    return platform


def initialize_state_store() -> FixtureStateStore:
    return FixtureStateStore.initialize(
        platform=selected_platform(),
        initial_state_path=required_path("FIXTURE_INITIAL_STATE"),
        state_directory=required_path("FIXTURE_STATE_DIR"),
    )


def serve_github_enterprise_api() -> int:
    store = initialize_state_store()
    if store.platform != "github":
        raise ValueError("serve-github-api requires FIXTURE_PLATFORM=github")
    host = os.environ.get("GITHUB_API_LISTEN_HOST", "0.0.0.0")
    port = int(os.environ.get("GITHUB_API_PORT", "80"))
    serve_github_api(store, host=host, port=port)
    return 0


def write_evidence() -> int:
    store = FixtureStateStore.load(
        platform=selected_platform(),
        initial_state_path=required_path("FIXTURE_INITIAL_STATE"),
        state_directory=required_path("FIXTURE_STATE_DIR"),
    )
    store.write_evidence(required_path("FIXTURE_EVIDENCE_DIR"))
    return 0


def parser() -> argparse.ArgumentParser:
    command_parser = argparse.ArgumentParser(
        description="Run or snapshot one repository-host fixture sidecar."
    )
    command_parser.add_argument(
        "command", choices=("serve-github-api", "write-evidence")
    )
    return command_parser


def main(argv: list[str] | None = None) -> int:
    command = parser().parse_args(argv).command
    if command == "serve-github-api":
        return serve_github_enterprise_api()
    return write_evidence()
