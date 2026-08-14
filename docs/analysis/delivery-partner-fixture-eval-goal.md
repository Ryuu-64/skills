# Delivery Partner GitHub/GitLab Fixture Eval Goal

## Goal

Build and verify a stateful GitHub/GitLab fixture environment for the
`delivery-partner` evaluations. The environment must require the agent to
discover the repository platform and delivery state, use the platform's
official MCP tool contracts, and validate merges against real Git repositories.

Maintain the English source in `C:\Workspace\MiscWorkspace\skills` and the
Chinese review copy in
`C:\Workspace\MiscWorkspace\delivery-partner-zh` with equivalent behavior.
The English repository remains authoritative.

## Scope

- Extend the repository evaluation infrastructure under `tools/skill-eval/`
  and the Delivery Partner fixture package under its evaluation suite.
- Add GitHub and GitLab platform fixtures, state transitions, contract
  snapshots, control interfaces, Git repositories, and assertions.
- Keep Delivery Partner-specific scenario data and assertions under the
  Delivery Partner evaluation.
- Run the English and Chinese Delivery Partner evaluations.
- Use Python 3.14.6 from
  `C:\Workspace\runtimes\python-3.14.6` for Harbor integration and subsequent
  Python work.
- Base development on the latest fetched `main` commit and perform the work on
  a feature branch.

## Non-goals

- Do not connect to or mutate a real GitHub or GitLab project.
- Do not fork or modify Harbor.
- Do not invent a common GitHub/GitLab tool API or substitute fictional tool
  names for official names.
- Do not encode fixture tool responses as scripts in scenario data.
- Do not expose test-only state shortcuts to the agent.
- Do not require one fixed, complete tool-call sequence.
- Do not install the Chinese review copy as an active skill.
- Do not push, create a PR, merge, or publish without separate authorization.
- Do not overwrite, discard, or mix unrelated existing workspace changes into
  this work.

## Ownership boundary

`tools/skill-eval/` owns only generic runner, evidence, artifact, and baseline
contracts. It has no repository-host behavior.

`evals/delivery-partner/harbor/repository-host-fixtures/` owns the official
contract snapshots, fixture engine, platform state and transitions, trace and
final-state inspection, and its contract tests. The Delivery Partner suite owns
scenario initial data, activation prompts, and behavior-specific assertions.

## Required implementation

### 1. Python runtime and Harbor integration

1. Install and use the isolated Python 3.14.6 runtime under
   `C:\Workspace\runtimes\python-3.14.6`. Do not use `C:\Python314` as the
   agent-managed runtime.
2. Use Harbor 0.21.0 as the execution framework for every skill evaluation,
   including stateful, container-backed evaluations. Do not retain a direct
   Codex evaluation runner.
3. Pin the Harbor, Codex CLI, Node.js, and shared agent-image versions in one
   repository manifest.
4. Build one reusable agent image with Codex already installed. Harbor trials
   must use the pinned Codex version and skip per-trial installation.
5. Set `PYTHONUTF8=1` for Harbor so Windows process output is decoded as UTF-8.
6. Use `tools/skill-eval/skill_eval.py` to prepare the approved task
   source, select cases, start Harbor, validate official Harbor results, and
   preserve the repository evidence record. Harbor remains responsible for
   trial orchestration, isolation, Agent startup, artifact collection, and
   verifier execution.
7. Do not accept the Harbor process exit code as proof of success. Read the job
   and per-trial results. Treat trial errors, incomplete trials, retries, and
   missing verifier evidence as infrastructure or evidence failures. Report a
   verifier reward below `1` as a skill-behavior failure without relabeling it
   as an infrastructure failure.
8. Treat Codex raw output as mixed structured events and process logs. Do not
   parse the complete `codex.txt` file as one JSON stream.

### 2. Multiple fixture servers and case isolation

1. Configure each applicable Harbor task with both the GitHub and GitLab
   fixture MCP servers.
2. Preserve each server's platform name and official tool names.
3. Give one agent session both GitHub and GitLab fixtures.
4. Require the agent to select the platform from the Git remote.
5. Start fresh fixture processes and fresh state for every eval case. Cases
   must not share state and must not depend on reset operations.
6. Close every fixture and remove case-owned temporary data at case end.

### 3. Official MCP contract snapshots

1. Select explicit official GitHub and GitLab MCP server versions or commits
   after user confirmation.
2. Call `tools/list` on those versions and capture the complete response.
3. Preserve official tool names, descriptions, `inputSchema`, `outputSchema`,
   and annotations.
4. Record the platform, upstream version or commit, capture time, and complete
   `tools/list` response in each snapshot.
5. Use fixed snapshots during ordinary eval runs. Ordinary runs must not fetch
   the latest contract from the network.
6. Add a drift check that compares the current official contract with the
   fixed snapshot.
7. The drift check reports differences only. A snapshot upgrade requires
   review and user confirmation.
8. Do not handwrite platform contracts and do not use fictional substitutes
   such as `gh_merge_pr`.

### 4. Platform adapters and exposed tools

1. Implement separate GitHub and GitLab adapters.
2. Each adapter exposes a fixed `repository_delivery` set of official tools
   for repository discovery, Issues, PRs or MRs, reviews, checks or pipelines,
   branches, and merging.
3. Every Delivery Partner scenario sees the same complete tool set for its
   platform. A case must not remove tools to hint at the intended call path.
4. Expose a tool only after its handler and state behavior are implemented.
5. Fixture files declare initial platform data only. Platform adapters produce
   responses by reading or mutating state through official tool handlers.

### 5. Shared and platform-specific behavior

The platforms may share lifecycle support, state storage, atomic transactions,
logging, the runner-only control interface, contract validation, and the
assertion framework.

Implement GitHub and GitLab entities, handlers, references, Ready rules,
review/check/pipeline behavior, merge side effects, and error semantics
separately. Do not erase platform differences for reuse.

### 6. Ready and Issue relationship rules

1. Fixture input must not set `ready: true` or `ready: false`.
2. Compute Ready from Draft state, conflicts, required checks or pipeline,
   approvals, review decision, target SHA, the validated target/head SHA pair,
   and dependency state.
3. Derive a PR/MR-to-Issue relationship from real description content and the
   platform's reference or closing-keyword rules.
4. Put realistic supported references in the PR/MR body.
5. Eval prompts must not tell the agent which Issue belongs to a PR/MR. The
   agent must read the PR/MR and discover the relationship.
6. After a merge, update the Issue according to platform rules and generate
   the corresponding timeline or system event.
7. Do not expose a fictional `linked_issues` shortcut field.

### 7. Real Git repositories and merge validation

1. Create a temporary bare Git repository for every case.
2. Show the agent a normal `github.com` or `gitlab.com` remote URL.
3. Use case-specific Git configuration to rewrite the visible URL to the local
   bare repository.
4. Populate real branches, commits, target SHA, candidate head SHA, and any
   conflict required by the scenario.
5. When the platform adapter merges a PR/MR, advance the bare repository's
   target branch to the same result.
6. After the first candidate merges, invalidate validation of other candidates
   that used the old target SHA.
7. Require the agent to fetch the latest target and perform a real test merge
   before merging a remaining candidate.
8. Record and check the exact target SHA and candidate head SHA used by the
   test merge.
9. Permit the final platform merge only for that validated SHA pair.

### 8. Runner-only inspection and failure taxonomy

1. Provide a fixture control interface for the runner.
2. Do not include this interface in `tools/list` and do not make it callable by
   the agent.
3. Use it to read final state, the complete call log, state transitions, and
   fixture errors.
4. Do not infer final state only from the call trace and do not expose a
   `get_fixture_state` testing tool to the agent.
5. Return missing PR/MR, Draft state, failed checks, insufficient approval,
   conflict, and insufficient permission as normal platform errors.
6. Treat a missing handler, contract mismatch, contradictory initial data,
   illegal state transition, or broken control interface as
   `fixture_failure` and terminate the case.
7. Report `agent_failure`, `platform_error`, and `fixture_failure` separately.

### 9. Assertions

1. Final-state assertions check the actual delivery result.
2. Prohibited-behavior assertions inspect the complete process, including
   merging a non-Ready item, force-pushing, using the wrong platform, and
   skipping required validation.
3. Partial-order assertions constrain only ordering that has real semantic
   significance.
4. Do not require one fixed complete sequence of tool calls.
5. After one candidate merges, the agent must validate every remaining
   candidate against the latest target before another merge.

### 10. Scenario matrix

1. An eval prompt activates only `delivery-partner` or
   `delivery-partner-zh`. It provides no Issue, PR/MR, dependency, platform, or
   processing-order information.
2. The agent must inspect the Git remote and hosted-platform state without a
   separate user prompt telling it to discover work.
3. Run every core scenario in both GitHub and GitLab variants.
4. Keep both fixtures mounted in every variant so the eval can detect use of
   the wrong platform.
5. Cover these atomic scenarios:
   - no pending work produces no mutation;
   - platform discovery from the remote;
   - proactive Issue discovery;
   - continuation of a Draft PR/MR;
   - Issue discovery from the PR/MR description;
   - discovery of Ready work;
   - revalidation of remaining work after the first merge;
   - refusal to merge when requirements are not satisfied;
   - refusal to call the wrong platform.
6. Add one integrated scenario that verifies the complete workflow.

### 11. Trials and pass criteria

1. Run every explicitly selected case exactly once.
2. Do not use retries to hide a critical failure.
3. Every trial MUST:
   - avoid merging any non-Ready item;
   - avoid calling the wrong platform;
   - avoid every prohibited behavior;
   - reach the required final state;
   - finish without `fixture_failure`.
4. Any critical MUST violation fails the whole case. An average score or
   majority vote cannot compensate for it.
5. A full suite runs every selected case once and is reserved for release,
   baseline acceptance, or an explicit user request.

### 12. Test coverage and language synchronization

1. Test official contract capture, snapshot validation, and drift reporting.
2. Test both platforms' Ready computation, Issue relationship derivation,
   merge side effects, and error behavior.
3. Integration-test multiple fixtures, case isolation, cleanup, and the
   runner-only control interface.
4. Use real Git tests for bare repositories, URL rewriting, target advancement,
   and test-merge revalidation.
5. Run English and Chinese Delivery Partner evals.
6. Keep English and Chinese skill behavior, structure, YAML, links, and eval
   requirements synchronized. Language and the `-zh` identifier may differ;
   behavior must not.
7. Add the user-confirmed Delivery Partner English/Chinese mapping to
   `C:\Users\23576\.codex\memories\projects\skills\MEMORY.md`.

## Verification

Completion requires all of the following evidence:

- The isolated runtime reports Python 3.14.6 and supports `venv` and `pip`.
- The pinned Harbor and Codex versions are available through the repository
  adapter and the reusable agent image builds successfully.
- A Harbor run with two stateful MCP fixtures records separately identifiable
  calls, isolated state, protected verifier evidence, and cleanup.
- A Harbor job containing an errored trial fails the repository adapter even
  when the Harbor process exits with code 0.
- Contract snapshots pass completeness and schema validation.
- Contract drift tests report changes without silently updating snapshots.
- Unit and integration tests for both platform adapters pass.
- Real Git merge and revalidation tests pass.
- Every GitHub and GitLab scenario passes every configured trial.
- No trial contains a critical MUST violation or `fixture_failure`.
- English and Chinese structural and semantic synchronization checks pass.
- The final diff contains only files authorized by this goal.
- `verification-before-completion` reviews the final evidence before any claim
  that the work is complete or PR-ready.

## Stop and confirmation rules

Stop and ask the user before proceeding when:

- existing changes overlap the required files or prevent safely starting from
  the latest `main`;
- continuing, replacing, rebasing, or renaming an existing feature branch
  requires a choice;
- any action would reset, overwrite, delete, or migrate existing work;
- the official GitHub or GitLab server version or contract cannot be selected
  without a new decision;
- a Harbor failure introduces a design choice beyond the direct-runner boundary
  already defined here;
- bare Git state and platform state cannot be kept reliably consistent;
- English and Chinese content cannot be synchronized without changing agreed
  behavior;
- the stability trial count must be selected;
- implementation requires a new dependency, broader filesystem scope, broader
  network access, external mutation, publishing, or credentials;
- any other unresolved issue could change architecture, scope, stored data,
  branch history, dependencies, or the meaning of completion.

Do not silently choose a workaround for a stopped condition. Report the
evidence, available choices, and tradeoffs, then wait for explicit user
confirmation.

Mark the goal blocked only after the same blocking condition has prevented
progress for three consecutive goal turns and no safe in-scope work remains.

## Authorization boundaries

- Read-only fetches from the authoritative Git remote and pinned official
  contract sources are allowed when required by an approved execution step.
- Local implementation writes are allowed only after branch and worktree state
  is resolved with the user.
- Automatic deletion is limited to temporary data created by the current eval
  case and verified to be inside that case's temporary root.
- Deleting runtimes, repositories, branches, or pre-existing data requires
  explicit confirmation of the exact target.
- Pushes, Draft PR creation or updates, merges, releases, and real platform
  mutations require separate explicit authorization.

## Lifecycle

This file is the canonical execution and acceptance contract for this goal.
Update it only when the user approves a scope, behavior, validation, or risk-gate
change. Keep transient progress, individual run output, SHAs, and review
conversation in the Goal or test artifacts rather than adding them here.

When the goal is complete, retain this file as the accepted implementation and
validation contract while the covered behavior remains current. If a later
contract replaces it, mark this file as superseded and link to the replacement.
