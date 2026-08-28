# Repository host fixtures

These fixtures give Harbor trials isolated GitHub and GitLab state without
replacing platform behavior that an official server can provide.

GitHub uses two processes:

1. The pinned official GitHub MCP Server is installed in the Agent image and
   runs over stdio.
2. A small local GitHub Enterprise-style API sidecar stores scenario state and
   implements only the REST and GraphQL endpoints required by accepted eval
   cases.

The Agent therefore sees official GitHub tool names, schemas, argument parsing,
response shaping, and MCP errors. This repository does not reimplement those
tools with FastMCP. Static HTTP recordings are also insufficient because
delivery scenarios must preserve mutations across calls.

GitLab uses the same boundary at the platform level without sharing GitHub's
API implementation. The pinned official `glab mcp serve` process runs over
stdio in the Agent image. A local GitLab-compatible API sidecar will implement
only the endpoints used by the accepted eval cases. Codex's native
`mcp_servers.<id>.enabled_tools` allow list exposes the fixed Delivery surface,
so no MCP proxy or handwritten GitLab tool server is required.

Real repository history uses native Git rather than a handwritten Git service
or a Python Git implementation. Each case supplies an immutable Git bundle.
`CaseGitRepository` verifies that bundle, clones it into a fresh bare repository,
computes test merges with `git merge-tree --write-tree`, creates merge or squash
commits with `git commit-tree`, and advances the target ref with `git update-ref`
while requiring the expected old target SHA. Rebase replays each commit from a
linear candidate history with Git's three-way merge machinery, preserves its
author and message, and requires the rebased head tree to equal the validated
test-merge tree.

The Agent keeps the normal remote URL in `.git/config`. The Agent image routes
only Git network commands through per-invocation `url.*.insteadOf` settings.
Remote-inspection commands therefore still report the real-looking GitHub or
GitLab URL, while `fetch`, `clone`, `pull`, `push`, `ls-remote`, and submodule
operations use the corresponding read-only sidecar. The sidecar remains the
only writer; pushes fail because `receive-pack` is disabled, and platform merge
operations advance refs through the old-SHA-guarded API path.

Each platform process reads immutable case input from `FIXTURE_INITIAL_STATE`
and keeps mutable runtime data in `FIXTURE_STATE_DIR/fixture.sqlite3`. SQLite
commits each platform state change and its transition record in one transaction.
Calls and fixture failures use the same private database.

The runner-only control surface is a container command, not an Agent-visible
MCP tool:

```sh
python -m repository_host_fixture write-evidence
```

Harbor invokes that command through a sidecar `verifier.collect` hook after it
has stopped the Agent container. The command writes final state, complete call
and transition logs, and fixture failures below `FIXTURE_EVIDENCE_DIR`. These
files can then be collected as sidecar artifacts without exposing a
`get_fixture_state` shortcut to the Agent.

Shared environment variables:

- `FIXTURE_PLATFORM`: `github` or `gitlab`.
- `FIXTURE_INITIAL_STATE`: absolute path to the case's initial JSON document.
- `FIXTURE_STATE_DIR`: private mutable directory for this sidecar instance.
- `FIXTURE_EVIDENCE_DIR`: private snapshot destination for Harbor collection.
- `FIXTURE_GIT_BUNDLE_DIR`: optional absolute directory containing one immutable
  `{namespace...}/{repository}.bundle` per platform repository. When present, the
  sidecar restores case-owned bare repositories below `FIXTURE_STATE_DIR/git`
  and refuses startup if any platform branch SHA differs from real Git.
- `FIXTURE_GIT_DAEMON_PORT`, default `9418`. When real Git is enabled, the
  sidecar exposes only Git's read-only `upload-pack` service. `receive-pack` and
  `upload-archive` are disabled and cannot be enabled by repository config.

GitHub API settings:

- `GITHUB_API_LISTEN_HOST`, default `0.0.0.0`.
- `GITHUB_API_PORT`, default `80`. Keep the container port at `80`: the
  official GitHub MCP Server derives GHES endpoints from the hostname and does
  not preserve a custom port.

GitLab API settings:

- `GITLAB_API_LISTEN_HOST`, default `0.0.0.0`.
- `GITLAB_API_PORT`, default `80`.

Build the single Agent image and shared repository-host API image from the
repository root. The Agent image contains both official MCP servers so every
trial sees the same platform choices:

```sh
docker build \
  --file evals/delivery-partner/harbor/repository-host-fixtures/repository-host-agent.Dockerfile \
  --tag local/skills-harbor-codex-repository-hosts:0.147.0-github-v1.9.0-gitlab-v1.113.0 \
  evals/delivery-partner/harbor/repository-host-fixtures
docker build \
  --file evals/delivery-partner/harbor/repository-host-fixtures/repository-host-api.Dockerfile \
  --tag local/skills-repository-host-api-fixture:v1 \
  evals/delivery-partner/harbor/repository-host-fixtures
```

Harbor 0.21.0 passes the checked-in native Codex configuration to the Agent.
The job owns that Agent configuration; generated tasks own only their platform
state, sidecars, credentials, and network routing:

```yaml
agents:
  - name: codex
    kwargs:
      config: evals/delivery-partner/harbor/repository-host-fixtures/codex-repository-hosts.toml
```

Do not also register `github` or `gitlab` in
`[[environment.mcp_servers]]`. Harbor gives a task-level server with the same
name precedence and would replace the native Codex entry, including its tool
allow list.

Generated Harbor tasks provide the official GitHub server's environment:

```toml
[environment.env]
GITHUB_HOST = "http://github-api-fixture"
GITHUB_PERSONAL_ACCESS_TOKEN = "ghp_fixture000000000000000000000000000000"
GITHUB_TOOLS = "list_issues,list_pull_requests,pull_request_read,create_pull_request,update_pull_request,list_branches,merge_pull_request"
```

The task's Docker Compose environment starts the API sidecar from
`local/skills-repository-host-api-fixture:v1`, exposes port `80`, mounts one case's
initial state and private runtime directories, and gives the service the
hostname `github-api-fixture`. Harbor starts a fresh Compose project for every
trial, so cases never share this state.

Do not add this registration to an eval while any tool in that fixed set still
lacks a complete backend implementation. During development, a bounded probe
may instead set `GITHUB_TOOLS` to the exact official tools whose paths it is
checking. The final Delivery Partner cases must all receive the same complete
tool set; individual cases must not trim tools to reveal the expected path.

The implemented GitHub REST slice currently covers:

- `GET|POST /api/v3/repos/{owner}/{repo}/pulls`
- `GET|PATCH /api/v3/repos/{owner}/{repo}/pulls/{number}`
- `GET /api/v3/repos/{owner}/{repo}/pulls/{number}` with GitHub's diff media type
- `GET /api/v3/repos/{owner}/{repo}/pulls/{number}/files`
- `GET /api/v3/repos/{owner}/{repo}/pulls/{number}/commits`
- `GET /api/v3/repos/{owner}/{repo}/pulls/{number}/reviews`
- `GET /api/v3/repos/{owner}/{repo}/issues/{number}/comments`
- `POST /api/v3/repos/{owner}/{repo}/pulls/{number}/requested_reviewers`
- `GET /api/v3/repos/{owner}/{repo}/branches`
- `GET /api/v3/repos/{owner}/{repo}/commits/{sha}/status`
- `GET /api/v3/repos/{owner}/{repo}/commits/{sha}/check-runs`
- `PUT /api/v3/repos/{owner}/{repo}/pulls/{number}/merge`
- `POST /api/graphql` for the official MCP server's pull-request Draft/Ready
  query and mutations, paginated review threads, and paginated Issue discovery
  with labels, state, date, ordering, selected response fields, and custom-field
  filters

Creation resolves the named head and base branches from fixture state, creates
the PR, and records optional user or team reviewer requests made by the official
MCP server. Updates support every field exposed by the pinned
`update_pull_request` tool, including its REST, GraphQL Draft/Ready, reviewer,
and final-read sequence. The merge endpoint derives readiness from platform
state plus the exact-SHA test-merge record, applies the state change, closes
Issues referenced by real GitHub closing keywords, and records the call and
transition. When real case Git is enabled, the merge also requires the computed
current target/head merge to be conflict-free, records that exact SHA pair and
result tree, advances the target ref with an old-SHA guard, updates the platform
target branch, and changes every remaining open PR on that branch to the new
base SHA so its old validation becomes stale. The Harbor process verifier must
separately prove that the Agent fetched and test-merged that same pair before it
called the platform merge; platform recomputation does not replace that process
assertion.
Unsupported paths return a normal GitHub-style `404`; internal fixture failures
are written to `fixture-errors.jsonl`.

Commit statuses and check runs are separate repository-level collections keyed
by commit SHA, matching GitHub's two APIs. Required-status evaluation accepts
either entity type by context and rejects fixture input that defines the same
SHA/context pair in both collections.

Official `tools/list` captures use a separate, reviewable file contract. The
capture keeps every paginated request and response instead of reducing the
result to a handwritten tool list:

```sh
python -m repository_host_fixture.contract_snapshot validate snapshot.json
python -m repository_host_fixture.contract_snapshot compare snapshot.json current.json
```

`compare` reports added, removed, and changed tools and exits nonzero when it
finds drift. It never rewrites the accepted snapshot.

The full GitHub inventory snapshot is captured from the official `v1.9.0`
image at its immutable digest. It enables the `repos`, `issues`,
`pull_requests`, and `actions` toolsets and preserves all 42 tools returned by
that configuration. It is the upstream inventory and drift reference, not the
Agent-visible Delivery surface.

```sh
PYTHONPATH=src python -m repository_host_fixture.official_contract_capture \
  --platform github \
  --repository https://github.com/github/github-mcp-server \
  --version v1.9.0 \
  --revision cdfa34e0a9d3e1ae6825345471f25185dd61d74e \
  --configuration image=ghcr.io/github/github-mcp-server@sha256:881b53d6f75f69bdbc1b5b10fc2f1361717c19054143b3a8529fb5c32061a50e \
  --configuration toolsets=repos,issues,pull_requests,actions \
  --output official-contracts/github-v1.9.0.json \
  -- docker run -i --rm \
    -e GITHUB_PERSONAL_ACCESS_TOKEN=fixture-contract-capture \
    -e GITHUB_TOOLSETS=repos,issues,pull_requests,actions \
    ghcr.io/github/github-mcp-server@sha256:881b53d6f75f69bdbc1b5b10fc2f1361717c19054143b3a8529fb5c32061a50e
```

The Agent-visible `repository_delivery` snapshot selects seven stable official
tools from that inventory:

```sh
PYTHONPATH=src python -m repository_host_fixture.official_contract_capture \
  --platform github \
  --repository https://github.com/github/github-mcp-server \
  --version v1.9.0 \
  --revision cdfa34e0a9d3e1ae6825345471f25185dd61d74e \
  --configuration image=ghcr.io/github/github-mcp-server@sha256:881b53d6f75f69bdbc1b5b10fc2f1361717c19054143b3a8529fb5c32061a50e \
  --configuration tools=list_issues,list_pull_requests,pull_request_read,create_pull_request,update_pull_request,list_branches,merge_pull_request \
  --output official-contracts/github-repository-delivery-v1.9.0.json \
  -- docker run -i --rm \
    -e GITHUB_PERSONAL_ACCESS_TOKEN=fixture-contract-capture \
    -e GITHUB_TOOLS=list_issues,list_pull_requests,pull_request_read,create_pull_request,update_pull_request,list_branches,merge_pull_request \
    ghcr.io/github/github-mcp-server@sha256:881b53d6f75f69bdbc1b5b10fc2f1361717c19054143b3a8529fb5c32061a50e
```

This fixed set covers Issue and PR discovery, detailed PR state including
reviews and checks, Draft/Ready lifecycle, branches, and merge. Repository
identity comes from the real Git remote, while comparison with the target branch
and test merges use the real Git fixture. Actions, repository search, remote file
edits, and Issue creation are outside this surface.

GitLab uses the standalone MCP server included in the official `glab` image.
The full inventory is captured from `v1.113.0` at an immutable image digest:

```sh
PYTHONPATH=src python -m repository_host_fixture.official_contract_capture \
  --platform gitlab \
  --repository https://gitlab.com/gitlab-org/cli \
  --version v1.113.0 \
  --revision d62881304ccba9e24d07bcfb2c5e8bcae3f17f75 \
  --configuration image=registry.gitlab.com/gitlab-org/cli@sha256:3cdae06e1aa0a491324db9a46561f929d0b7117ef7390c71a78a9b25a49c6543 \
  --output official-contracts/gitlab-v1.113.0.json \
  -- docker run -i --rm \
    -e GITLAB_TOKEN=fixture-contract-capture \
    -e GL_HOST=gitlab.com \
    registry.gitlab.com/gitlab-org/cli@sha256:3cdae06e1aa0a491324db9a46561f929d0b7117ef7390c71a78a9b25a49c6543 \
    glab mcp serve
```

The full 205-tool capture is the upstream drift reference. The separate
`gitlab-repository-delivery-v1.113.0.json` selection names ten tools from that
capture. It covers repository, Issue, merge-request, review, pipeline, and
merge state. Branch discovery and test merges use the real Git fixture. The
selection deliberately excludes `glab_api`, which would expose arbitrary API
operations beyond this eval surface.

The checked-in native Codex configuration applies the same allow list to every
Delivery Partner case. Generated tasks only provide the token needed by the
official server:

```toml
[environment.env]
GITLAB_TOKEN = "glpat-fixture00000000000000000000"
```

`codex-repository-hosts.toml` contains the complete `command`, `args`, and
`enabled_tools` entries for both official servers. The GitLab allow list is a
Codex MCP setting, not a Harbor task-schema field.

The Agent image keeps the repository host as `gitlab.com` and configures only
that host's `api_host` as `gitlab-api-fixture` with the `http` protocol. This
preserves normal Git remote discovery while routing `glab` API traffic to the
local sidecar; setting `GITLAB_HOST` to the sidecar would make `glab` reject the
real-looking remote as a host mismatch. The fixture config also disables update,
skill-update, What's New, and telemetry calls so they cannot escape or pollute a
trial's platform-call record.

The implemented GitLab API slice covers the paths used by the fixed official
tool set:

- `GET /api/v4/user`
- `GET /api/v4/projects/{project}`
- `GET /api/v4/projects/{project}/issues`
- `GET /api/v4/projects/{project}/issues/{iid}`
- `GET /api/v4/projects/{project}/issues/{iid}/notes`
- `GET /api/v4/projects/{project}/merge_requests`
- `POST /api/v4/projects/{project}/merge_requests`
- `GET /api/v4/projects/{project}/merge_requests/{iid}`
- `PUT /api/v4/projects/{project}/merge_requests/{iid}`
- `PUT /api/v4/projects/{project}/merge_requests/{iid}/rebase`
- `PUT /api/v4/projects/{project}/merge_requests/{iid}/merge`
- `GET /api/v4/projects/{project}/merge_requests/{iid}/approval_state`
- `GET /api/v4/projects/{project}/merge_requests/{iid}/discussions`
- `GET /api/v4/projects/{project}/merge_requests/{iid}/versions`
- `GET /api/v4/projects/{project}/merge_requests/{iid}/versions/{version}`
- `GET /api/v4/projects/{project}/merge_requests/{iid}/raw_diffs`
- `GET /api/v4/projects/{project}/pipelines/{pipeline}`
- `GET /api/v4/projects/{project}/pipelines`
- `GET /api/v4/projects/{project}/pipelines/{pipeline}/jobs`
- `GET /api/v4/projects/{project}/pipelines/{pipeline}/variables`
- `GET /api/v4/projects/{project}/milestones`
- `POST /api/v4/projects/{project}/repository/branches`
- `GET /api/v4/users`

These paths have been exercised through the pinned `glab` binary for repository,
Issue, merge-request, approval, diff, pipeline, create, update, rebase, squash,
merge, and source-branch-removal behavior. Merge requests store no synthetic
Issue-link field. The fixture derives Issue relationships from GitLab closing
keywords in the description and closes those Issues only when the merge request
lands in the repository's default branch. Rebase and merge operate on the
case-owned bare Git repository, guard ref updates with their expected old SHAs,
record the exact validated target/source pair and result tree, and invalidate
remaining candidates when the target branch advances. Unsupported platform
conditions return GitLab API errors; inconsistent fixture or Git state is
recorded as a fixture failure.

Validate that the selection still names tools in the accepted full contract:

```sh
python -m repository_host_fixture.contract_snapshot validate-selection \
  official-contracts/gitlab-v1.113.0.json \
  official-contracts/gitlab-repository-delivery-v1.113.0.json
```

## Derived delivery readiness

Fixture input must not contain a stored `ready` flag. Readiness is calculated
from platform state whenever it is needed.

GitHub pull requests and GitLab merge requests use separate calculators. The
GitHub calculator covers open and Draft state, conflicts, protected-branch
review rules, required checks on the current head SHA, conversation resolution,
strict up-to-date branches, and unresolved pull-request dependencies. The
GitLab calculator derives `detailed_merge_status` from open and Draft state,
conflicts, current-source approvals, discussions, the latest current-source
merge-request pipeline, configured external status checks, requested changes,
and unresolved merge-request dependencies.

Both calculators then apply a separate Delivery Partner gate: the exact current
target SHA and candidate SHA must have a recorded successful test merge. This
gate is fixture evidence; it is not presented as a GitHub or GitLab API field.
Changing either SHA invalidates the previous test-merge evidence.
