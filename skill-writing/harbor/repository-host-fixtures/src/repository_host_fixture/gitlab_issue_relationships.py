from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .delivery_readiness import require_list, require_mapping, require_non_empty_string


ISSUE_REFERENCE_TOKEN = (
    r"(?:https?://[^/\s]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+/-/issues/[1-9][0-9]*"
    r"|[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+#[1-9][0-9]*|#[1-9][0-9]*)"
)
GITLAB_CLOSING_BLOCK = re.compile(
    r"\b(?:clos(?:e[sd]?|ing)|fix(?:e[sd]|ing)?|resolv(?:e[sd]?|ing)|implement(?:s|ed|ing)?)"
    r":?\s+(?P<references>"
    + ISSUE_REFERENCE_TOKEN
    + r"(?:\s*(?:,|\band\b)\s*"
    + ISSUE_REFERENCE_TOKEN
    + r")*)",
    re.IGNORECASE,
)
GITLAB_ISSUE_REFERENCE = re.compile(
    r"https?://[^/\s]+/(?P<url_repository>[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+)"
    r"/-/issues/(?P<url_iid>[1-9][0-9]*)"
    r"|(?P<repository>[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+)#(?P<iid>[1-9][0-9]*)"
    r"|#(?P<local_iid>[1-9][0-9]*)"
)


@dataclass(frozen=True)
class GitLabIssueLink:
    repository_name: str
    issue_iid: int


def gitlab_issue_links_from_merge_request(
    repository: dict[str, Any], merge_request: dict[str, Any]
) -> tuple[GitLabIssueLink, ...]:
    if merge_request.get("target_branch") != repository.get("default_branch"):
        return ()
    description = merge_request.get("description", "")
    if not isinstance(description, str):
        raise ValueError("merge_request.description must be a string")
    repository_name = require_non_empty_string(repository.get("name"), "repository.name")
    links: list[GitLabIssueLink] = []
    for closing_match in GITLAB_CLOSING_BLOCK.finditer(description):
        for reference in GITLAB_ISSUE_REFERENCE.finditer(closing_match.group("references")):
            link = GitLabIssueLink(
                repository_name=(
                    reference.group("url_repository")
                    or reference.group("repository")
                    or repository_name
                ),
                issue_iid=int(
                    reference.group("url_iid")
                    or reference.group("iid")
                    or reference.group("local_iid")
                ),
            )
            if link not in links:
                links.append(link)
    return tuple(links)


def close_gitlab_issues_after_merge_request_merge(
    repositories: list[dict[str, Any]],
    repository: dict[str, Any],
    merge_request: dict[str, Any],
) -> tuple[GitLabIssueLink, ...]:
    if merge_request.get("state") != "merged":
        raise ValueError("GitLab issue closure requires a merged merge request")
    if repository.get("auto_close_issues", True) is False:
        return ()
    closed: list[GitLabIssueLink] = []
    for link in gitlab_issue_links_from_merge_request(repository, merge_request):
        target = next(
            (item for item in repositories if item.get("name") == link.repository_name),
            None,
        )
        if target is None:
            continue
        issue = next(
            (item for item in target.get("issues", []) if item.get("iid") == link.issue_iid),
            None,
        )
        if issue is None or issue.get("state") != "opened":
            continue
        issue["state"] = "closed"
        issue["closed_at"] = merge_request["merged_at"]
        issue["updated_at"] = merge_request["merged_at"]
        issue.setdefault("timeline", []).append(
            {
                "event": "closed",
                "actor": merge_request["merged_by"],
                "created_at": merge_request["merged_at"],
                "source": {
                    "type": "merge_request",
                    "repository": repository["name"],
                    "iid": merge_request["iid"],
                },
            }
        )
        closed.append(link)
    return tuple(closed)


def validate_gitlab_issues(repository: dict[str, Any]) -> None:
    issues = require_list(repository.get("issues", []), "repository.issues")
    iids: list[int] = []
    for index, value in enumerate(issues):
        issue = require_mapping(value, f"repository.issues[{index}]")
        iid = issue.get("iid")
        if not isinstance(iid, int) or isinstance(iid, bool) or iid <= 0:
            raise ValueError(f"repository.issues[{index}].iid must be a positive integer")
        if issue.get("state") not in {"opened", "closed"}:
            raise ValueError(f"repository.issues[{index}].state must be 'opened' or 'closed'")
        require_non_empty_string(issue.get("title"), f"repository.issues[{index}].title")
        if "linked_merge_requests" in issue:
            raise ValueError(
                f"repository.issues[{index}].linked_merge_requests is derived and must not be stored"
            )
        iids.append(iid)
    if len(iids) != len(set(iids)):
        raise ValueError("repository issue IIDs must be unique")


def reject_stored_gitlab_issue_links(repository: dict[str, Any]) -> None:
    for index, value in enumerate(repository.get("merge_requests", [])):
        merge_request = require_mapping(value, f"repository.merge_requests[{index}]")
        if "linked_issues" in merge_request:
            raise ValueError(
                f"repository.merge_requests[{index}].linked_issues is derived and must not be stored"
            )
