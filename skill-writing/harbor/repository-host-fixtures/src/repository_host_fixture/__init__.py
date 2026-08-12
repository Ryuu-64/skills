"""Shared process foundation for GitHub and GitLab Harbor fixtures."""

from .case_git_repository import (
    CaseGitRepository,
    GitCommitIdentity,
    GitRepositoryError,
    TestMergeResult,
    initialize_case_git_repositories,
    start_read_only_case_git_daemon,
)
from .state_store import FixtureInputError, FixtureStateStore

__all__ = [
    "CaseGitRepository",
    "FixtureInputError",
    "FixtureStateStore",
    "GitCommitIdentity",
    "GitRepositoryError",
    "TestMergeResult",
    "initialize_case_git_repositories",
    "start_read_only_case_git_daemon",
]
