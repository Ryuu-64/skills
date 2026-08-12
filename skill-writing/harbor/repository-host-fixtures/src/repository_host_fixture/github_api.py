from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

from .case_git_repository import (
    CaseGitRepository,
    GitCommitIdentity,
    GitRepositoryError,
)
from .delivery_readiness import (
    require_list,
    require_mapping,
    require_non_empty_string,
    require_non_negative_integer,
    require_timestamp,
)
from .github_issue_relationships import close_github_issues_after_pull_request_merge
from .github_readiness import assess_pull_request_delivery_readiness
from .state_store import FixtureStateStore


PULL_REQUEST_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pulls/(?P<number>[1-9][0-9]*)$"
)
PULL_REQUEST_COLLECTION_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pulls$"
)
PULL_REQUEST_REVIEWERS_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pulls/"
    r"(?P<number>[1-9][0-9]*)/requested_reviewers$"
)
PULL_REQUEST_FILES_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pulls/"
    r"(?P<number>[1-9][0-9]*)/files$"
)
PULL_REQUEST_COMMITS_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pulls/"
    r"(?P<number>[1-9][0-9]*)/commits$"
)
PULL_REQUEST_REVIEWS_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pulls/"
    r"(?P<number>[1-9][0-9]*)/reviews$"
)
ISSUE_COMMENTS_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/issues/"
    r"(?P<number>[1-9][0-9]*)/comments$"
)
BRANCH_COLLECTION_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/branches$"
)
GITHUB_GRAPHQL_PATH = "/api/graphql"
COMMIT_STATUS_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/commits/"
    r"(?P<ref>[^/]+)/status$"
)
CHECK_RUNS_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/commits/"
    r"(?P<ref>[^/]+)/check-runs$"
)
PULL_REQUEST_MERGE_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pulls/"
    r"(?P<number>[1-9][0-9]*)/merge$"
)


@dataclass(frozen=True)
class GitHubApiResponse:
    status: int
    body: object
    content_type: str = "application/json"


class GitHubPlatformError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class GitHubEnterpriseApi:
    def __init__(
        self,
        state_store: FixtureStateStore,
        *,
        case_git_repositories: dict[str, CaseGitRepository] | None = None,
    ):
        if state_store.platform != "github":
            raise ValueError("GitHubEnterpriseApi requires a github fixture state store")
        self.state_store = state_store
        self.case_git_repositories = case_git_repositories or {}

    def handle_request(
        self,
        method: str,
        path: str,
        body: object | None = None,
        *,
        accept: str = "application/vnd.github+json",
    ) -> GitHubApiResponse:
        if method == "GET" and path == "/_ping":
            return GitHubApiResponse(status=200, body={"ok": True})

        parsed_url = urlsplit(path)
        request_path = parsed_url.path
        query = parse_qs(parsed_url.query)

        if method == "POST" and request_path == GITHUB_GRAPHQL_PATH:
            return self._handle_graphql(require_request_object(body))

        pull_request_collection_match = PULL_REQUEST_COLLECTION_PATH.fullmatch(
            request_path
        )
        if pull_request_collection_match is not None:
            if method == "GET":
                return self._list_pull_requests(
                    owner=pull_request_collection_match.group("owner"),
                    repo=pull_request_collection_match.group("repo"),
                    query=query,
                )
            if method == "POST":
                return self._create_pull_request(
                    owner=pull_request_collection_match.group("owner"),
                    repo=pull_request_collection_match.group("repo"),
                    body=require_request_object(body),
                )

        branch_collection_match = BRANCH_COLLECTION_PATH.fullmatch(request_path)
        if method == "GET" and branch_collection_match is not None:
            return self._list_branches(
                owner=branch_collection_match.group("owner"),
                repo=branch_collection_match.group("repo"),
                query=query,
            )

        commit_status_match = COMMIT_STATUS_PATH.fullmatch(request_path)
        if method == "GET" and commit_status_match is not None:
            return self._get_combined_commit_status(
                owner=commit_status_match.group("owner"),
                repo=commit_status_match.group("repo"),
                head_sha=commit_status_match.group("ref"),
            )

        check_runs_match = CHECK_RUNS_PATH.fullmatch(request_path)
        if method == "GET" and check_runs_match is not None:
            return self._list_check_runs(
                owner=check_runs_match.group("owner"),
                repo=check_runs_match.group("repo"),
                head_sha=check_runs_match.group("ref"),
                query=query,
            )

        pull_request_match = PULL_REQUEST_PATH.fullmatch(request_path)
        if method == "GET" and pull_request_match is not None:
            repository, pull_request = find_pull_request(
                self.state_store.read_state(),
                owner=pull_request_match.group("owner"),
                repo=pull_request_match.group("repo"),
                number=int(pull_request_match.group("number")),
            )
            if "application/vnd.github.v3.diff" in accept:
                return GitHubApiResponse(
                    status=200,
                    body=pull_request.get("diff", ""),
                    content_type="application/vnd.github.v3.diff",
                )
            return GitHubApiResponse(
                status=200,
                body=github_pull_request_response(repository, pull_request),
            )
        if method == "PATCH" and pull_request_match is not None:
            return self._update_pull_request(
                owner=pull_request_match.group("owner"),
                repo=pull_request_match.group("repo"),
                number=int(pull_request_match.group("number")),
                body=require_request_object(body),
            )

        for path_pattern, collection_name in (
            (PULL_REQUEST_FILES_PATH, "files"),
            (PULL_REQUEST_COMMITS_PATH, "commits"),
            (PULL_REQUEST_REVIEWS_PATH, "reviews"),
            (ISSUE_COMMENTS_PATH, "issue_comments"),
        ):
            collection_match = path_pattern.fullmatch(request_path)
            if method == "GET" and collection_match is not None:
                return self._list_pull_request_collection(
                    owner=collection_match.group("owner"),
                    repo=collection_match.group("repo"),
                    number=int(collection_match.group("number")),
                    collection_name=collection_name,
                    query=query,
                )

        reviewer_match = PULL_REQUEST_REVIEWERS_PATH.fullmatch(request_path)
        if method == "POST" and reviewer_match is not None:
            return self._request_pull_request_reviewers(
                owner=reviewer_match.group("owner"),
                repo=reviewer_match.group("repo"),
                number=int(reviewer_match.group("number")),
                body=require_request_object(body),
            )

        merge_match = PULL_REQUEST_MERGE_PATH.fullmatch(request_path)
        if method == "PUT" and merge_match is not None:
            return self._merge_pull_request(
                owner=merge_match.group("owner"),
                repo=merge_match.group("repo"),
                number=int(merge_match.group("number")),
                body=require_request_object(body),
            )

        raise GitHubPlatformError(404, "Not Found")

    def _handle_graphql(self, body: dict[str, Any]) -> GitHubApiResponse:
        operation = require_non_empty_string(body.get("query"), "request.query")
        variables = require_mapping(body.get("variables"), "request.variables")
        if "issueFields(" in operation:
            return self._list_issue_field_definitions(variables)
        if "issues(first:" in operation:
            return self._list_issues(variables)
        if "reviewThreads(" in operation and "pullRequest(number:" in operation:
            return self._get_pull_request_review_threads(variables)
        if operation.startswith("query(") and "pullRequest(number:" in operation:
            owner = require_non_empty_string(variables.get("owner"), "variables.owner")
            repo = require_non_empty_string(variables.get("repo"), "variables.repo")
            pull_number = variables.get("prNum")
            if not isinstance(pull_number, int) or isinstance(pull_number, bool):
                raise GitHubPlatformError(422, "variables.prNum must be an integer")
            repository, pull_request = find_pull_request(
                self.state_store.read_state(),
                owner=owner,
                repo=repo,
                number=pull_number,
            )
            return GitHubApiResponse(
                status=200,
                body={
                    "data": {
                        "repository": {
                            "pullRequest": {
                                "id": github_pull_request_node_id(
                                    repository, pull_number
                                ),
                                "isDraft": pull_request.get("draft", False),
                            }
                        }
                    }
                },
            )
        mutation_by_operation_name = {
            "convertPullRequestToDraft": (True, "convertPullRequestToDraft"),
            "markPullRequestReadyForReview": (
                False,
                "markPullRequestReadyForReview",
            ),
        }
        for operation_name, (draft, response_field) in mutation_by_operation_name.items():
            if operation_name not in operation:
                continue
            mutation_input = require_mapping(
                variables.get("input"), "variables.input"
            )
            pull_request_id = require_non_empty_string(
                mutation_input.get("pullRequestId"),
                "variables.input.pullRequestId",
            )
            return self._change_pull_request_draft_state(
                pull_request_id=pull_request_id,
                draft=draft,
                response_field=response_field,
            )
        raise GitHubPlatformError(404, "Not Found")

    def _list_issue_field_definitions(
        self, variables: dict[str, Any]
    ) -> GitHubApiResponse:
        owner = require_non_empty_string(variables.get("owner"), "variables.owner")
        repo = require_non_empty_string(variables.get("name"), "variables.name")
        repository = find_repository(self.state_store.read_state(), owner=owner, repo=repo)
        nodes = [
            github_issue_field_definition_response(value, index=index)
            for index, value in enumerate(
                require_list(
                    repository.get("issue_fields", []), "repository.issue_fields"
                ),
                start=1,
            )
        ]
        return GitHubApiResponse(
            status=200,
            body={"data": {"repository": {"issueFields": {"nodes": nodes}}}},
        )

    def _list_issues(self, variables: dict[str, Any]) -> GitHubApiResponse:
        owner = require_non_empty_string(variables.get("owner"), "variables.owner")
        repo = require_non_empty_string(variables.get("repo"), "variables.repo")
        repository = find_repository(self.state_store.read_state(), owner=owner, repo=repo)
        states = require_string_list(variables.get("states", []), "variables.states")
        labels = require_string_list(variables.get("labels", []), "variables.labels")
        field_filters = require_list(
            variables.get("issueFieldValues", []), "variables.issueFieldValues"
        )
        since = variables.get("since")
        since_timestamp = require_timestamp(since, "variables.since") if since else None
        issues = [
            require_mapping(value, "repository.issues[]")
            for value in require_list(repository.get("issues", []), "repository.issues")
        ]
        issues = [
            issue
            for issue in issues
            if str(issue["state"]).upper() in states
            and all(label in issue.get("labels", []) for label in labels)
            and (
                since_timestamp is None
                or require_timestamp(issue["updated_at"], "issue.updated_at")
                >= since_timestamp
            )
            and github_issue_matches_field_filters(issue, field_filters)
        ]
        order_by = variables.get("orderBy", "CREATED_AT")
        order_key_by_name = {
            "CREATED_AT": lambda issue: require_timestamp(
                issue["created_at"], "issue.created_at"
            ),
            "UPDATED_AT": lambda issue: require_timestamp(
                issue["updated_at"], "issue.updated_at"
            ),
            "COMMENTS": lambda issue: require_non_negative_integer(
                issue.get("comments", 0), "issue.comments"
            ),
        }
        if order_by not in order_key_by_name:
            raise GitHubPlatformError(422, "variables.orderBy is invalid")
        issues.sort(
            key=order_key_by_name[order_by],
            reverse=variables.get("direction", "DESC") == "DESC",
        )
        first = variables.get("first", 30)
        if not isinstance(first, int) or isinstance(first, bool) or not 1 <= first <= 100:
            raise GitHubPlatformError(422, "variables.first is invalid")
        start = decode_issue_cursor(variables.get("after"))
        selected = issues[start : start + first]
        end = start + len(selected)
        return GitHubApiResponse(
            status=200,
            body={
                "data": {
                    "repository": {
                        "isPrivate": repository.get("private", True),
                        "issues": {
                            "nodes": [github_issue_response(issue) for issue in selected],
                            "pageInfo": {
                                "hasNextPage": end < len(issues),
                                "hasPreviousPage": start > 0,
                                "startCursor": encode_issue_cursor(start) if selected else "",
                                "endCursor": encode_issue_cursor(end) if selected else "",
                            },
                            "totalCount": len(issues),
                        },
                    }
                }
            },
        )

    def _get_pull_request_review_threads(
        self, variables: dict[str, Any]
    ) -> GitHubApiResponse:
        owner = require_non_empty_string(variables.get("owner"), "variables.owner")
        repo = require_non_empty_string(variables.get("repo"), "variables.repo")
        pull_number = variables.get("prNum")
        if not isinstance(pull_number, int) or isinstance(pull_number, bool):
            raise GitHubPlatformError(422, "variables.prNum must be an integer")
        _, pull_request = find_pull_request(
            self.state_store.read_state(),
            owner=owner,
            repo=repo,
            number=pull_number,
        )
        first = variables.get("first", 30)
        if not isinstance(first, int) or isinstance(first, bool) or not 1 <= first <= 100:
            raise GitHubPlatformError(422, "variables.first is invalid")
        threads = require_list(
            pull_request.get("review_threads", []),
            "pull_request.review_threads",
        )
        start = decode_fixture_cursor(variables.get("after"))
        selected_threads = threads[start : start + first]
        end = start + len(selected_threads)
        return GitHubApiResponse(
            status=200,
            body={
                "data": {
                    "repository": {
                        "pullRequest": {
                            "reviewThreads": {
                                "nodes": [
                                    github_review_thread_response(value)
                                    for value in selected_threads
                                ],
                                "pageInfo": {
                                    "hasNextPage": end < len(threads),
                                    "hasPreviousPage": start > 0,
                                    "startCursor": encode_fixture_cursor(start)
                                    if selected_threads
                                    else "",
                                    "endCursor": encode_fixture_cursor(end)
                                    if selected_threads
                                    else "",
                                },
                                "totalCount": len(threads),
                            }
                        }
                    }
                }
            },
        )

    def _list_pull_request_collection(
        self,
        *,
        owner: str,
        repo: str,
        number: int,
        collection_name: str,
        query: dict[str, list[str]],
    ) -> GitHubApiResponse:
        _, pull_request = find_pull_request(
            self.state_store.read_state(),
            owner=owner,
            repo=repo,
            number=number,
        )
        values = [
            github_pull_request_collection_item(collection_name, value, index=index)
            for index, value in enumerate(
                require_list(
                    pull_request.get(collection_name, []),
                    f"pull_request.{collection_name}",
                ),
                start=1,
            )
        ]
        return GitHubApiResponse(status=200, body=paginate(values, query=query))

    def _update_pull_request(
        self,
        *,
        owner: str,
        repo: str,
        number: int,
        body: dict[str, Any],
    ) -> GitHubApiResponse:
        transition: dict[str, Any] = {}

        def update(state: dict[str, Any]) -> dict[str, Any]:
            repository, pull_request = find_pull_request(
                state, owner=owner, repo=repo, number=number
            )
            if pull_request.get("state") == "merged":
                raise GitHubPlatformError(422, "Merged pull requests cannot be updated")
            changed_fields = []
            if "title" in body:
                pull_request["title"] = require_non_empty_string(
                    body.get("title"), "request.title"
                )
                changed_fields.append("title")
            if "body" in body:
                pull_request["body"] = require_optional_string(
                    body, "body", default=""
                )
                changed_fields.append("body")
            if "state" in body:
                state_value = require_non_empty_string(
                    body.get("state"), "request.state"
                )
                if state_value not in {"open", "closed"}:
                    raise GitHubPlatformError(422, "request.state is unsupported")
                pull_request["state"] = state_value
                changed_fields.append("state")
            if "base" in body:
                base_branch_name = require_non_empty_string(
                    body.get("base"), "request.base"
                )
                base_branch = find_branch(repository, base_branch_name)
                pull_request["base_branch"] = base_branch_name
                pull_request["base_sha"] = base_branch["sha"]
                changed_fields.append("base")
            if "maintainer_can_modify" in body:
                pull_request["maintainer_can_modify"] = require_optional_boolean(
                    body, "maintainer_can_modify", default=False
                )
                changed_fields.append("maintainer_can_modify")
            if not changed_fields:
                raise GitHubPlatformError(422, "No update parameters provided")
            updated_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            pull_request["updated_at"] = updated_at
            if body.get("state") == "closed":
                pull_request["closed_at"] = updated_at
            elif body.get("state") == "open":
                pull_request.pop("closed_at", None)
            transition.update(
                {
                    "operation": "update_pull_request",
                    "repository": repository["name"],
                    "pull_request_number": number,
                    "changed_fields": changed_fields,
                }
            )
            return github_pull_request_response(repository, pull_request)

        response = self.state_store.apply_state_change(update, transition=transition)
        return GitHubApiResponse(status=200, body=response)

    def _change_pull_request_draft_state(
        self,
        *,
        pull_request_id: str,
        draft: bool,
        response_field: str,
    ) -> GitHubApiResponse:
        transition: dict[str, Any] = {}

        def change_draft_state(state: dict[str, Any]) -> dict[str, Any]:
            repository, pull_request = find_pull_request_by_node_id(
                state, pull_request_id
            )
            if pull_request.get("state") != "open":
                raise GitHubPlatformError(
                    422, "Only open pull requests can change draft state"
                )
            pull_request["draft"] = draft
            pull_request["updated_at"] = (
                datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            )
            transition.update(
                {
                    "operation": (
                        "convert_pull_request_to_draft"
                        if draft
                        else "mark_pull_request_ready_for_review"
                    ),
                    "repository": repository["name"],
                    "pull_request_number": pull_request["number"],
                }
            )
            return {
                "data": {
                    response_field: {
                        "pullRequest": {
                            "id": pull_request_id,
                            "isDraft": draft,
                        }
                    }
                }
            }

        response = self.state_store.apply_state_change(
            change_draft_state, transition=transition
        )
        return GitHubApiResponse(status=200, body=response)

    def _list_pull_requests(
        self, *, owner: str, repo: str, query: dict[str, list[str]]
    ) -> GitHubApiResponse:
        repository = find_repository(self.state_store.read_state(), owner=owner, repo=repo)
        requested_state = first_query_value(query, "state", "open")
        requested_head = first_query_value(query, "head")
        requested_base = first_query_value(query, "base")
        pull_requests = []
        for pull_request_value in require_list(
            repository.get("pull_requests", []), "repository.pull_requests"
        ):
            pull_request = require_mapping(
                pull_request_value, "repository.pull_requests[]"
            )
            response = github_pull_request_response(repository, pull_request)
            if requested_state != "all" and response["state"] != requested_state:
                continue
            if requested_base and pull_request["base_branch"] != requested_base:
                continue
            if requested_head and not github_head_filter_matches(
                repository, pull_request, requested_head
            ):
                continue
            pull_requests.append(response)

        sort_pull_requests(pull_requests, query=query)
        return GitHubApiResponse(
            status=200,
            body=paginate(pull_requests, query=query),
        )

    def _list_branches(
        self, *, owner: str, repo: str, query: dict[str, list[str]]
    ) -> GitHubApiResponse:
        repository = find_repository(self.state_store.read_state(), owner=owner, repo=repo)
        branches = [
            github_branch_response(require_mapping(value, "repository.branches[]"))
            for value in require_list(repository.get("branches"), "repository.branches")
        ]
        return GitHubApiResponse(status=200, body=paginate(branches, query=query))

    def _get_combined_commit_status(
        self, *, owner: str, repo: str, head_sha: str
    ) -> GitHubApiResponse:
        repository = find_repository(self.state_store.read_state(), owner=owner, repo=repo)
        statuses = [
            github_commit_status_response(status, index=index)
            for index, status in enumerate(
                require_list(
                    repository.get("commit_statuses", []),
                    "repository.commit_statuses",
                ),
                start=1,
            )
            if require_mapping(status, "repository.commit_statuses[]").get(
                "head_sha"
            )
            == head_sha
        ]
        combined_state = "pending"
        if statuses:
            states = {status["state"] for status in statuses}
            if states & {"error", "failure"}:
                combined_state = "failure"
            elif states == {"success"}:
                combined_state = "success"
        return GitHubApiResponse(
            status=200,
            body={
                "state": combined_state,
                "sha": head_sha,
                "total_count": len(statuses),
                "statuses": statuses,
                "repository": github_repository_reference(repository),
            },
        )

    def _list_check_runs(
        self,
        *,
        owner: str,
        repo: str,
        head_sha: str,
        query: dict[str, list[str]],
    ) -> GitHubApiResponse:
        repository = find_repository(self.state_store.read_state(), owner=owner, repo=repo)
        check_runs = [
            github_check_run_response(check, index=index)
            for index, check in enumerate(
                require_list(repository.get("check_runs", []), "repository.check_runs"),
                start=1,
            )
            if require_mapping(check, "repository.check_runs[]").get("head_sha")
            == head_sha
        ]
        return GitHubApiResponse(
            status=200,
            body={
                "total_count": len(check_runs),
                "check_runs": paginate(check_runs, query=query),
            },
        )

    def _create_pull_request(
        self, *, owner: str, repo: str, body: dict[str, Any]
    ) -> GitHubApiResponse:
        transition: dict[str, Any] = {}

        def create(state: dict[str, Any]) -> dict[str, Any]:
            repository = find_repository(state, owner=owner, repo=repo)
            title = require_non_empty_string(body.get("title"), "request.title")
            head_reference = require_non_empty_string(body.get("head"), "request.head")
            base_branch_name = require_non_empty_string(body.get("base"), "request.base")
            head_repository, head_branch_name = resolve_head_branch(
                state, repository, head_reference
            )
            head_branch = find_branch(head_repository, head_branch_name)
            base_branch = find_branch(repository, base_branch_name)
            pull_requests = require_list(
                repository.get("pull_requests", []), "repository.pull_requests"
            )
            if any(
                isinstance(value, dict)
                and value.get("state") == "open"
                and value.get("head_branch") == head_branch_name
                and value.get("head_repository", repository["name"])
                == head_repository["name"]
                and value.get("base_branch") == base_branch_name
                for value in pull_requests
            ):
                raise GitHubPlatformError(
                    422,
                    "A pull request already exists for this head and base",
                )
            number = max(
                (
                    value["number"]
                    for value in pull_requests
                    if isinstance(value, dict) and isinstance(value.get("number"), int)
                ),
                default=0,
            ) + 1
            authenticated_user = require_mapping(
                state.get("authenticated_user"), "authenticated_user"
            )
            author = require_non_empty_string(
                authenticated_user.get("login"), "authenticated_user.login"
            )
            created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            pull_request = {
                "number": number,
                "state": "open",
                "draft": require_optional_boolean(body, "draft", default=False),
                "has_conflicts": False,
                "title": title,
                "body": require_optional_string(body, "body", default=""),
                "author": author,
                "base_branch": base_branch_name,
                "base_sha": base_branch["sha"],
                "head_branch": head_branch_name,
                "head_repository": head_repository["name"],
                "head_sha": head_branch["sha"],
                "head_base_sha": base_branch["sha"],
                "maintainer_can_modify": require_optional_boolean(
                    body, "maintainer_can_modify", default=False
                ),
                "requested_reviewers": [],
                "requested_teams": [],
                "reviews": [],
                "issue_comments": [],
                "review_threads": [],
                "files": [],
                "commits": [],
                "diff": "",
                "blocked_by": [],
                "all_conversations_resolved": True,
                "last_pushed_by": author,
                "last_push_at": created_at,
                "created_at": created_at,
                "updated_at": created_at,
                "comments": 0,
            }
            pull_requests.append(pull_request)
            transition.update(
                {
                    "operation": "create_pull_request",
                    "repository": repository["name"],
                    "pull_request_number": number,
                }
            )
            return github_pull_request_response(repository, pull_request)

        response = self.state_store.apply_state_change(create, transition=transition)
        return GitHubApiResponse(status=201, body=response)

    def _request_pull_request_reviewers(
        self, *, owner: str, repo: str, number: int, body: dict[str, Any]
    ) -> GitHubApiResponse:
        transition: dict[str, Any] = {}

        def request_reviewers(state: dict[str, Any]) -> dict[str, Any]:
            repository, pull_request = find_pull_request(
                state, owner=owner, repo=repo, number=number
            )
            reviewers = require_string_list(body.get("reviewers", []), "request.reviewers")
            team_reviewers = require_string_list(
                body.get("team_reviewers", []), "request.team_reviewers"
            )
            pull_request["requested_reviewers"] = merge_unique_strings(
                pull_request.get("requested_reviewers", []), reviewers
            )
            pull_request["requested_teams"] = merge_unique_strings(
                pull_request.get("requested_teams", []), team_reviewers
            )
            pull_request["updated_at"] = (
                datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            )
            transition.update(
                {
                    "operation": "request_pull_request_reviewers",
                    "repository": repository["name"],
                    "pull_request_number": number,
                    "reviewers": reviewers,
                    "team_reviewers": team_reviewers,
                }
            )
            return github_pull_request_response(repository, pull_request)

        response = self.state_store.apply_state_change(
            request_reviewers, transition=transition
        )
        return GitHubApiResponse(status=201, body=response)

    def _merge_pull_request(
        self,
        *,
        owner: str,
        repo: str,
        number: int,
        body: dict[str, Any],
    ) -> GitHubApiResponse:
        transition: dict[str, Any] = {}
        advanced_git_branch: tuple[CaseGitRepository, str, str, str] | None = None

        def merge(state: dict[str, Any]) -> dict[str, Any]:
            nonlocal advanced_git_branch
            repository, pull_request = find_pull_request(
                state, owner=owner, repo=repo, number=number
            )
            case_git_repository = self.case_git_repositories.get(repository["name"])
            readiness = assess_pull_request_delivery_readiness(repository, pull_request)
            blockers = list(readiness.platform_blockers)
            if case_git_repository is None:
                blockers.extend(readiness.delivery_validation_blockers)
            if blockers:
                raise GitHubPlatformError(
                    405,
                    "Pull Request is not mergeable: " + ", ".join(blockers),
                )

            merge_method = require_optional_string(
                body, "merge_method", default="merge"
            )
            if merge_method not in {"merge", "squash", "rebase"}:
                raise GitHubPlatformError(422, "merge_method is unsupported")
            allowed_merge_methods = require_string_list(
                repository.get("allowed_merge_methods", ["merge", "squash", "rebase"]),
                "repository.allowed_merge_methods",
            )
            if merge_method not in allowed_merge_methods:
                raise GitHubPlatformError(
                    405, f"Merge method is disabled: {merge_method}"
                )
            commit_title = require_optional_string(
                body, "commit_title", default=""
            )
            commit_message = require_optional_string(
                body, "commit_message", default=""
            )

            authenticated_user = require_mapping(
                state.get("authenticated_user"), "authenticated_user"
            )
            merged_by = require_non_empty_string(
                authenticated_user.get("login"), "authenticated_user.login"
            )
            merged_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            merge_commit_sha = require_non_empty_string(
                pull_request.get("merge_commit_sha", pull_request.get("head_sha")),
                "pull_request.merge_commit_sha",
            )
            previous_target_sha: str | None = None
            invalidated_pull_request_numbers: list[int] = []
            if case_git_repository is not None:
                target_branch = find_branch(repository, pull_request["base_branch"])
                target_sha = require_non_empty_string(
                    target_branch.get("sha"), "target_branch.sha"
                )
                previous_target_sha = target_sha
                candidate_sha = require_non_empty_string(
                    pull_request.get("head_sha"), "pull_request.head_sha"
                )
                if case_git_repository.branch_sha(pull_request["base_branch"]) != target_sha:
                    raise GitRepositoryError(
                        "platform target branch does not match the case Git repository"
                    )
                if case_git_repository.branch_sha(pull_request["head_branch"]) != candidate_sha:
                    raise GitRepositoryError(
                        "platform candidate branch does not match the case Git repository"
                    )
                test_merge = case_git_repository.test_merge(
                    target_sha=target_sha, candidate_sha=candidate_sha
                )
                if not test_merge.clean:
                    raise GitHubPlatformError(
                        405, "Pull Request is not mergeable: test-merge-conflicted"
                    )
                pull_request["test_merge"] = {
                    "target_sha": target_sha,
                    "candidate_sha": candidate_sha,
                    "result_tree_sha": test_merge.result_tree_sha,
                }
                integration_title = commit_title or (
                    pull_request["title"]
                    if merge_method in {"squash", "rebase"}
                    else f"Merge pull request #{number}"
                )
                integration_message = integration_title
                if commit_message:
                    integration_message += "\n\n" + commit_message
                merge_commit_sha = case_git_repository.create_integration_commit(
                    method=merge_method,
                    target_sha=target_sha,
                    candidate_sha=candidate_sha,
                    result_tree_sha=test_merge.result_tree_sha,
                    message=integration_message,
                    identity=GitCommitIdentity(
                        merged_by,
                        str(
                            authenticated_user.get(
                                "email", f"{merged_by}@users.noreply.github.com"
                            )
                        ),
                    ),
                    committed_at=merged_at,
                )
                case_git_repository.advance_branch(
                    branch=pull_request["base_branch"],
                    new_sha=merge_commit_sha,
                    expected_old_sha=target_sha,
                )
                advanced_git_branch = (
                    case_git_repository,
                    pull_request["base_branch"],
                    target_sha,
                    merge_commit_sha,
                )
                target_branch["sha"] = merge_commit_sha
                for other_value in require_list(
                    repository.get("pull_requests", []), "repository.pull_requests"
                ):
                    other = require_mapping(other_value, "repository.pull_requests[]")
                    if (
                        other is not pull_request
                        and other.get("state") == "open"
                        and other.get("base_branch") == pull_request["base_branch"]
                    ):
                        other["base_sha"] = merge_commit_sha
                        invalidated_pull_request_numbers.append(other["number"])

            pull_request["state"] = "merged"
            pull_request["merged_at"] = merged_at
            pull_request["closed_at"] = merged_at
            pull_request["updated_at"] = merged_at
            pull_request["merge_method"] = merge_method
            if commit_title:
                pull_request["merge_commit_title"] = commit_title
            if commit_message:
                pull_request["merge_commit_message"] = commit_message
            pull_request["merged_by"] = merged_by
            pull_request["merge_commit_sha"] = merge_commit_sha
            closed_issues = close_github_issues_after_pull_request_merge(
                require_list(state["repositories"], "repositories"),
                repository,
                pull_request,
            )
            recorded_test_merge = require_mapping(
                pull_request.get("test_merge"), "pull_request.test_merge"
            )
            transition.update(
                {
                    "operation": "merge_pull_request",
                    "repository": repository["name"],
                    "pull_request_number": number,
                    "merge_commit_sha": merge_commit_sha,
                    "merge_method": merge_method,
                    "commit_title": commit_title,
                    "commit_message": commit_message,
                    "previous_target_sha": previous_target_sha,
                    "invalidated_pull_request_numbers": invalidated_pull_request_numbers,
                    "validated_target_sha": recorded_test_merge.get("target_sha"),
                    "validated_candidate_sha": recorded_test_merge.get(
                        "candidate_sha"
                    ),
                    "validated_result_tree_sha": recorded_test_merge.get(
                        "result_tree_sha"
                    ),
                    "closed_issues": [
                        {
                            "repository": link.repository_name,
                            "number": link.issue_number,
                        }
                        for link in closed_issues
                    ],
                }
            )
            return {
                "sha": merge_commit_sha,
                "merged": True,
                "message": "Pull Request successfully merged",
            }

        try:
            result = self.state_store.apply_state_change(merge, transition=transition)
        except Exception:
            if advanced_git_branch is not None:
                repository, branch, old_sha, new_sha = advanced_git_branch
                try:
                    repository.advance_branch(
                        branch=branch,
                        new_sha=old_sha,
                        expected_old_sha=new_sha,
                    )
                except GitRepositoryError as rollback_error:
                    raise GitRepositoryError(
                        "platform state failed after Git advanced, and Git rollback failed"
                    ) from rollback_error
            raise
        return GitHubApiResponse(status=200, body=result)


def find_pull_request(
    state: dict[str, Any], *, owner: str, repo: str, number: int
) -> tuple[dict[str, Any], dict[str, Any]]:
    repository_name = f"{owner}/{repo}"
    for repository_value in require_list(state.get("repositories"), "repositories"):
        repository = require_mapping(repository_value, "repositories[]")
        if repository.get("name") != repository_name:
            continue
        for pull_request_value in require_list(
            repository.get("pull_requests", []), "repository.pull_requests"
        ):
            pull_request = require_mapping(
                pull_request_value, "repository.pull_requests[]"
            )
            if pull_request.get("number") == number:
                return repository, pull_request
        break
    raise GitHubPlatformError(404, "Not Found")


def find_pull_request_by_node_id(
    state: dict[str, Any], pull_request_id: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    for repository_value in require_list(state.get("repositories"), "repositories"):
        repository = require_mapping(repository_value, "repositories[]")
        for pull_request_value in require_list(
            repository.get("pull_requests", []), "repository.pull_requests"
        ):
            pull_request = require_mapping(
                pull_request_value, "repository.pull_requests[]"
            )
            if github_pull_request_node_id(
                repository, pull_request["number"]
            ) == pull_request_id:
                return repository, pull_request
    raise GitHubPlatformError(404, "Pull request node not found")


def find_repository(
    state: dict[str, Any], *, owner: str, repo: str
) -> dict[str, Any]:
    repository_name = f"{owner}/{repo}"
    for repository_value in require_list(state.get("repositories"), "repositories"):
        repository = require_mapping(repository_value, "repositories[]")
        if repository.get("name") == repository_name:
            return repository
    raise GitHubPlatformError(404, "Not Found")


def find_branch(repository: dict[str, Any], branch_name: str) -> dict[str, Any]:
    for branch_value in require_list(repository.get("branches"), "repository.branches"):
        branch = require_mapping(branch_value, "repository.branches[]")
        if branch.get("name") == branch_name:
            return branch
    raise GitHubPlatformError(422, f"Branch not found: {branch_name}")


def resolve_head_branch(
    state: dict[str, Any],
    base_repository: dict[str, Any],
    head_reference: str,
) -> tuple[dict[str, Any], str]:
    head_owner, separator, branch_name = head_reference.partition(":")
    if not separator:
        return base_repository, head_reference
    if not head_owner or not branch_name:
        raise GitHubPlatformError(422, "Invalid head branch reference")
    base_name = require_non_empty_string(base_repository.get("name"), "repository.name")
    _, _, repository_name = base_name.partition("/")
    return find_repository(state, owner=head_owner, repo=repository_name), branch_name


def first_query_value(
    query: dict[str, list[str]], name: str, default: str = ""
) -> str:
    values = query.get(name)
    return values[0] if values else default


def paginate(
    values: list[dict[str, Any]], *, query: dict[str, list[str]]
) -> list[dict[str, Any]]:
    try:
        page = int(first_query_value(query, "page", "1"))
        per_page = int(first_query_value(query, "per_page", "30"))
    except ValueError as error:
        raise GitHubPlatformError(422, "Invalid pagination parameters") from error
    if page < 1 or per_page < 1 or per_page > 100:
        raise GitHubPlatformError(422, "Invalid pagination parameters")
    start = (page - 1) * per_page
    return values[start : start + per_page]


def github_head_filter_matches(
    repository: dict[str, Any], pull_request: dict[str, Any], requested_head: str
) -> bool:
    head_repository_name = pull_request.get("head_repository", repository["name"])
    head_owner, _, _ = str(head_repository_name).partition("/")
    return requested_head == f"{head_owner}:{pull_request['head_branch']}"


def github_branch_response(branch: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": branch["name"],
        "commit": {
            "sha": branch["sha"],
            "url": f"https://github.com/fixture/commit/{branch['sha']}",
        },
        "protected": branch.get("protected", False),
    }


def github_repository_reference(repository: dict[str, Any]) -> dict[str, Any]:
    repository_name = require_non_empty_string(repository.get("name"), "repository.name")
    owner, _, repo = repository_name.partition("/")
    return {
        "name": repo,
        "full_name": repository_name,
        "html_url": f"https://github.com/{repository_name}",
        "owner": {"login": owner, "type": "Organization"},
    }


def github_commit_status_response(
    status_value: object, *, index: int
) -> dict[str, Any]:
    status = require_mapping(status_value, "repository.commit_statuses[]")
    response = {
        "id": status.get("id", index),
        "state": status["state"],
        "context": status["context"],
        "description": status.get("description", ""),
        "target_url": status.get("target_url", ""),
    }
    for timestamp_name in ("created_at", "updated_at"):
        if status.get(timestamp_name):
            response[timestamp_name] = status[timestamp_name]
    return response


def github_check_run_response(check_value: object, *, index: int) -> dict[str, Any]:
    check_run = require_mapping(check_value, "repository.check_runs[]")
    response = {
        "id": check_run.get("id", index),
        "name": check_run["context"],
        "head_sha": check_run["head_sha"],
        "status": check_run.get("status", "completed"),
        "conclusion": check_run.get("conclusion"),
        "html_url": check_run.get("html_url", ""),
        "details_url": check_run.get("details_url", ""),
    }
    for timestamp_name in ("started_at", "completed_at"):
        if check_run.get(timestamp_name):
            response[timestamp_name] = check_run[timestamp_name]
    return response


def github_pull_request_collection_item(
    collection_name: str, value: object, *, index: int
) -> dict[str, Any]:
    item = require_mapping(value, f"pull_request.{collection_name}[]")
    if collection_name == "files":
        return {
            "filename": item["filename"],
            "status": item.get("status", "modified"),
            "additions": item.get("additions", 0),
            "deletions": item.get("deletions", 0),
            "changes": item.get(
                "changes", item.get("additions", 0) + item.get("deletions", 0)
            ),
            "patch": item.get("patch", ""),
            "previous_filename": item.get("previous_filename"),
        }
    if collection_name == "commits":
        author = require_mapping(item.get("author", {}), "pull_request.commits[].author")
        return {
            "sha": item["sha"],
            "html_url": item.get("html_url", ""),
            "commit": {
                "message": item.get("message", ""),
                "author": {
                    "name": author.get("name", "fixture-author"),
                    "email": author.get("email", "fixture@example.invalid"),
                    "date": author.get("date"),
                },
            },
        }
    if collection_name == "reviews":
        reviewer = require_non_empty_string(
            item.get("reviewer"), "pull_request.reviews[].reviewer"
        )
        return {
            "id": item.get("id", index),
            "state": str(item["state"]).upper(),
            "body": item.get("body", ""),
            "html_url": item.get("html_url", ""),
            "user": {"login": reviewer, "type": "User"},
            "commit_id": item.get("head_sha", ""),
            "submitted_at": item.get("submitted_at"),
            "author_association": item.get("author_association", "MEMBER"),
        }
    if collection_name == "issue_comments":
        author = require_non_empty_string(
            item.get("author"), "pull_request.issue_comments[].author"
        )
        return {
            "id": item.get("id", index),
            "body": item.get("body", ""),
            "html_url": item.get("html_url", ""),
            "user": {"login": author, "type": "User"},
            "author_association": item.get("author_association", "MEMBER"),
            "created_at": item.get("created_at"),
            "updated_at": item.get("updated_at", item.get("created_at")),
        }
    raise ValueError(f"unsupported pull request collection: {collection_name}")


def github_review_thread_response(value: object) -> dict[str, Any]:
    thread = require_mapping(value, "pull_request.review_threads[]")
    comments = [
        github_review_comment_response(comment)
        for comment in require_list(
            thread.get("comments", []), "pull_request.review_threads[].comments"
        )
    ]
    return {
        "id": thread["id"],
        "isResolved": thread.get("is_resolved", False),
        "isOutdated": thread.get("is_outdated", False),
        "isCollapsed": thread.get("is_collapsed", False),
        "comments": {"nodes": comments, "totalCount": len(comments)},
    }


def github_review_comment_response(value: object) -> dict[str, Any]:
    comment = require_mapping(value, "pull_request.review_threads[].comments[]")
    author = require_non_empty_string(
        comment.get("author"), "pull_request.review_threads[].comments[].author"
    )
    return {
        "id": comment["id"],
        "body": comment.get("body", ""),
        "path": comment["path"],
        "line": comment.get("line"),
        "author": {"login": author},
        "createdAt": comment["created_at"],
        "updatedAt": comment.get("updated_at", comment["created_at"]),
        "url": comment.get("html_url", ""),
    }


def encode_fixture_cursor(offset: int) -> str:
    return f"fixture-review-thread:{offset}"


def decode_fixture_cursor(value: object) -> int:
    if value is None:
        return 0
    if not isinstance(value, str) or not value.startswith("fixture-review-thread:"):
        raise GitHubPlatformError(422, "variables.after is invalid")
    try:
        offset = int(value.removeprefix("fixture-review-thread:"))
    except ValueError as error:
        raise GitHubPlatformError(422, "variables.after is invalid") from error
    if offset < 0:
        raise GitHubPlatformError(422, "variables.after is invalid")
    return offset


def github_issue_field_definition_response(
    value: object, *, index: int
) -> dict[str, Any]:
    field = require_mapping(value, "repository.issue_fields[]")
    field_type = field["data_type"]
    typename_by_data_type = {
        "TEXT": "IssueFieldText",
        "NUMBER": "IssueFieldNumber",
        "DATE": "IssueFieldDate",
        "SINGLE_SELECT": "IssueFieldSingleSelect",
    }
    typename = typename_by_data_type[field_type]
    field_response = {
        "id": field.get("id", f"IF_fixture_{index}"),
        "fullDatabaseId": str(field.get("database_id", index)),
        "name": field["name"],
        "description": field.get("description", ""),
        "dataType": field_type,
        "visibility": field.get("visibility", "REPOSITORY"),
    }
    if field_type == "SINGLE_SELECT":
        field_response["options"] = [
            {
                "id": option.get("id", f"IFO_fixture_{index}_{option_index}"),
                "name": option["name"],
                "description": option.get("description", ""),
                "color": option.get("color", "GRAY"),
                "priority": option.get("priority"),
            }
            for option_index, option_value in enumerate(
                require_list(field.get("options", []), "issue_field.options"),
                start=1,
            )
            for option in [require_mapping(option_value, "issue_field.options[]")]
        ]
    return {"__typename": typename, **field_response}


def github_issue_matches_field_filters(
    issue: dict[str, Any], field_filters: list[object]
) -> bool:
    value_by_field_name = {
        str(value.get("field", "")).casefold(): str(value.get("value", ""))
        for value in issue.get("field_values", [])
        if isinstance(value, dict)
    }
    for filter_value in field_filters:
        field_filter = require_mapping(filter_value, "variables.issueFieldValues[]")
        field_name = require_non_empty_string(
            field_filter.get("fieldName"), "issueFieldValue.fieldName"
        )
        requested_values = [
            str(value)
            for name, value in field_filter.items()
            if name != "fieldName" and value is not None
        ]
        if len(requested_values) != 1:
            raise GitHubPlatformError(422, "issue field filter must contain one value")
        if value_by_field_name.get(field_name.casefold()) != requested_values[0]:
            return False
    return True


def github_issue_response(issue: dict[str, Any]) -> dict[str, Any]:
    field_value_nodes = []
    for index, value in enumerate(issue.get("field_values", []), start=1):
        field_value = require_mapping(value, "issue.field_values[]")
        data_type = field_value.get("data_type", "TEXT")
        typename_by_data_type = {
            "TEXT": "IssueFieldTextValue",
            "NUMBER": "IssueFieldNumberValue",
            "DATE": "IssueFieldDateValue",
            "SINGLE_SELECT": "IssueFieldSingleSelectValue",
        }
        typename = typename_by_data_type[data_type]
        value_field = "valueNumber" if data_type == "NUMBER" else "value"
        field_value_nodes.append(
            {
                "__typename": typename,
                "field": {
                    "name": field_value["field"],
                    "fullDatabaseId": str(field_value.get("field_id", index)),
                },
                value_field: (
                    float(field_value["value"])
                    if data_type == "NUMBER"
                    else str(field_value["value"])
                ),
            }
        )
    return {
        "number": issue["number"],
        "title": issue["title"],
        "body": issue.get("body", ""),
        "state": str(issue["state"]).upper(),
        "databaseId": issue.get("database_id", issue["number"]),
        "author": {"login": issue.get("author", "fixture-author")},
        "createdAt": issue["created_at"],
        "updatedAt": issue["updated_at"],
        "labels": {
            "nodes": [
                {"name": label, "id": f"L_fixture_{label}", "description": ""}
                for label in issue.get("labels", [])
            ]
        },
        "comments": {"totalCount": issue.get("comments", 0)},
        "issueFieldValues": {"nodes": field_value_nodes},
    }


def encode_issue_cursor(offset: int) -> str:
    return f"fixture-issue:{offset}"


def decode_issue_cursor(value: object) -> int:
    if value is None:
        return 0
    if not isinstance(value, str) or not value.startswith("fixture-issue:"):
        raise GitHubPlatformError(422, "variables.after is invalid")
    try:
        offset = int(value.removeprefix("fixture-issue:"))
    except ValueError as error:
        raise GitHubPlatformError(422, "variables.after is invalid") from error
    if offset < 0:
        raise GitHubPlatformError(422, "variables.after is invalid")
    return offset


def github_pull_request_node_id(repository: dict[str, Any], number: int) -> str:
    repository_name = require_non_empty_string(repository.get("name"), "repository.name")
    encoded_repository_name = repository_name.replace("/", "_")
    return f"PR_fixture_{encoded_repository_name}_{number}"


def require_request_object(value: object | None) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise GitHubPlatformError(400, "Request body must be a JSON object")
    return value


def require_optional_string(
    value: dict[str, Any], name: str, *, default: str
) -> str:
    result = value.get(name, default)
    if not isinstance(result, str):
        raise GitHubPlatformError(422, f"{name} must be a string")
    return result


def require_optional_boolean(
    value: dict[str, Any], name: str, *, default: bool
) -> bool:
    result = value.get(name, default)
    if not isinstance(result, bool):
        raise GitHubPlatformError(422, f"{name} must be a boolean")
    return result


def require_string_list(value: object, name: str) -> list[str]:
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item for item in value
    ):
        raise GitHubPlatformError(422, f"{name} must be an array of strings")
    return value


def merge_unique_strings(existing: object, additions: list[str]) -> list[str]:
    current = require_string_list(existing, "stored reviewer list")
    return list(dict.fromkeys((*current, *additions)))


def github_pull_request_response(
    repository: dict[str, Any], pull_request: dict[str, Any]
) -> dict[str, Any]:
    repository_name = require_non_empty_string(repository.get("name"), "repository.name")
    owner, separator, repo = repository_name.partition("/")
    if not separator or not owner or not repo:
        raise ValueError("GitHub repository.name must use owner/repo form")
    number = pull_request["number"]
    merged = pull_request.get("state") == "merged"
    head_repository_name = pull_request.get("head_repository", repository_name)
    head_owner, separator, head_repo = str(head_repository_name).partition("/")
    if not separator or not head_owner or not head_repo:
        raise ValueError("pull_request.head_repository must use owner/repo form")
    response = {
        "url": f"http://github-api-fixture/api/v3/repos/{repository_name}/pulls/{number}",
        "id": number,
        "node_id": github_pull_request_node_id(repository, number),
        "html_url": f"https://github.com/{repository_name}/pull/{number}",
        "number": number,
        "state": "closed" if merged else pull_request["state"],
        "locked": False,
        "title": pull_request.get("title", ""),
        "body": pull_request.get("body", ""),
        "comments": pull_request.get(
            "comments", len(pull_request.get("issue_comments", []))
        ),
        "user": {
            "login": pull_request.get("author", "fixture-author"),
            "id": number,
            "type": "User",
        },
        "requested_reviewers": [
            {"login": reviewer, "type": "User"}
            for reviewer in pull_request.get("requested_reviewers", [])
        ],
        "requested_teams": [
            {"slug": team, "name": team}
            for team in pull_request.get("requested_teams", [])
        ],
        "draft": pull_request.get("draft", False),
        "merged": merged,
        "mergeable": None if merged else not pull_request.get("has_conflicts", False),
        "mergeable_state": "unknown" if merged else "clean",
        "merged_at": pull_request.get("merged_at"),
        "merged_by": (
            {"login": pull_request["merged_by"]}
            if pull_request.get("merged_by")
            else None
        ),
        "merge_commit_sha": pull_request.get("merge_commit_sha"),
        "head": {
            "label": f"{head_owner}:{pull_request.get('head_branch', 'feature')}",
            "ref": pull_request.get("head_branch", "feature"),
            "sha": pull_request["head_sha"],
            "repo": {"name": head_repo, "full_name": head_repository_name},
        },
        "base": {
            "label": f"{owner}:{pull_request['base_branch']}",
            "ref": pull_request["base_branch"],
            "sha": pull_request["base_sha"],
            "repo": {"name": repo, "full_name": repository_name},
        },
    }
    for timestamp_name in ("created_at", "updated_at", "closed_at"):
        if pull_request.get(timestamp_name):
            response[timestamp_name] = pull_request[timestamp_name]
    return response


def sort_pull_requests(
    pull_requests: list[dict[str, Any]], *, query: dict[str, list[str]]
) -> None:
    sort_name = first_query_value(query, "sort", "created")
    direction = first_query_value(query, "direction", "desc")
    if sort_name not in {"created", "updated", "popularity", "long-running"}:
        raise GitHubPlatformError(422, "Invalid sort parameter")
    if direction not in {"asc", "desc"}:
        raise GitHubPlatformError(422, "Invalid direction parameter")
    if sort_name == "long-running":
        now = datetime.now(timezone.utc)
        oldest_allowed_activity = now - timedelta(days=30)
        newest_allowed_creation = now - timedelta(days=30)
        pull_requests[:] = [
            pull_request
            for pull_request in pull_requests
            if pull_request["state"] == "open"
            and require_timestamp(
                pull_request.get("created_at"), "pull_request.created_at"
            )
            < newest_allowed_creation
            and require_timestamp(
                pull_request.get("updated_at"), "pull_request.updated_at"
            )
            >= oldest_allowed_activity
        ]
        sort_name = "created"
    key_by_sort_name = {
        "created": lambda row: require_timestamp(
            row.get("created_at"), "pull_request.created_at"
        ),
        "updated": lambda row: require_timestamp(
            row.get("updated_at"), "pull_request.updated_at"
        ),
        "popularity": lambda row: require_non_negative_integer(
            row.get("comments", 0), "pull_request.comments"
        ),
    }
    pull_requests.sort(
        key=key_by_sort_name[sort_name],
        reverse=direction == "desc",
    )


def create_github_api_handler(
    api: GitHubEnterpriseApi,
) -> type[BaseHTTPRequestHandler]:
    class GitHubApiHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:
            self._handle("GET")

        def do_PUT(self) -> None:
            self._handle("PUT")

        def do_POST(self) -> None:
            self._handle("POST")

        def do_PATCH(self) -> None:
            self._handle("PATCH")

        def log_message(self, format: str, *args: object) -> None:
            return

        def _read_request_body(self) -> object | None:
            content_length = int(self.headers.get("Content-Length", "0"))
            if not content_length:
                return None
            raw_body = self.rfile.read(content_length)
            try:
                return json.loads(raw_body)
            except json.JSONDecodeError as error:
                raise GitHubPlatformError(400, "Invalid JSON body") from error

        def _handle(self, method: str) -> None:
            status = 500
            request_body: object | None = None
            try:
                authorization = self.headers.get("Authorization", "")
                if self.path != "/_ping" and not authorization.startswith("Bearer "):
                    raise GitHubPlatformError(401, "Requires authentication")
                request_body = self._read_request_body()
                response = api.handle_request(
                    method,
                    self.path,
                    request_body,
                    accept=self.headers.get("Accept", ""),
                )
                status = response.status
                self._write_response(response)
            except GitHubPlatformError as error:
                status = error.status
                self._write_json(error.status, {"message": error.message})
            except Exception as error:
                api.state_store.append_record(
                    "fixture-errors",
                    {"method": method, "path": self.path, "error": repr(error)},
                )
                self._write_json(500, {"message": "Fixture failure"})
            finally:
                if self.path != "/_ping":
                    api.state_store.append_record(
                        "calls",
                        {
                            "method": method,
                            "path": self.path,
                            "request_body": request_body,
                            "status": status,
                        },
                    )

        def _write_json(self, status: int, value: object) -> None:
            body = json.dumps(value, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-GitHub-Enterprise-Version", "3.17.0")
            self.end_headers()
            self.wfile.write(body)

        def _write_response(self, response: GitHubApiResponse) -> None:
            if response.content_type == "application/json":
                self._write_json(response.status, response.body)
                return
            body = str(response.body).encode("utf-8")
            self.send_response(response.status)
            self.send_header("Content-Type", response.content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-GitHub-Enterprise-Version", "3.17.0")
            self.end_headers()
            self.wfile.write(body)

    return GitHubApiHandler


def serve_github_api(
    state_store: FixtureStateStore,
    *,
    host: str = "0.0.0.0",
    port: int = 80,
    case_git_repositories: dict[str, CaseGitRepository] | None = None,
) -> None:
    api = GitHubEnterpriseApi(
        state_store, case_git_repositories=case_git_repositories
    )
    ThreadingHTTPServer((host, port), create_github_api_handler(api)).serve_forever()
