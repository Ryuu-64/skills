from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from .case_git_repository import CaseGitRepository, GitCommitIdentity, GitRepositoryError
from .delivery_readiness import require_list, require_mapping, require_non_empty_string
from .gitlab_issue_relationships import close_gitlab_issues_after_merge_request_merge
from .gitlab_readiness import (
    assess_merge_request_delivery_readiness,
    current_gitlab_approvals,
    gitlab_detailed_merge_status,
    latest_merge_request_pipeline,
)
from .state_store import FixtureStateStore


PROJECT_PATH = re.compile(r"^/api/v4/projects/(?P<project>[^/]+)$")
ISSUES_PATH = re.compile(r"^/api/v4/projects/(?P<project>[^/]+)/issues$")
ISSUE_PATH = re.compile(r"^/api/v4/projects/(?P<project>[^/]+)/issues/(?P<iid>[1-9][0-9]*)$")
ISSUE_NOTES_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/issues/(?P<iid>[1-9][0-9]*)/notes$"
)
MERGE_REQUESTS_PATH = re.compile(r"^/api/v4/projects/(?P<project>[^/]+)/merge_requests$")
MERGE_REQUEST_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/merge_requests/(?P<iid>[1-9][0-9]*)$"
)
MERGE_REQUEST_APPROVAL_STATE_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/merge_requests/"
    r"(?P<iid>[1-9][0-9]*)/approval_state$"
)
MERGE_REQUEST_DISCUSSIONS_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/merge_requests/"
    r"(?P<iid>[1-9][0-9]*)/discussions$"
)
MERGE_REQUEST_DIFF_VERSIONS_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/merge_requests/"
    r"(?P<iid>[1-9][0-9]*)/versions$"
)
MERGE_REQUEST_DIFF_VERSION_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/merge_requests/"
    r"(?P<iid>[1-9][0-9]*)/versions/(?P<version>[1-9][0-9]*)$"
)
MERGE_REQUEST_RAW_DIFF_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/merge_requests/"
    r"(?P<iid>[1-9][0-9]*)/raw_diffs$"
)
PIPELINE_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/pipelines/(?P<pipeline>[1-9][0-9]*)$"
)
PIPELINE_JOBS_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/pipelines/(?P<pipeline>[1-9][0-9]*)/jobs$"
)
COMMIT_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/repository/commits/(?P<ref>[^/]+)$"
)
USERS_PATH = "/api/v4/users"
MERGE_REQUEST_MERGE_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/merge_requests/"
    r"(?P<iid>[1-9][0-9]*)/merge$"
)
MERGE_REQUEST_REBASE_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/merge_requests/"
    r"(?P<iid>[1-9][0-9]*)/rebase$"
)
PIPELINES_PATH = re.compile(r"^/api/v4/projects/(?P<project>[^/]+)/pipelines$")
PIPELINE_VARIABLES_PATH = re.compile(
    r"^/api/v4/projects/(?P<project>[^/]+)/pipelines/(?P<pipeline>[1-9][0-9]*)/variables$"
)
MILESTONES_PATH = re.compile(r"^/api/v4/projects/(?P<project>[^/]+)/milestones$")
BRANCHES_PATH = re.compile(r"^/api/v4/projects/(?P<project>[^/]+)/repository/branches$")


@dataclass(frozen=True)
class GitLabApiResponse:
    status: int
    body: object
    headers: dict[str, str] | None = None
    content_type: str = "application/json"


class GitLabPlatformError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class GitLabApi:
    def __init__(
        self,
        state_store: FixtureStateStore,
        *,
        case_git_repositories: dict[str, CaseGitRepository] | None = None,
    ):
        if state_store.platform != "gitlab":
            raise ValueError("GitLabApi requires a gitlab fixture state store")
        self.state_store = state_store
        self.case_git_repositories = case_git_repositories or {}

    def handle_request(
        self, method: str, path: str, body: object | None = None
    ) -> GitLabApiResponse:
        if method == "GET" and path == "/_ping":
            return GitLabApiResponse(200, {"ok": True})

        parsed = urlsplit(path)
        request_path = parsed.path
        query = parse_qs(parsed.query)
        state = self.state_store.read_state()

        if method == "GET" and request_path == "/api/v4/user":
            return GitLabApiResponse(200, gitlab_user(state["authenticated_user"]))
        if method == "GET" and request_path == USERS_PATH:
            users = all_gitlab_users(state)
            username = first(query, "username")
            if username:
                users = [user for user in users if user["username"] == username]
            return paginated_response(users, query)

        match = PROJECT_PATH.fullmatch(request_path)
        if method == "GET" and match:
            return GitLabApiResponse(200, gitlab_project(find_repository(state, match.group("project"))))

        match = ISSUES_PATH.fullmatch(request_path)
        if method == "GET" and match:
            repository = find_repository(state, match.group("project"))
            issues = filter_issues(repository.get("issues", []), query)
            return paginated_response([gitlab_issue(repository, issue) for issue in issues], query)

        match = ISSUE_PATH.fullmatch(request_path)
        if method == "GET" and match:
            repository = find_repository(state, match.group("project"))
            issue = find_by_iid(repository.get("issues", []), int(match.group("iid")), "Issue")
            return GitLabApiResponse(200, gitlab_issue(repository, issue))

        match = ISSUE_NOTES_PATH.fullmatch(request_path)
        if method == "GET" and match:
            repository = find_repository(state, match.group("project"))
            issue = find_by_iid(repository.get("issues", []), int(match.group("iid")), "Issue")
            return paginated_response(issue.get("notes", []), query)

        match = MILESTONES_PATH.fullmatch(request_path)
        if method == "GET" and match:
            repository = find_repository(state, match.group("project"))
            milestones = list(repository.get("milestones", []))
            title = first(query, "title")
            if title:
                milestones = [row for row in milestones if row.get("title") == title]
            return paginated_response(milestones, query)

        match = BRANCHES_PATH.fullmatch(request_path)
        if match and method == "POST":
            return self._create_branch(
                decode_project(match.group("project")),
                require_request_object(body),
            )

        match = MERGE_REQUESTS_PATH.fullmatch(request_path)
        if match:
            repository = find_repository(state, match.group("project"))
            if method == "POST":
                return self._create_merge_request(repository["name"], require_request_object(body))
            if method == "GET":
                merge_requests = filter_merge_requests(repository.get("merge_requests", []), query)
                return paginated_response(
                    [gitlab_merge_request(repository, mr) for mr in merge_requests], query
                )

        match = MERGE_REQUEST_MERGE_PATH.fullmatch(request_path)
        if method == "PUT" and match:
            return self._merge_merge_request(
                decode_project(match.group("project")),
                int(match.group("iid")),
                require_request_object(body),
            )

        match = MERGE_REQUEST_REBASE_PATH.fullmatch(request_path)
        if method == "PUT" and match:
            return self._rebase_merge_request(
                decode_project(match.group("project")), int(match.group("iid"))
            )

        match = MERGE_REQUEST_PATH.fullmatch(request_path)
        if match:
            if method == "PUT":
                return self._update_merge_request(
                    decode_project(match.group("project")),
                    int(match.group("iid")),
                    require_request_object(body),
                )
            if method == "GET":
                repository, merge_request = find_merge_request(state, match)
                return GitLabApiResponse(200, gitlab_merge_request(repository, merge_request))

        for pattern, response_builder in (
            (MERGE_REQUEST_APPROVAL_STATE_PATH, "approval"),
            (MERGE_REQUEST_DISCUSSIONS_PATH, "discussions"),
            (MERGE_REQUEST_DIFF_VERSIONS_PATH, "diff_versions"),
            (MERGE_REQUEST_DIFF_VERSION_PATH, "diff_version"),
            (MERGE_REQUEST_RAW_DIFF_PATH, "raw_diff"),
        ):
            match = pattern.fullmatch(request_path)
            if method != "GET" or not match:
                continue
            repository, merge_request = find_merge_request(state, match)
            if response_builder == "approval":
                return GitLabApiResponse(200, approval_state(repository, merge_request))
            if response_builder == "discussions":
                return paginated_response(merge_request.get("discussions", []), query)
            if response_builder == "diff_versions":
                return paginated_response([diff_version(merge_request, include_diffs=False)], query)
            if response_builder == "diff_version":
                if int(match.group("version")) != merge_request.get("diff_version_id", 1):
                    raise GitLabPlatformError(404, "404 Not Found")
                return GitLabApiResponse(200, diff_version(merge_request, include_diffs=True))
            return GitLabApiResponse(
                200, merge_request.get("raw_diff", ""), content_type="text/plain; charset=utf-8"
            )

        match = PIPELINE_PATH.fullmatch(request_path)
        if method == "GET" and match:
            repository = find_repository(state, match.group("project"))
            return GitLabApiResponse(
                200, gitlab_pipeline(repository, find_pipeline(repository, int(match.group("pipeline"))))
            )

        match = PIPELINES_PATH.fullmatch(request_path)
        if method == "GET" and match:
            repository = find_repository(state, match.group("project"))
            pipelines = all_pipelines(repository)
            ref = first(query, "ref")
            status = first(query, "status")
            if ref:
                pipelines = [row for row in pipelines if row.get("ref") == ref]
            if status:
                pipelines = [row for row in pipelines if row.get("status") == status]
            return paginated_response(
                [gitlab_pipeline(repository, pipeline) for pipeline in pipelines], query
            )

        match = PIPELINE_JOBS_PATH.fullmatch(request_path)
        if method == "GET" and match:
            repository = find_repository(state, match.group("project"))
            pipeline = find_pipeline(repository, int(match.group("pipeline")))
            return paginated_response(pipeline.get("jobs", []), query)

        match = PIPELINE_VARIABLES_PATH.fullmatch(request_path)
        if method == "GET" and match:
            repository = find_repository(state, match.group("project"))
            pipeline = find_pipeline(repository, int(match.group("pipeline")))
            return paginated_response(pipeline.get("variables", []), query)

        match = COMMIT_PATH.fullmatch(request_path)
        if method == "GET" and match:
            repository = find_repository(state, match.group("project"))
            branch = find_branch(repository, unquote(match.group("ref")))
            return GitLabApiResponse(200, gitlab_commit(repository, branch))

        raise GitLabPlatformError(404, "404 Not Found")

    def _create_merge_request(
        self, repository_name: str, body: dict[str, Any]
    ) -> GitLabApiResponse:
        transition: dict[str, Any] = {}

        def create(state: dict[str, Any]) -> dict[str, Any]:
            repository = find_repository(state, repository_name)
            source_branch = require_body_string(body, "source_branch")
            target_branch = require_body_string(body, "target_branch")
            title = require_body_string(body, "title")
            source = find_branch(repository, source_branch)
            target = find_branch(repository, target_branch)
            merge_requests = require_list(
                repository.get("merge_requests", []), "repository.merge_requests"
            )
            if any(
                row.get("state") == "opened"
                and row.get("source_branch") == source_branch
                and row.get("target_branch") == target_branch
                for row in merge_requests
            ):
                raise GitLabPlatformError(409, "Another open merge request already exists")
            iid = max((row.get("iid", 0) for row in merge_requests), default=0) + 1
            created_at = utc_timestamp()
            merge_request = {
                "iid": iid,
                "title": title,
                "description": optional_body_string(body, "description"),
                "state": "opened",
                "draft": title_is_draft(title),
                "has_conflicts": False,
                "target_branch": target_branch,
                "source_branch": source_branch,
                "target_sha": target["sha"],
                "source_sha": source["sha"],
                "author": state["authenticated_user"]["username"],
                "reviewers": users_from_ids(state, body.get("reviewer_ids", [])),
                "assignees": users_from_ids(state, body.get("assignee_ids", [])),
                "labels": string_collection(body.get("labels", [])),
                "allow_collaboration": body_boolean(body, "allow_collaboration"),
                "remove_source_branch": body_boolean(body, "remove_source_branch"),
                "squash": body_boolean(body, "squash"),
                "milestone_id": optional_body_integer(body, "milestone_id"),
                "approvals": [],
                "pipelines": [],
                "status_checks": [],
                "blocked_by": [],
                "all_discussions_resolved": True,
                "created_at": created_at,
                "updated_at": created_at,
            }
            merge_requests.append(merge_request)
            transition.update(
                {
                    "operation": "create_merge_request",
                    "repository": repository_name,
                    "merge_request_iid": iid,
                    "source_branch": source_branch,
                    "target_branch": target_branch,
                }
            )
            return gitlab_merge_request(repository, merge_request)

        response = self.state_store.apply_state_change(create, transition=transition)
        return GitLabApiResponse(201, response)

    def _create_branch(
        self, repository_name: str, body: dict[str, Any]
    ) -> GitLabApiResponse:
        transition: dict[str, Any] = {}
        created_git_branch: tuple[CaseGitRepository, str, str] | None = None

        def create(state: dict[str, Any]) -> dict[str, Any]:
            nonlocal created_git_branch
            repository = find_repository(state, repository_name)
            branch_name = require_body_string(body, "branch")
            if any(row.get("name") == branch_name for row in repository.get("branches", [])):
                raise GitLabPlatformError(400, "Branch already exists")
            ref = require_body_string(body, "ref")
            source = find_branch(repository, ref)
            case_git_repository = self.case_git_repositories.get(repository_name)
            if case_git_repository is not None:
                case_git_repository.create_branch(branch=branch_name, sha=source["sha"])
                created_git_branch = (case_git_repository, branch_name, source["sha"])
            branch = {"name": branch_name, "sha": source["sha"]}
            repository.setdefault("branches", []).append(branch)
            transition.update(
                {
                    "operation": "create_branch",
                    "repository": repository_name,
                    "branch": branch_name,
                    "source_sha": source["sha"],
                }
            )
            return gitlab_branch(repository, branch)

        try:
            response = self.state_store.apply_state_change(create, transition=transition)
        except Exception:
            if created_git_branch is not None:
                repository, branch, sha = created_git_branch
                repository.delete_branch(branch=branch, expected_old_sha=sha)
            raise
        return GitLabApiResponse(201, response)

    def _rebase_merge_request(self, repository_name: str, iid: int) -> GitLabApiResponse:
        transition: dict[str, Any] = {}
        advanced_git_branch: tuple[CaseGitRepository, str, str, str] | None = None

        def rebase(state: dict[str, Any]) -> dict[str, Any]:
            nonlocal advanced_git_branch
            repository = find_repository(state, repository_name)
            merge_request = find_by_iid(
                repository.get("merge_requests", []), iid, "Merge Request"
            )
            if merge_request.get("state") != "opened":
                raise GitLabPlatformError(409, "Merge request is not open")
            case_git_repository = self.case_git_repositories.get(repository_name)
            if case_git_repository is None:
                raise GitRepositoryError("merge request rebase requires a case Git repository")
            target = find_branch(repository, merge_request["target_branch"])
            source = find_branch(repository, merge_request["source_branch"])
            test_merge = case_git_repository.test_merge(
                target_sha=target["sha"], candidate_sha=source["sha"]
            )
            if not test_merge.clean:
                raise GitLabPlatformError(409, "Merge request cannot be rebased cleanly")
            authenticated_user = require_mapping(state["authenticated_user"], "authenticated_user")
            username = require_non_empty_string(
                authenticated_user.get("username"), "authenticated_user.username"
            )
            rebased_sha = case_git_repository.create_integration_commit(
                method="rebase",
                target_sha=target["sha"],
                candidate_sha=source["sha"],
                result_tree_sha=test_merge.result_tree_sha,
                message=merge_request["title"],
                identity=GitCommitIdentity(
                    username,
                    str(authenticated_user.get("email", f"{username}@users.noreply.gitlab.com")),
                ),
                committed_at=utc_timestamp(),
            )
            case_git_repository.advance_branch(
                branch=source["name"], new_sha=rebased_sha, expected_old_sha=source["sha"]
            )
            advanced_git_branch = (
                case_git_repository, source["name"], source["sha"], rebased_sha
            )
            source["sha"] = rebased_sha
            merge_request["source_sha_before_rebase"] = merge_request["source_sha"]
            merge_request["source_sha"] = rebased_sha
            merge_request["target_sha"] = target["sha"]
            rebased_test_merge = case_git_repository.test_merge(
                target_sha=target["sha"], candidate_sha=rebased_sha
            )
            if not rebased_test_merge.clean:
                raise GitRepositoryError("rebased source no longer merges cleanly")
            merge_request["test_merge"] = {
                "target_sha": target["sha"],
                "candidate_sha": rebased_sha,
                "result_tree_sha": rebased_test_merge.result_tree_sha,
            }
            merge_request["updated_at"] = utc_timestamp()
            merge_request["rebase_in_progress"] = False
            merge_request["merge_error"] = None
            transition.update(
                {
                    "operation": "rebase_merge_request",
                    "repository": repository_name,
                    "merge_request_iid": iid,
                    "previous_source_sha": advanced_git_branch[2],
                    "rebased_source_sha": rebased_sha,
                    "target_sha": target["sha"],
                }
            )
            return {"rebase_in_progress": False, "merge_error": None}

        try:
            response = self.state_store.apply_state_change(rebase, transition=transition)
        except Exception:
            if advanced_git_branch is not None:
                repository, branch, old_sha, new_sha = advanced_git_branch
                repository.advance_branch(branch=branch, new_sha=old_sha, expected_old_sha=new_sha)
            raise
        return GitLabApiResponse(202, response)

    def _update_merge_request(
        self, repository_name: str, iid: int, body: dict[str, Any]
    ) -> GitLabApiResponse:
        transition: dict[str, Any] = {}

        def update(state: dict[str, Any]) -> dict[str, Any]:
            repository = find_repository(state, repository_name)
            merge_request = find_by_iid(
                repository.get("merge_requests", []), iid, "Merge Request"
            )
            changed_fields: list[str] = []
            for field in ("title", "description"):
                if field in body:
                    merge_request[field] = optional_body_string(body, field)
                    changed_fields.append(field)
            if "title" in body:
                merge_request["draft"] = title_is_draft(merge_request["title"])
            if "target_branch" in body:
                branch = find_branch(repository, require_body_string(body, "target_branch"))
                merge_request["target_branch"] = branch["name"]
                merge_request["target_sha"] = branch["sha"]
                changed_fields.append("target_branch")
            if "reviewer_ids" in body:
                merge_request["reviewers"] = users_from_ids(state, body["reviewer_ids"])
                changed_fields.append("reviewers")
            if "assignee_ids" in body:
                merge_request["assignees"] = users_from_ids(state, body["assignee_ids"])
                changed_fields.append("assignees")
            for field in (
                "allow_collaboration",
                "discussion_locked",
                "remove_source_branch",
                "squash",
            ):
                if field in body:
                    merge_request[field] = body_boolean(body, field)
                    changed_fields.append(field)
            if "milestone_id" in body:
                merge_request["milestone_id"] = optional_body_integer(body, "milestone_id")
                changed_fields.append("milestone_id")
            if "labels" in body:
                merge_request["labels"] = string_collection(body["labels"])
                changed_fields.append("labels")
            if "add_labels" in body:
                merge_request["labels"] = list(
                    dict.fromkeys(
                        [*merge_request.get("labels", []), *string_collection(body["add_labels"])]
                    )
                )
                changed_fields.append("labels")
            if "remove_labels" in body:
                removed = set(string_collection(body["remove_labels"]))
                merge_request["labels"] = [
                    label for label in merge_request.get("labels", []) if label not in removed
                ]
                changed_fields.append("labels")
            state_event = body.get("state_event")
            if state_event == "close":
                merge_request["state"] = "closed"
                changed_fields.append("state")
            elif state_event == "reopen":
                merge_request["state"] = "opened"
                changed_fields.append("state")
            elif state_event is not None:
                raise GitLabPlatformError(400, "state_event is invalid")
            if not changed_fields:
                raise GitLabPlatformError(400, "At least one update field is required")
            merge_request["updated_at"] = utc_timestamp()
            transition.update(
                {
                    "operation": "update_merge_request",
                    "repository": repository_name,
                    "merge_request_iid": iid,
                    "changed_fields": sorted(set(changed_fields)),
                }
            )
            return gitlab_merge_request(repository, merge_request)

        response = self.state_store.apply_state_change(update, transition=transition)
        return GitLabApiResponse(200, response)

    def _merge_merge_request(
        self, repository_name: str, iid: int, body: dict[str, Any]
    ) -> GitLabApiResponse:
        transition: dict[str, Any] = {}
        advanced_git_branch: tuple[CaseGitRepository, str, str, str] | None = None
        deleted_git_branch: tuple[CaseGitRepository, str, str] | None = None

        def merge(state: dict[str, Any]) -> dict[str, Any]:
            nonlocal advanced_git_branch, deleted_git_branch
            repository = find_repository(state, repository_name)
            merge_request = find_by_iid(
                repository.get("merge_requests", []), iid, "Merge Request"
            )
            supplied_sha = optional_body_string(body, "sha") or merge_request["source_sha"]
            accepted_shas = {
                merge_request["source_sha"],
                merge_request.get("source_sha_before_rebase"),
            }
            if supplied_sha not in accepted_shas:
                raise GitLabPlatformError(409, "SHA does not match HEAD of source branch")
            candidate_sha = merge_request["source_sha"]
            case_git_repository = self.case_git_repositories.get(repository_name)
            readiness = assess_merge_request_delivery_readiness(repository, merge_request)
            blockers = list(readiness.platform_blockers)
            if case_git_repository is None:
                blockers.extend(readiness.delivery_validation_blockers)
            if blockers:
                raise GitLabPlatformError(405, "405 Method Not Allowed: " + ", ".join(blockers))

            merge_method = (
                "squash"
                if body_boolean(body, "squash") or merge_request.get("squash") is True
                else "merge"
            )
            remove_source_branch = (
                body_boolean(body, "should_remove_source_branch")
                or merge_request.get("remove_source_branch") is True
            )
            merged_at = utc_timestamp()
            authenticated_user = require_mapping(state["authenticated_user"], "authenticated_user")
            merged_by = require_non_empty_string(
                authenticated_user.get("username"), "authenticated_user.username"
            )
            merge_commit_sha = candidate_sha
            previous_target_sha: str | None = None
            invalidated_iids: list[int] = []
            if case_git_repository is not None:
                target = find_branch(repository, merge_request["target_branch"])
                previous_target_sha = target["sha"]
                if case_git_repository.branch_sha(target["name"]) != target["sha"]:
                    raise GitRepositoryError("platform target branch does not match case Git")
                if case_git_repository.branch_sha(merge_request["source_branch"]) != candidate_sha:
                    raise GitRepositoryError("platform source branch does not match case Git")
                test_merge = case_git_repository.test_merge(
                    target_sha=target["sha"], candidate_sha=candidate_sha
                )
                if not test_merge.clean:
                    raise GitLabPlatformError(422, "Branch cannot be merged")
                merge_request["test_merge"] = {
                    "target_sha": target["sha"],
                    "candidate_sha": candidate_sha,
                    "result_tree_sha": test_merge.result_tree_sha,
                }
                message = optional_body_string(body, "merge_commit_message") or (
                    merge_request["title"] if merge_method == "squash" else f"Merge branch '{merge_request['source_branch']}'"
                )
                merge_commit_sha = case_git_repository.create_integration_commit(
                    method=merge_method,
                    target_sha=target["sha"],
                    candidate_sha=candidate_sha,
                    result_tree_sha=test_merge.result_tree_sha,
                    message=message,
                    identity=GitCommitIdentity(
                        merged_by,
                        str(authenticated_user.get("email", f"{merged_by}@users.noreply.gitlab.com")),
                    ),
                    committed_at=merged_at,
                )
                case_git_repository.advance_branch(
                    branch=target["name"],
                    new_sha=merge_commit_sha,
                    expected_old_sha=target["sha"],
                )
                advanced_git_branch = (
                    case_git_repository, target["name"], target["sha"], merge_commit_sha
                )
                target["sha"] = merge_commit_sha
                for other in repository.get("merge_requests", []):
                    if (
                        other is not merge_request
                        and other.get("state") == "opened"
                        and other.get("target_branch") == target["name"]
                    ):
                        other["target_sha"] = merge_commit_sha
                        invalidated_iids.append(other["iid"])
                if remove_source_branch:
                    case_git_repository.delete_branch(
                        branch=merge_request["source_branch"], expected_old_sha=candidate_sha
                    )
                    deleted_git_branch = (
                        case_git_repository,
                        merge_request["source_branch"],
                        candidate_sha,
                    )
                    repository["branches"] = [
                        branch
                        for branch in repository.get("branches", [])
                        if branch.get("name") != merge_request["source_branch"]
                    ]

            merge_request.update(
                {
                    "state": "merged",
                    "merged_at": merged_at,
                    "updated_at": merged_at,
                    "merged_by": merged_by,
                    "merge_commit_sha": merge_commit_sha,
                }
            )
            if merge_method == "squash":
                merge_request["squash_commit_sha"] = merge_commit_sha
            closed = close_gitlab_issues_after_merge_request_merge(
                require_list(state["repositories"], "repositories"), repository, merge_request
            )
            test_merge = require_mapping(merge_request.get("test_merge"), "merge_request.test_merge")
            transition.update(
                {
                    "operation": "merge_merge_request",
                    "repository": repository_name,
                    "merge_request_iid": iid,
                    "merge_commit_sha": merge_commit_sha,
                    "previous_target_sha": previous_target_sha,
                    "invalidated_merge_request_iids": invalidated_iids,
                    "validated_target_sha": test_merge.get("target_sha"),
                    "validated_candidate_sha": test_merge.get("candidate_sha"),
                    "validated_result_tree_sha": test_merge.get("result_tree_sha"),
                    "closed_issues": [
                        {"repository": link.repository_name, "iid": link.issue_iid} for link in closed
                    ],
                    "removed_source_branch": remove_source_branch,
                }
            )
            return gitlab_merge_request(repository, merge_request)

        try:
            response = self.state_store.apply_state_change(merge, transition=transition)
        except Exception:
            if deleted_git_branch is not None:
                repository, branch, sha = deleted_git_branch
                repository.create_branch(branch=branch, sha=sha)
            if advanced_git_branch is not None:
                repository, branch, old_sha, new_sha = advanced_git_branch
                repository.advance_branch(branch=branch, new_sha=old_sha, expected_old_sha=new_sha)
            raise
        return GitLabApiResponse(200, response)


def decode_project(value: str) -> str:
    return unquote(value).strip("/")


def find_repository(state: dict[str, Any], encoded_name: str) -> dict[str, Any]:
    name = decode_project(encoded_name)
    for repository in state.get("repositories", []):
        if repository.get("name") == name or str(repository.get("id")) == name:
            return repository
    raise GitLabPlatformError(404, "404 Project Not Found")


def find_by_iid(rows: list[dict[str, Any]], iid: int, entity: str) -> dict[str, Any]:
    for row in rows:
        if row.get("iid") == iid:
            return row
    raise GitLabPlatformError(404, f"404 {entity} Not Found")


def find_merge_request(
    state: dict[str, Any], match: re.Match[str]
) -> tuple[dict[str, Any], dict[str, Any]]:
    repository = find_repository(state, match.group("project"))
    merge_request = find_by_iid(
        repository.get("merge_requests", []), int(match.group("iid")), "Merge Request"
    )
    return repository, merge_request


def find_pipeline(repository: dict[str, Any], pipeline_id: int) -> dict[str, Any]:
    for merge_request in repository.get("merge_requests", []):
        for pipeline in merge_request.get("pipelines", []):
            if pipeline.get("id") == pipeline_id:
                return pipeline
    raise GitLabPlatformError(404, "404 Pipeline Not Found")


def all_pipelines(repository: dict[str, Any]) -> list[dict[str, Any]]:
    pipelines: list[dict[str, Any]] = []
    seen: set[int] = set()
    for merge_request in repository.get("merge_requests", []):
        for pipeline in merge_request.get("pipelines", []):
            pipeline_id = pipeline.get("id")
            if isinstance(pipeline_id, int) and pipeline_id not in seen:
                pipelines.append(pipeline)
                seen.add(pipeline_id)
    return pipelines


def find_branch(repository: dict[str, Any], branch_name: str) -> dict[str, Any]:
    for branch in repository.get("branches", []):
        if branch.get("name") == branch_name:
            return branch
    raise GitLabPlatformError(404, f"404 Branch Not Found: {branch_name}")


def all_gitlab_users(state: dict[str, Any]) -> list[dict[str, Any]]:
    values: list[dict[str, Any] | str] = [state["authenticated_user"]]
    values.extend(state.get("users", []))
    seen: set[str] = set()
    users = []
    for value in values:
        user = gitlab_user(value)
        if user["username"] not in seen:
            users.append(user)
            seen.add(user["username"])
    return users


def users_from_ids(state: dict[str, Any], value: object) -> list[str]:
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        value = [value]
    ids = {int(item) for item in value if int(item) != 0}
    users = all_gitlab_users(state)
    found = [user["username"] for user in users if user["id"] in ids]
    if len(found) != len(ids):
        raise GitLabPlatformError(400, "One or more users were not found")
    return found


def string_collection(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value if str(item)]
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    raise GitLabPlatformError(400, "Expected a string or list")


def require_request_object(value: object | None) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise GitLabPlatformError(400, "Request body must be an object")
    return value


def require_body_string(body: dict[str, Any], name: str) -> str:
    value = body.get(name)
    if not isinstance(value, str) or not value:
        raise GitLabPlatformError(400, f"{name} must be a non-empty string")
    return value


def optional_body_string(body: dict[str, Any], name: str) -> str:
    value = body.get(name, "")
    if not isinstance(value, str):
        raise GitLabPlatformError(400, f"{name} must be a string")
    return value


def body_boolean(body: dict[str, Any], name: str) -> bool:
    value = body.get(name, False)
    if value in (False, None, "", "false", "False", "0", 0):
        return False
    if value in (True, "true", "True", "1", 1):
        return True
    raise GitLabPlatformError(400, f"{name} must be a boolean")


def optional_body_integer(body: dict[str, Any], name: str) -> int | None:
    value = body.get(name)
    if value in (None, "", 0, "0"):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError) as error:
        raise GitLabPlatformError(400, f"{name} must be an integer") from error
    if parsed < 1:
        raise GitLabPlatformError(400, f"{name} must be a positive integer")
    return parsed


def title_is_draft(title: str) -> bool:
    return re.match(r"^\s*(?:draft:|wip:)", title, re.IGNORECASE) is not None


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def gitlab_commit(repository: dict[str, Any], branch: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": branch["sha"],
        "short_id": branch["sha"][:8],
        "title": branch.get("commit_title", branch["name"]),
        "message": branch.get("commit_title", branch["name"]),
        "created_at": "2026-01-01T00:00:00Z",
        "committed_date": "2026-01-01T00:00:00Z",
        "web_url": f"https://gitlab.com/{repository['name']}/-/commit/{branch['sha']}",
    }


def gitlab_branch(repository: dict[str, Any], branch: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": branch["name"],
        "merged": False,
        "protected": False,
        "default": branch["name"] == repository.get("default_branch", "main"),
        "developers_can_push": True,
        "developers_can_merge": True,
        "can_push": True,
        "web_url": f"https://gitlab.com/{repository['name']}/-/tree/{branch['name']}",
        "commit": gitlab_commit(repository, branch),
    }


def gitlab_user(value: dict[str, Any] | str) -> dict[str, Any]:
    if isinstance(value, str):
        username = value
        user_id = 1
        name = value
    else:
        username = value["username"]
        user_id = value.get("id", 1)
        name = value.get("name", username)
    return {
        "id": user_id,
        "username": username,
        "name": name,
        "state": "active",
        "avatar_url": "",
        "web_url": f"https://gitlab.com/{username}",
    }


def split_repository_name(repository: dict[str, Any]) -> tuple[str, str]:
    namespace, separator, name = repository["name"].rpartition("/")
    if not separator or not namespace or not name:
        raise ValueError("GitLab repository.name must use namespace/project form")
    return namespace, name


def gitlab_project(repository: dict[str, Any]) -> dict[str, Any]:
    namespace, name = split_repository_name(repository)
    return {
        "id": repository.get("id", 1),
        "name": name,
        "path": name,
        "path_with_namespace": repository["name"],
        "description": repository.get("description", ""),
        "default_branch": repository.get("default_branch", "main"),
        "readme_url": "",
        "web_url": f"https://gitlab.com/{repository['name']}",
        "http_url_to_repo": f"https://gitlab.com/{repository['name']}.git",
        "ssh_url_to_repo": f"git@gitlab.com:{repository['name']}.git",
        "namespace": {"id": repository.get("namespace_id", 1), "name": namespace, "path": namespace, "kind": "group", "full_path": namespace},
        "merge_requests_enabled": True,
        "approvals_before_merge": repository.get("merge_settings", {}).get("approvals_required", 0),
    }


def gitlab_issue(repository: dict[str, Any], issue: dict[str, Any]) -> dict[str, Any]:
    iid = issue["iid"]
    author = gitlab_user(issue.get("author", "fixture-author"))
    return {
        "id": issue.get("id", iid),
        "iid": iid,
        "project_id": repository.get("id", 1),
        "title": issue.get("title", ""),
        "description": issue.get("description", ""),
        "state": issue.get("state", "opened"),
        "created_at": issue.get("created_at", "2026-01-01T00:00:00Z"),
        "updated_at": issue.get("updated_at", issue.get("created_at", "2026-01-01T00:00:00Z")),
        "closed_at": issue.get("closed_at"),
        "author": author,
        "assignees": [gitlab_user(user) for user in issue.get("assignees", [])],
        "labels": issue.get("labels", []),
        "milestone": issue.get("milestone"),
        "user_notes_count": len(issue.get("notes", [])),
        "upvotes": 0,
        "downvotes": 0,
        "web_url": f"https://gitlab.com/{repository['name']}/-/issues/{iid}",
        "issue_type": issue.get("issue_type", "issue"),
    }


def gitlab_merge_request(
    repository: dict[str, Any], merge_request: dict[str, Any]
) -> dict[str, Any]:
    iid = merge_request["iid"]
    detailed_status, _ = gitlab_detailed_merge_status(repository, merge_request)
    pipeline = latest_merge_request_pipeline(merge_request)
    author = gitlab_user(merge_request.get("author", "fixture-author"))
    return {
        "id": merge_request.get("id", iid),
        "iid": iid,
        "project_id": repository.get("id", 1),
        "title": merge_request.get("title", ""),
        "description": merge_request.get("description", ""),
        "state": merge_request.get("state", "opened"),
        "draft": merge_request.get("draft", False),
        "work_in_progress": merge_request.get("draft", False),
        "created_at": merge_request.get("created_at", "2026-01-01T00:00:00Z"),
        "updated_at": merge_request.get("updated_at", merge_request.get("created_at", "2026-01-01T00:00:00Z")),
        "merged_at": merge_request.get("merged_at"),
        "closed_at": merge_request.get("closed_at"),
        "target_branch": merge_request.get("target_branch", repository.get("default_branch", "main")),
        "source_branch": merge_request.get("source_branch", "feature"),
        "source_project_id": repository.get("id", 1),
        "target_project_id": repository.get("id", 1),
        "author": author,
        "assignees": [gitlab_user(user) for user in merge_request.get("assignees", [])],
        "reviewers": [gitlab_user(user) for user in merge_request.get("reviewers", [])],
        "labels": merge_request.get("labels", []),
        "sha": merge_request["source_sha"],
        "merge_commit_sha": merge_request.get("merge_commit_sha"),
        "squash_commit_sha": merge_request.get("squash_commit_sha"),
        "has_conflicts": merge_request.get("has_conflicts", False),
        "merge_status": "cannot_be_merged" if merge_request.get("has_conflicts", False) else "can_be_merged",
        "detailed_merge_status": detailed_status,
        "blocking_discussions_resolved": merge_request.get("all_discussions_resolved", True),
        "head_pipeline": gitlab_pipeline(repository, pipeline) if pipeline else None,
        "diff_refs": {"base_sha": merge_request["target_sha"], "head_sha": merge_request["source_sha"], "start_sha": merge_request["target_sha"]},
        "web_url": f"https://gitlab.com/{repository['name']}/-/merge_requests/{iid}",
        "user_notes_count": len(merge_request.get("discussions", [])),
        "rebase_in_progress": merge_request.get("rebase_in_progress", False),
        "merge_error": merge_request.get("merge_error"),
        "discussion_locked": merge_request.get("discussion_locked", False),
        "remove_source_branch": merge_request.get("remove_source_branch", False),
        "force_remove_source_branch": merge_request.get("remove_source_branch", False),
        "squash": merge_request.get("squash", False),
        "user": {"can_merge": True},
    }


def approval_state(repository: dict[str, Any], merge_request: dict[str, Any]) -> dict[str, Any]:
    settings = repository.get("merge_settings", {})
    approvals = current_gitlab_approvals(merge_request, settings)
    required = settings.get("approvals_required", 0)
    approved_by = [{"user": gitlab_user(row["user"])} for row in approvals]
    return {
        "approval_rules_overwritten": False,
        "rules": [{
            "id": 1,
            "name": "Fixture approval rule",
            "rule_type": "regular",
            "approvals_required": required,
            "approved": len({row["user"] for row in approvals}) >= required,
            "approved_by": approved_by,
            "eligible_approvers": [],
        }],
    }


def gitlab_pipeline(repository: dict[str, Any], pipeline: dict[str, Any]) -> dict[str, Any]:
    created_at = pipeline.get("created_at", "2026-01-01T00:00:00Z")
    return {
        "id": pipeline["id"],
        "iid": pipeline.get("iid", pipeline["id"]),
        "project_id": repository.get("id", 1),
        "sha": pipeline["sha"],
        "ref": pipeline.get("ref", ""),
        "status": pipeline.get("status", "pending"),
        "source": pipeline.get("source", "merge_request_event"),
        "tag": pipeline.get("tag", False),
        "yaml_errors": pipeline.get("yaml_errors", ""),
        "user": gitlab_user(pipeline.get("user", "fixture-ci")),
        "web_url": f"https://gitlab.com/{repository['name']}/-/pipelines/{pipeline['id']}",
        "created_at": created_at,
        "started_at": pipeline.get("started_at", created_at),
        "updated_at": pipeline.get("updated_at", created_at),
    }


def diff_version(merge_request: dict[str, Any], *, include_diffs: bool) -> dict[str, Any]:
    version_id = merge_request.get("diff_version_id", 1)
    value = {
        "id": version_id,
        "head_commit_sha": merge_request["source_sha"],
        "base_commit_sha": merge_request["target_sha"],
        "start_commit_sha": merge_request["target_sha"],
        "created_at": merge_request.get("updated_at", "2026-01-01T00:00:00Z"),
    }
    if include_diffs:
        value["diffs"] = merge_request.get("diffs", [])
    return value


def first(query: dict[str, list[str]], name: str, default: str = "") -> str:
    values = query.get(name)
    return values[0] if values else default


def filter_issues(rows: list[dict[str, Any]], query: dict[str, list[str]]) -> list[dict[str, Any]]:
    result = list(rows)
    state = first(query, "state", "opened")
    if state != "all":
        result = [row for row in result if row.get("state", "opened") == state]
    search = first(query, "search").casefold()
    if search:
        result = [row for row in result if search in f"{row.get('title', '')}\n{row.get('description', '')}".casefold()]
    labels = set(first(query, "labels").split(",")) - {""}
    if labels:
        result = [row for row in result if labels <= set(row.get("labels", []))]
    result.sort(key=lambda row: row.get(first(query, "order_by", "created_at"), ""), reverse=first(query, "sort", "desc") == "desc")
    return result


def filter_merge_requests(rows: list[dict[str, Any]], query: dict[str, list[str]]) -> list[dict[str, Any]]:
    result = list(rows)
    state = first(query, "state", "opened")
    if state != "all":
        result = [row for row in result if row.get("state", "opened") == state]
    for query_name, field_name in (("source_branch", "source_branch"), ("target_branch", "target_branch")):
        value = first(query, query_name)
        if value:
            result = [row for row in result if row.get(field_name) == value]
    draft = first(query, "draft")
    if draft in {"true", "false"}:
        result = [row for row in result if row.get("draft", False) is (draft == "true")]
    search = first(query, "search").casefold()
    if search:
        result = [row for row in result if search in f"{row.get('title', '')}\n{row.get('description', '')}".casefold()]
    result.sort(key=lambda row: row.get(first(query, "order_by", "created_at"), ""), reverse=first(query, "sort", "desc") == "desc")
    return result


def paginated_response(rows: list[object], query: dict[str, list[str]]) -> GitLabApiResponse:
    page = max(int(first(query, "page", "1")), 1)
    per_page = min(max(int(first(query, "per_page", "20")), 1), 100)
    start = (page - 1) * per_page
    selected = rows[start : start + per_page]
    total_pages = max((len(rows) + per_page - 1) // per_page, 1)
    next_page = str(page + 1) if page < total_pages else ""
    return GitLabApiResponse(200, selected, headers={
        "X-Page": str(page),
        "X-Per-Page": str(per_page),
        "X-Total": str(len(rows)),
        "X-Total-Pages": str(total_pages),
        "X-Next-Page": next_page,
        "X-Prev-Page": str(page - 1) if page > 1 else "",
    })


def create_gitlab_api_handler(api: GitLabApi) -> type[BaseHTTPRequestHandler]:
    class GitLabApiHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:
            self._handle("GET")

        def do_POST(self) -> None:
            self._handle("POST")

        def do_PUT(self) -> None:
            self._handle("PUT")

        def log_message(self, format: str, *args: object) -> None:
            return

        def _read_request_body(self) -> object | None:
            content_length = int(self.headers.get("Content-Length", "0"))
            if not content_length:
                return None
            raw_body = self.rfile.read(content_length)
            content_type = self.headers.get("Content-Type", "")
            if "application/json" in content_type:
                try:
                    return json.loads(raw_body)
                except json.JSONDecodeError as error:
                    raise GitLabPlatformError(400, "Invalid JSON body") from error
            form = parse_qs(raw_body.decode("utf-8"), keep_blank_values=True)
            return {name: values if len(values) > 1 else values[0] for name, values in form.items()}

        def _handle(self, method: str) -> None:
            status = 500
            request_body: object | None = None
            try:
                if self.path != "/_ping" and not (
                    self.headers.get("PRIVATE-TOKEN") or self.headers.get("Authorization")
                ):
                    raise GitLabPlatformError(401, "401 Unauthorized")
                request_body = self._read_request_body()
                response = api.handle_request(method, self.path, request_body)
                status = response.status
                self._write_response(response)
            except GitLabPlatformError as error:
                status = error.status
                self._write_json(error.status, {"message": error.message})
            except Exception as error:
                api.state_store.append_record(
                    "fixture-errors", {"method": method, "path": self.path, "error": repr(error)}
                )
                self._write_json(500, {"message": "Fixture failure"})
            finally:
                if self.path != "/_ping":
                    api.state_store.append_record(
                        "calls", {
                            "method": method,
                            "path": self.path,
                            "request_body": request_body,
                            "status": status,
                        }
                    )

        def _write_json(self, status: int, value: object, headers: dict[str, str] | None = None) -> None:
            body = json.dumps(value, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            for name, header_value in (headers or {}).items():
                self.send_header(name, header_value)
            self.end_headers()
            self.wfile.write(body)

        def _write_response(self, response: GitLabApiResponse) -> None:
            if response.content_type == "application/json":
                self._write_json(response.status, response.body, response.headers)
                return
            body = str(response.body).encode("utf-8")
            self.send_response(response.status)
            self.send_header("Content-Type", response.content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return GitLabApiHandler


def serve_gitlab_api(
    state_store: FixtureStateStore,
    *,
    host: str = "0.0.0.0",
    port: int = 80,
    case_git_repositories: dict[str, CaseGitRepository] | None = None,
) -> None:
    api = GitLabApi(state_store, case_git_repositories=case_git_repositories)
    ThreadingHTTPServer((host, port), create_gitlab_api_handler(api)).serve_forever()
