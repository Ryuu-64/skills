# Repository host fixtures

This image is the shared process foundation for stateful GitHub and GitLab
Harbor sidecars. It deliberately exposes no platform tools yet. A tool is added
only after its pinned official contract and complete platform handler exist.

FastMCP is installed only inside this image and is pinned exactly in
`requirements.txt`. The fixture process reads immutable case input from
`FIXTURE_INITIAL_STATE`, keeps mutable runtime data under `FIXTURE_STATE_DIR`,
and serves MCP over streamable HTTP.

The runner-only control surface is a container command, not an MCP tool:

```sh
python -m repository_host_fixture write-evidence
```

Harbor invokes that command through a sidecar `verifier.collect` hook after it
has stopped the Agent container. The command writes final state, complete call
and transition logs, and fixture failures below `FIXTURE_EVIDENCE_DIR`. These
files can then be collected as sidecar artifacts without exposing a
`get_fixture_state` shortcut to the Agent.

The image uses the full `fastmcp` distribution because this process defines
and runs servers. FastMCP documents `fastmcp-slim` as client-only, so it is not
a valid replacement here. The image's transitive-license inventory must still
be reviewed before release; the Apache-2.0 license of FastMCP alone does not
describe every transitive package.

Required environment variables:

- `FIXTURE_PLATFORM`: `github` or `gitlab`.
- `FIXTURE_INITIAL_STATE`: absolute path to the case's initial JSON document.
- `FIXTURE_STATE_DIR`: private mutable directory for this sidecar instance.
- `FIXTURE_EVIDENCE_DIR`: private snapshot destination for Harbor collection.

Optional server settings:

- `FIXTURE_HOST`, default `0.0.0.0`.
- `FIXTURE_PORT`, default `8000`.

Official `tools/list` captures use a separate, reviewable file contract. The
capture keeps every paginated request and response instead of reducing the
result to a handwritten tool list:

```sh
python -m repository_host_fixture.contract_snapshot validate snapshot.json
python -m repository_host_fixture.contract_snapshot compare snapshot.json current.json
```

`compare` reports added, removed, and changed tools and exits nonzero when it
finds drift. It never rewrites the accepted snapshot.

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
