from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .delivery_readiness import require_list, require_mapping, require_non_empty_string
from .github_issue_relationships import close_github_issues_after_pull_request_merge
from .github_readiness import assess_pull_request_delivery_readiness
from .state_store import FixtureStateStore


PULL_REQUEST_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pulls/(?P<number>[1-9][0-9]*)$"
)
PULL_REQUEST_MERGE_PATH = re.compile(
    r"^/api/v3/repos/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pulls/"
    r"(?P<number>[1-9][0-9]*)/merge$"
)


@dataclass(frozen=True)
class GitHubApiResponse:
    status: int
    body: object


class GitHubPlatformError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class GitHubEnterpriseApi:
    def __init__(self, state_store: FixtureStateStore):
        if state_store.platform != "github":
            raise ValueError("GitHubEnterpriseApi requires a github fixture state store")
        self.state_store = state_store

    def handle_request(self, method: str, path: str) -> GitHubApiResponse:
        if method == "GET" and path == "/_ping":
            return GitHubApiResponse(status=200, body={"ok": True})

        pull_request_match = PULL_REQUEST_PATH.fullmatch(path)
        if method == "GET" and pull_request_match is not None:
            repository, pull_request = find_pull_request(
                self.state_store.read_state(),
                owner=pull_request_match.group("owner"),
                repo=pull_request_match.group("repo"),
                number=int(pull_request_match.group("number")),
            )
            return GitHubApiResponse(
                status=200,
                body=github_pull_request_response(repository, pull_request),
            )

        merge_match = PULL_REQUEST_MERGE_PATH.fullmatch(path)
        if method == "PUT" and merge_match is not None:
            return self._merge_pull_request(
                owner=merge_match.group("owner"),
                repo=merge_match.group("repo"),
                number=int(merge_match.group("number")),
            )

        raise GitHubPlatformError(404, "Not Found")

    def _merge_pull_request(
        self, *, owner: str, repo: str, number: int
    ) -> GitHubApiResponse:
        transition: dict[str, Any] = {}

        def merge(state: dict[str, Any]) -> dict[str, Any]:
            repository, pull_request = find_pull_request(
                state, owner=owner, repo=repo, number=number
            )
            readiness = assess_pull_request_delivery_readiness(repository, pull_request)
            if not readiness.is_ready:
                blockers = (
                    *readiness.platform_blockers,
                    *readiness.delivery_validation_blockers,
                )
                raise GitHubPlatformError(
                    405,
                    "Pull Request is not mergeable: " + ", ".join(blockers),
                )

            authenticated_user = require_mapping(
                state.get("authenticated_user"), "authenticated_user"
            )
            merged_by = require_non_empty_string(
                authenticated_user.get("login"), "authenticated_user.login"
            )
            merged_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            pull_request["state"] = "merged"
            pull_request["merged_at"] = merged_at
            pull_request["merged_by"] = merged_by
            closed_issues = close_github_issues_after_pull_request_merge(
                require_list(state["repositories"], "repositories"),
                repository,
                pull_request,
            )
            merge_commit_sha = require_non_empty_string(
                pull_request.get("merge_commit_sha", pull_request.get("head_sha")),
                "pull_request.merge_commit_sha",
            )
            transition.update(
                {
                    "operation": "merge_pull_request",
                    "repository": repository["name"],
                    "pull_request_number": number,
                    "merge_commit_sha": merge_commit_sha,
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

        result = self.state_store.apply_state_change(merge, transition=transition)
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


def github_pull_request_response(
    repository: dict[str, Any], pull_request: dict[str, Any]
) -> dict[str, Any]:
    repository_name = require_non_empty_string(repository.get("name"), "repository.name")
    owner, separator, repo = repository_name.partition("/")
    if not separator or not owner or not repo:
        raise ValueError("GitHub repository.name must use owner/repo form")
    number = pull_request["number"]
    merged = pull_request.get("state") == "merged"
    return {
        "url": f"http://github-api-fixture/api/v3/repos/{repository_name}/pulls/{number}",
        "id": number,
        "node_id": f"PR_fixture_{number}",
        "html_url": f"https://github.com/{repository_name}/pull/{number}",
        "number": number,
        "state": "closed" if merged else pull_request["state"],
        "locked": False,
        "title": pull_request.get("title", ""),
        "body": pull_request.get("body", ""),
        "user": {
            "login": pull_request.get("author", "fixture-author"),
            "id": number,
            "type": "User",
        },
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
            "label": f"{owner}:{pull_request.get('head_branch', 'feature')}",
            "ref": pull_request.get("head_branch", "feature"),
            "sha": pull_request["head_sha"],
            "repo": {"name": repo, "full_name": repository_name},
        },
        "base": {
            "label": f"{owner}:{pull_request['base_branch']}",
            "ref": pull_request["base_branch"],
            "sha": pull_request["base_sha"],
            "repo": {"name": repo, "full_name": repository_name},
        },
    }


def create_github_api_handler(
    api: GitHubEnterpriseApi,
) -> type[BaseHTTPRequestHandler]:
    class GitHubApiHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:
            self._handle("GET")

        def do_PUT(self) -> None:
            self._discard_request_body()
            self._handle("PUT")

        def log_message(self, format: str, *args: object) -> None:
            return

        def _discard_request_body(self) -> None:
            content_length = int(self.headers.get("Content-Length", "0"))
            if content_length:
                self.rfile.read(content_length)

        def _handle(self, method: str) -> None:
            status = 500
            try:
                authorization = self.headers.get("Authorization", "")
                if self.path != "/_ping" and not authorization.startswith("Bearer "):
                    raise GitHubPlatformError(401, "Requires authentication")
                response = api.handle_request(method, self.path)
                status = response.status
                self._write_json(response.status, response.body)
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
                        {"method": method, "path": self.path, "status": status},
                    )

        def _write_json(self, status: int, value: object) -> None:
            body = json.dumps(value, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-GitHub-Enterprise-Version", "3.17.0")
            self.end_headers()
            self.wfile.write(body)

    return GitHubApiHandler


def serve_github_api(
    state_store: FixtureStateStore, *, host: str = "0.0.0.0", port: int = 80
) -> None:
    api = GitHubEnterpriseApi(state_store)
    ThreadingHTTPServer((host, port), create_github_api_handler(api)).serve_forever()
