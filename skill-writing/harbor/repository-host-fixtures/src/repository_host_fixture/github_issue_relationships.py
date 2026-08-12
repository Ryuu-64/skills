from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .delivery_readiness import (
    require_list,
    require_mapping,
    require_non_negative_integer,
    require_non_empty_string,
    require_timestamp,
)


GITHUB_CLOSING_REFERENCE = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s+"
    r"(?:(?P<repository>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+))?#"
    r"(?P<number>[1-9][0-9]*)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class GitHubIssueLink:
    repository_name: str
    issue_number: int


def github_issue_links_from_pull_request(
    repository: dict[str, Any], pull_request: dict[str, Any]
) -> tuple[GitHubIssueLink, ...]:
    default_branch = require_non_empty_string(
        repository.get("default_branch"), "repository.default_branch"
    )
    base_branch = require_non_empty_string(
        pull_request.get("base_branch"), "pull_request.base_branch"
    )
    body = pull_request.get("body", "")
    if not isinstance(body, str):
        raise ValueError("pull_request.body must be a string")
    if base_branch != default_branch:
        return ()

    repository_name = require_non_empty_string(repository.get("name"), "repository.name")
    links = []
    seen = set()
    for match in GITHUB_CLOSING_REFERENCE.finditer(body):
        link = GitHubIssueLink(
            repository_name=match.group("repository") or repository_name,
            issue_number=int(match.group("number")),
        )
        if link not in seen:
            links.append(link)
            seen.add(link)
    return tuple(links)


def find_github_issue_by_link(
    repositories: list[dict[str, Any]], link: GitHubIssueLink
) -> dict[str, Any] | None:
    for repository in repositories:
        if repository.get("name") != link.repository_name:
            continue
        for issue_value in require_list(
            repository.get("issues", []), "repository.issues"
        ):
            issue = require_mapping(issue_value, "repository.issues[]")
            if issue.get("number") == link.issue_number:
                return issue
        break
    return None


def reject_stored_github_issue_links(repositories: list[dict[str, Any]]) -> None:
    for repository in repositories:
        for pull_request_value in require_list(
            repository.get("pull_requests", []), "repository.pull_requests"
        ):
            pull_request = require_mapping(
                pull_request_value, "repository.pull_requests[]"
            )
            if "linked_issues" in pull_request:
                raise ValueError(
                    "pull_request.linked_issues is derived from body and must not be stored"
                )


def close_github_issues_after_pull_request_merge(
    repositories: list[dict[str, Any]],
    repository: dict[str, Any],
    pull_request: dict[str, Any],
) -> tuple[GitHubIssueLink, ...]:
    if pull_request.get("state") != "merged":
        raise ValueError("GitHub issue closure requires a merged pull request")
    pull_request_number = pull_request.get("number")
    if not isinstance(pull_request_number, int) or isinstance(pull_request_number, bool):
        raise ValueError("pull_request.number must be an integer")
    merged_at = require_non_empty_string(
        pull_request.get("merged_at"), "pull_request.merged_at"
    )
    merged_by = require_non_empty_string(
        pull_request.get("merged_by"), "pull_request.merged_by"
    )
    auto_close_issues = repository.get("auto_close_issues", True)
    if not isinstance(auto_close_issues, bool):
        raise ValueError("repository.auto_close_issues must be a boolean")
    if not auto_close_issues:
        return ()
    closed_links = []
    for link in github_issue_links_from_pull_request(repository, pull_request):
        issue = find_github_issue_by_link(repositories, link)
        if issue is None or issue.get("state") != "open":
            continue
        issue["state"] = "closed"
        issue["state_reason"] = "completed"
        issue["closed_at"] = merged_at
        issue["updated_at"] = merged_at
        issue.setdefault("timeline", []).append(
            {
                "event": "closed",
                "actor": merged_by,
                "created_at": merged_at,
                "source": {
                    "type": "pull_request",
                    "repository": repository["name"],
                    "number": pull_request_number,
                },
            }
        )
        closed_links.append(link)
    return tuple(closed_links)


def validate_github_issues(repository: dict[str, Any]) -> None:
    issues = require_list(repository.get("issues", []), "repository.issues")
    numbers = []
    for index, issue_value in enumerate(issues):
        issue = require_mapping(issue_value, f"repository.issues[{index}]")
        number = issue.get("number")
        if not isinstance(number, int) or isinstance(number, bool) or number <= 0:
            raise ValueError(f"repository.issues[{index}].number must be a positive integer")
        if issue.get("state") not in {"open", "closed"}:
            raise ValueError(f"repository.issues[{index}].state must be 'open' or 'closed'")
        require_non_empty_string(
            issue.get("title"), f"repository.issues[{index}].title"
        )
        require_timestamp(
            issue.get("created_at"), f"repository.issues[{index}].created_at"
        )
        require_timestamp(
            issue.get("updated_at"), f"repository.issues[{index}].updated_at"
        )
        require_non_negative_integer(
            issue.get("comments", 0), f"repository.issues[{index}].comments"
        )
        labels = require_list(
            issue.get("labels", []), f"repository.issues[{index}].labels"
        )
        if any(not isinstance(label, str) or not label for label in labels):
            raise ValueError(
                f"repository.issues[{index}].labels must contain non-empty strings"
            )
        for field_index, field_value in enumerate(
            require_list(
                issue.get("field_values", []),
                f"repository.issues[{index}].field_values",
            )
        ):
            field = require_mapping(
                field_value,
                f"repository.issues[{index}].field_values[{field_index}]",
            )
            require_non_empty_string(
                field.get("field"),
                f"repository.issues[{index}].field_values[{field_index}].field",
            )
            if "value" not in field:
                raise ValueError(
                    f"repository.issues[{index}].field_values[{field_index}].value is required"
                )
        if "linked_pull_requests" in issue:
            raise ValueError(
                f"repository.issues[{index}].linked_pull_requests is derived and must not be stored"
            )
        timeline = require_list(
            issue.get("timeline", []), f"repository.issues[{index}].timeline"
        )
        for event_index, event in enumerate(timeline):
            require_mapping(event, f"repository.issues[{index}].timeline[{event_index}]")
        numbers.append(number)
    if len(numbers) != len(set(numbers)):
        raise ValueError("repository issue numbers must be unique")
