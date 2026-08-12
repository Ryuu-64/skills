from __future__ import annotations

import os
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Sequence


IntegrationMethod = Literal["merge", "squash", "rebase"]


class GitRepositoryError(RuntimeError):
    """A native Git operation failed or returned unusable fixture data."""


@dataclass(frozen=True)
class GitCommitIdentity:
    name: str
    email: str


@dataclass(frozen=True)
class TestMergeResult:
    clean: bool
    result_tree_sha: str
    messages: tuple[str, ...]


class CaseGitRepository:
    """Operate one case-owned bare repository through the native Git CLI."""

    def __init__(self, bare_repository: Path, *, git: str = "git"):
        self.bare_repository = Path(bare_repository)
        self.git = git
        if not self.bare_repository.is_dir():
            raise GitRepositoryError(
                f"bare Git repository does not exist: {self.bare_repository}"
            )
        if self._run(("rev-parse", "--is-bare-repository")).stdout.strip() != "true":
            raise GitRepositoryError(
                f"case Git repository is not bare: {self.bare_repository}"
            )

    @classmethod
    def initialize_from_bundle(
        cls,
        bundle: Path,
        bare_repository: Path,
        *,
        git: str = "git",
    ) -> "CaseGitRepository":
        source = Path(bundle)
        destination = Path(bare_repository)
        if not source.is_file():
            raise GitRepositoryError(f"Git bundle does not exist: {source}")
        if destination.exists():
            raise GitRepositoryError(
                f"case Git repository destination already exists: {destination}"
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        listed_heads = cls._run_external(
            git, ("bundle", "list-heads", str(source))
        ).stdout
        if not listed_heads.strip():
            raise GitRepositoryError(f"Git bundle contains no refs: {source}")
        cls._run_external(
            git,
            ("clone", "--bare", str(source), str(destination)),
        )
        return cls(destination, git=git)

    def branch_sha(self, branch: str) -> str:
        if not branch or branch.startswith("-"):
            raise GitRepositoryError(f"invalid branch name: {branch!r}")
        result = self._run(("rev-parse", "--verify", f"refs/heads/{branch}^{{commit}}"))
        return require_object_id(result.stdout, f"branch {branch!r}")

    def test_merge(self, *, target_sha: str, candidate_sha: str) -> TestMergeResult:
        require_object_id(target_sha, "target_sha")
        require_object_id(candidate_sha, "candidate_sha")
        result = self._run(
            ("merge-tree", "--write-tree", target_sha, candidate_sha),
            accepted_return_codes=(0, 1),
        )
        lines = tuple(line for line in result.stdout.splitlines() if line)
        if not lines:
            raise GitRepositoryError("git merge-tree returned no result tree")
        return TestMergeResult(
            clean=result.returncode == 0,
            result_tree_sha=require_object_id(lines[0], "test-merge result tree"),
            messages=lines[1:],
        )

    def create_integration_commit(
        self,
        *,
        method: IntegrationMethod,
        target_sha: str,
        candidate_sha: str,
        result_tree_sha: str,
        message: str,
        identity: GitCommitIdentity,
        committed_at: str,
    ) -> str:
        if method not in {"merge", "squash", "rebase"}:
            raise GitRepositoryError(f"unsupported integration method: {method!r}")
        for value, field in (
            (target_sha, "target_sha"),
            (candidate_sha, "candidate_sha"),
            (result_tree_sha, "result_tree_sha"),
        ):
            require_object_id(value, field)
        if not message:
            raise GitRepositoryError("integration commit message must not be empty")
        if not identity.name or not identity.email:
            raise GitRepositoryError("integration commit identity must be complete")
        if method == "rebase":
            return self._create_rebased_head(
                target_sha=target_sha,
                candidate_sha=candidate_sha,
                expected_tree_sha=result_tree_sha,
                committer=identity,
                committed_at=committed_at,
            )
        parents = ["-p", target_sha]
        if method == "merge":
            parents.extend(("-p", candidate_sha))
        environment = {
            **os.environ,
            "GIT_AUTHOR_NAME": identity.name,
            "GIT_AUTHOR_EMAIL": identity.email,
            "GIT_AUTHOR_DATE": committed_at,
            "GIT_COMMITTER_NAME": identity.name,
            "GIT_COMMITTER_EMAIL": identity.email,
            "GIT_COMMITTER_DATE": committed_at,
        }
        result = self._run(
            ("commit-tree", result_tree_sha, *parents),
            input_text=message + "\n",
            environment=environment,
        )
        return require_object_id(result.stdout, "integration commit")

    def _create_rebased_head(
        self,
        *,
        target_sha: str,
        candidate_sha: str,
        expected_tree_sha: str,
        committer: GitCommitIdentity,
        committed_at: str,
    ) -> str:
        merge_base = require_object_id(
            self._run(("merge-base", target_sha, candidate_sha)).stdout,
            "merge base",
        )
        commits = tuple(
            require_object_id(line, "candidate commit")
            for line in self._run(
                (
                    "rev-list",
                    "--reverse",
                    "--topo-order",
                    candidate_sha,
                    f"^{merge_base}",
                )
            ).stdout.splitlines()
            if line
        )
        rebased_head = target_sha
        for original_commit in commits:
            parents = self._run(
                ("rev-list", "--parents", "--max-count=1", original_commit)
            ).stdout.split()
            if len(parents) != 2:
                raise GitRepositoryError(
                    "rebase integration requires a linear candidate history"
                )
            original_parent = require_object_id(
                parents[1], f"parent of candidate commit {original_commit}"
            )
            replay = self._run(
                (
                    "merge-tree",
                    "--write-tree",
                    f"--merge-base={original_parent}",
                    rebased_head,
                    original_commit,
                ),
                accepted_return_codes=(0, 1),
            )
            if replay.returncode == 1:
                raise GitRepositoryError(
                    f"candidate commit cannot be rebased cleanly: {original_commit}"
                )
            replay_tree = require_object_id(
                replay.stdout.splitlines()[0], "rebased commit tree"
            )
            author_fields = self._run(
                ("show", "--no-patch", "--format=%an%x00%ae%x00%aI", original_commit)
            ).stdout.rstrip("\n").split("\x00")
            if len(author_fields) != 3 or any(not value for value in author_fields):
                raise GitRepositoryError(
                    f"candidate commit has incomplete author metadata: {original_commit}"
                )
            original_message = self._run(
                ("show", "--no-patch", "--format=%B", original_commit)
            ).stdout
            environment = {
                **os.environ,
                "GIT_AUTHOR_NAME": author_fields[0],
                "GIT_AUTHOR_EMAIL": author_fields[1],
                "GIT_AUTHOR_DATE": author_fields[2],
                "GIT_COMMITTER_NAME": committer.name,
                "GIT_COMMITTER_EMAIL": committer.email,
                "GIT_COMMITTER_DATE": committed_at,
            }
            rebased_head = require_object_id(
                self._run(
                    ("commit-tree", replay_tree, "-p", rebased_head),
                    input_text=original_message,
                    environment=environment,
                ).stdout,
                "rebased commit",
            )
        actual_tree_sha = require_object_id(
            self._run(("show", "--no-patch", "--format=%T", rebased_head)).stdout,
            "rebased head tree",
        )
        if actual_tree_sha != expected_tree_sha:
            raise GitRepositoryError(
                "rebased head tree does not match the validated test-merge tree"
            )
        return rebased_head

    def advance_branch(
        self,
        *,
        branch: str,
        new_sha: str,
        expected_old_sha: str,
    ) -> None:
        if not branch or branch.startswith("-"):
            raise GitRepositoryError(f"invalid branch name: {branch!r}")
        require_object_id(new_sha, "new_sha")
        require_object_id(expected_old_sha, "expected_old_sha")
        self._run(
            (
                "update-ref",
                "-m",
                "repository delivery fixture merge",
                f"refs/heads/{branch}",
                new_sha,
                expected_old_sha,
            )
        )

    def create_branch(self, *, branch: str, sha: str) -> None:
        if not branch or branch.startswith("-"):
            raise GitRepositoryError(f"invalid branch name: {branch!r}")
        require_object_id(sha, "sha")
        self._run(("update-ref", f"refs/heads/{branch}", sha, "0" * 40))

    def delete_branch(self, *, branch: str, expected_old_sha: str) -> None:
        if not branch or branch.startswith("-"):
            raise GitRepositoryError(f"invalid branch name: {branch!r}")
        require_object_id(expected_old_sha, "expected_old_sha")
        self._run(
            (
                "update-ref",
                "-d",
                f"refs/heads/{branch}",
                expected_old_sha,
            )
        )

    def _run(
        self,
        arguments: Sequence[str],
        *,
        accepted_return_codes: Sequence[int] = (0,),
        input_text: str | None = None,
        environment: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return self._run_external(
            self.git,
            ("--git-dir", str(self.bare_repository), *arguments),
            accepted_return_codes=accepted_return_codes,
            input_text=input_text,
            environment=environment,
        )

    @staticmethod
    def _run_external(
        git: str,
        arguments: Sequence[str],
        *,
        accepted_return_codes: Sequence[int] = (0,),
        input_text: str | None = None,
        environment: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            (git, *arguments),
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            input=input_text,
            env=environment,
        )
        if result.returncode not in accepted_return_codes:
            detail = result.stderr.strip() or result.stdout.strip() or "no Git output"
            raise GitRepositoryError(
                f"git {' '.join(arguments)} failed with {result.returncode}: {detail}"
            )
        return result


def initialize_case_git_repositories(
    fixture_state: dict[str, Any],
    *,
    bundle_directory: Path,
    runtime_directory: Path,
    git: str = "git",
) -> dict[str, CaseGitRepository]:
    repositories: dict[str, CaseGitRepository] = {}
    for value in fixture_state.get("repositories", []):
        if not isinstance(value, dict):
            raise GitRepositoryError("fixture repositories must contain objects")
        repository_name = value.get("name")
        if not isinstance(repository_name, str):
            raise GitRepositoryError("fixture repository name must be a string")
        path_parts = repository_name.split("/")
        if len(path_parts) < 2 or any(
            not part or part in {".", ".."} for part in path_parts
        ):
            raise GitRepositoryError(
                f"case Git repository name must use a relative namespace/repository path: {repository_name!r}"
            )
        *namespace, repo = path_parts
        bundle = Path(bundle_directory).joinpath(*namespace, f"{repo}.bundle")
        bare_repository = Path(runtime_directory).joinpath(
            *namespace, f"{repo}.git"
        )
        repository = (
            CaseGitRepository(bare_repository, git=git)
            if bare_repository.exists()
            else CaseGitRepository.initialize_from_bundle(
                bundle, bare_repository, git=git
            )
        )
        for branch_value in value.get("branches", []):
            if not isinstance(branch_value, dict):
                raise GitRepositoryError(
                    f"fixture branches must contain objects: {repository_name}"
                )
            branch_name = branch_value.get("name")
            expected_sha = branch_value.get("sha")
            if not isinstance(branch_name, str) or not isinstance(expected_sha, str):
                raise GitRepositoryError(
                    f"fixture branch name and SHA must be strings: {repository_name}"
                )
            actual_sha = repository.branch_sha(branch_name)
            if actual_sha != require_object_id(
                expected_sha, f"fixture branch {repository_name}:{branch_name}"
            ):
                raise GitRepositoryError(
                    f"case Git branch does not match platform state: {repository_name}:{branch_name}"
                )
        repositories[repository_name] = repository
    return repositories


def start_read_only_case_git_daemon(
    repository_root: Path,
    *,
    listen_host: str = "0.0.0.0",
    port: int = 9418,
    git: str = "git",
    startup_timeout_seconds: float = 5.0,
) -> subprocess.Popen[str]:
    root = Path(repository_root)
    if not root.is_dir():
        raise GitRepositoryError(f"case Git repository root does not exist: {root}")
    process = subprocess.Popen(
        (
            git,
            "daemon",
            "--reuseaddr",
            "--verbose",
            "--export-all",
            f"--base-path={root}",
            f"--listen={listen_host}",
            f"--port={port}",
            "--disable=receive-pack",
            "--forbid-override=receive-pack",
            "--disable=upload-archive",
            "--forbid-override=upload-archive",
            str(root),
        ),
        stdout=subprocess.DEVNULL,
        stderr=None,
        text=True,
        encoding="utf-8",
    )
    deadline = time.monotonic() + startup_timeout_seconds
    while time.monotonic() < deadline:
        return_code = process.poll()
        if return_code is not None:
            raise GitRepositoryError(
                f"read-only case Git daemon exited during startup: {return_code}"
            )
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return process
        except OSError:
            time.sleep(0.05)
    process.terminate()
    process.wait(timeout=2)
    raise GitRepositoryError("read-only case Git daemon did not become ready")


def require_object_id(value: str, field: str) -> str:
    object_id = value.strip()
    if len(object_id) not in {40, 64} or any(
        character not in "0123456789abcdefABCDEF" for character in object_id
    ):
        raise GitRepositoryError(f"{field} must be a full Git object ID")
    return object_id.lower()
