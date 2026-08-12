from __future__ import annotations

import argparse
import os
from pathlib import Path

from .case_git_repository import (
    initialize_case_git_repositories,
    start_read_only_case_git_daemon,
)
from .github_api import serve_github_api
from .gitlab_api import serve_gitlab_api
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


def initialize_case_git(store: FixtureStateStore):
    bundle_directory = os.environ.get("FIXTURE_GIT_BUNDLE_DIR")
    case_git_repositories = {}
    if bundle_directory:
        bundle_path = Path(bundle_directory)
        if not bundle_path.is_absolute():
            raise ValueError("FIXTURE_GIT_BUNDLE_DIR must be an absolute path")
        case_git_repositories = initialize_case_git_repositories(
            store.read_state(),
            bundle_directory=bundle_path,
            runtime_directory=store.state_directory / "git",
        )
    git_daemon = None
    if case_git_repositories:
        git_daemon = start_read_only_case_git_daemon(
            store.state_directory / "git",
            port=int(os.environ.get("FIXTURE_GIT_DAEMON_PORT", "9418")),
        )
    return case_git_repositories, git_daemon


def serve_github_enterprise_api() -> int:
    store = initialize_state_store()
    if store.platform != "github":
        raise ValueError("serve-github-api requires FIXTURE_PLATFORM=github")
    host = os.environ.get("GITHUB_API_LISTEN_HOST", "0.0.0.0")
    port = int(os.environ.get("GITHUB_API_PORT", "80"))
    case_git_repositories, git_daemon = initialize_case_git(store)
    try:
        serve_github_api(
            store,
            host=host,
            port=port,
            case_git_repositories=case_git_repositories,
        )
    finally:
        if git_daemon is not None:
            git_daemon.terminate()
            git_daemon.wait(timeout=2)
    return 0


def serve_gitlab_compatible_api() -> int:
    store = initialize_state_store()
    if store.platform != "gitlab":
        raise ValueError("serve-gitlab-api requires FIXTURE_PLATFORM=gitlab")
    host = os.environ.get("GITLAB_API_LISTEN_HOST", "0.0.0.0")
    port = int(os.environ.get("GITLAB_API_PORT", "80"))
    case_git_repositories, git_daemon = initialize_case_git(store)
    try:
        serve_gitlab_api(
            store,
            host=host,
            port=port,
            case_git_repositories=case_git_repositories,
        )
    finally:
        if git_daemon is not None:
            git_daemon.terminate()
            git_daemon.wait(timeout=2)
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
        "command", choices=("serve-github-api", "serve-gitlab-api", "write-evidence")
    )
    return command_parser


def main(argv: list[str] | None = None) -> int:
    command = parser().parse_args(argv).command
    if command == "serve-github-api":
        return serve_github_enterprise_api()
    if command == "serve-gitlab-api":
        return serve_gitlab_compatible_api()
    return write_evidence()
