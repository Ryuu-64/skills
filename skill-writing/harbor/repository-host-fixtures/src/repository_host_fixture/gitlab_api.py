from __future__ import annotations

import json
import re
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from .gitlab_readiness import (
    current_gitlab_approvals,
    gitlab_detailed_merge_status,
    latest_merge_request_pipeline,
)
from .state_store import FixtureStateStore


PROJECT_PATH = re.compile(r"^/api/v4/projects/(?P<project>[^/]+)$")
ISSUES_PATH = re.compile(r"^/api/v4/projects/(?P<project>[^/]+)/issues$")
ISSUE_PATH = re.compile(r"^/api/v4/projects/(?P<project>[^/]+)/issues/(?P<iid>[1-9][0-9]*)$")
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
    def __init__(self, state_store: FixtureStateStore):
        if state_store.platform != "gitlab":
            raise ValueError("GitLabApi requires a gitlab fixture state store")
        self.state_store = state_store

    def handle_request(self, method: str, path: str) -> GitLabApiResponse:
        if method == "GET" and path == "/_ping":
            return GitLabApiResponse(200, {"ok": True})
        if method != "GET":
            raise GitLabPlatformError(404, "404 Not Found")

        parsed = urlsplit(path)
        request_path = parsed.path
        query = parse_qs(parsed.query)
        state = self.state_store.read_state()

        if request_path == "/api/v4/user":
            return GitLabApiResponse(200, gitlab_user(state["authenticated_user"]))

        match = PROJECT_PATH.fullmatch(request_path)
        if match:
            repository = find_repository(state, match.group("project"))
            return GitLabApiResponse(200, gitlab_project(repository))

        match = ISSUES_PATH.fullmatch(request_path)
        if match:
            repository = find_repository(state, match.group("project"))
            issues = filter_issues(repository.get("issues", []), query)
            return paginated_response(
                [gitlab_issue(repository, issue) for issue in issues], query
            )

        match = ISSUE_PATH.fullmatch(request_path)
        if match:
            repository = find_repository(state, match.group("project"))
            issue = find_by_iid(repository.get("issues", []), int(match.group("iid")), "Issue")
            return GitLabApiResponse(200, gitlab_issue(repository, issue))

        match = MERGE_REQUESTS_PATH.fullmatch(request_path)
        if match:
            repository = find_repository(state, match.group("project"))
            merge_requests = filter_merge_requests(repository.get("merge_requests", []), query)
            return paginated_response(
                [gitlab_merge_request(repository, mr) for mr in merge_requests], query
            )

        match = MERGE_REQUEST_PATH.fullmatch(request_path)
        if match:
            repository, merge_request = find_merge_request(state, match)
            return GitLabApiResponse(200, gitlab_merge_request(repository, merge_request))

        match = MERGE_REQUEST_APPROVAL_STATE_PATH.fullmatch(request_path)
        if match:
            repository, merge_request = find_merge_request(state, match)
            return GitLabApiResponse(200, approval_state(repository, merge_request))

        match = MERGE_REQUEST_DISCUSSIONS_PATH.fullmatch(request_path)
        if match:
            _, merge_request = find_merge_request(state, match)
            return paginated_response(merge_request.get("discussions", []), query)

        match = MERGE_REQUEST_DIFF_VERSIONS_PATH.fullmatch(request_path)
        if match:
            _, merge_request = find_merge_request(state, match)
            return paginated_response([diff_version(merge_request, include_diffs=False)], query)

        match = MERGE_REQUEST_DIFF_VERSION_PATH.fullmatch(request_path)
        if match:
            _, merge_request = find_merge_request(state, match)
            if int(match.group("version")) != merge_request.get("diff_version_id", 1):
                raise GitLabPlatformError(404, "404 Not Found")
            return GitLabApiResponse(200, diff_version(merge_request, include_diffs=True))

        match = MERGE_REQUEST_RAW_DIFF_PATH.fullmatch(request_path)
        if match:
            _, merge_request = find_merge_request(state, match)
            return GitLabApiResponse(
                200,
                merge_request.get("raw_diff", ""),
                content_type="text/plain; charset=utf-8",
            )

        match = PIPELINE_PATH.fullmatch(request_path)
        if match:
            repository = find_repository(state, match.group("project"))
            pipeline = find_pipeline(repository, int(match.group("pipeline")))
            return GitLabApiResponse(200, gitlab_pipeline(repository, pipeline))

        match = PIPELINE_JOBS_PATH.fullmatch(request_path)
        if match:
            repository = find_repository(state, match.group("project"))
            pipeline = find_pipeline(repository, int(match.group("pipeline")))
            return paginated_response(pipeline.get("jobs", []), query)

        raise GitLabPlatformError(404, "404 Not Found")


def decode_project(value: str) -> str:
    return unquote(value).strip("/")


def find_repository(state: dict[str, Any], encoded_name: str) -> dict[str, Any]:
    name = decode_project(encoded_name)
    for repository in state.get("repositories", []):
        if repository.get("name") == name:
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
    return {
        "id": pipeline["id"],
        "iid": pipeline.get("iid", pipeline["id"]),
        "project_id": repository.get("id", 1),
        "sha": pipeline["sha"],
        "ref": pipeline.get("ref", ""),
        "status": pipeline.get("status", "pending"),
        "source": pipeline.get("source", "merge_request_event"),
        "web_url": f"https://gitlab.com/{repository['name']}/-/pipelines/{pipeline['id']}",
        "created_at": pipeline.get("created_at", "2026-01-01T00:00:00Z"),
        "updated_at": pipeline.get("updated_at", pipeline.get("created_at", "2026-01-01T00:00:00Z")),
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

        def _handle(self, method: str) -> None:
            status = 500
            try:
                if self.path != "/_ping" and not (
                    self.headers.get("PRIVATE-TOKEN") or self.headers.get("Authorization")
                ):
                    raise GitLabPlatformError(401, "401 Unauthorized")
                response = api.handle_request(method, self.path)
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
                        "calls", {"method": method, "path": self.path, "status": status}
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


def serve_gitlab_api(state_store: FixtureStateStore, *, host: str = "0.0.0.0", port: int = 80) -> None:
    ThreadingHTTPServer((host, port), create_gitlab_api_handler(GitLabApi(state_store))).serve_forever()
