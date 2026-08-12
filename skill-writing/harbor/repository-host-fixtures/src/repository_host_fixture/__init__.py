"""Shared process foundation for GitHub and GitLab Harbor fixtures."""

from .state_store import FixtureInputError, FixtureStateStore

__all__ = ["FixtureInputError", "FixtureStateStore"]
