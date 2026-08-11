# Harbor Eval Disposition Audit

## Status

The disposition model in this document has been accepted and remains the
canonical artifact-boundary record. Current per-skill progress and the execution
procedure live in
[`harbor-eval-migration-ledger.md`](harbor-eval-migration-ledger.md). No
disposition in this document authorizes a deletion before the per-skill
migration gate passes.

Evidence was first collected on branch `feat/harbor-eval-integration` at base
commit `7de0ae8`. The branch is now based on `main` commit `cb4ffe5`. The initial
audit found 31 root evaluation suites, 24 custom `runner.py` files, 7 suites
using the shared runner, and 22 runner-specific unit test files. Code-naming is
the first completed runner migration, leaving 23 custom runners to convert one
skill at a time.

## Decision meanings

- **REMOVE AFTER MIGRATION**: Harbor or RewardKit owns the responsibility. The
  file stays until its last caller has migrated.
- **RETAIN**: the repository owns the responsibility. Harbor does not provide
  it.
- **SPLIT / ADAPT**: the file mixes the two responsibilities. Remove the
  Harbor-owned part and preserve the repository-owned part under a suitable
  interface.
- **MIGRATE CONTENT, THEN REMOVE SOURCE**: the behavior or data remains, but
  Harbor's native task layout becomes its canonical representation.

## Shared evaluation infrastructure

| Artifact | Decision | Evidence and required result |
| --- | --- | --- |
| `skill-writing/scripts/run_skill_eval.py` | REMOVE AFTER MIGRATION | It is an entry point for the repository's direct Codex runner. Harbor becomes the only execution environment. |
| `skill-writing/scripts/eval_runner/` | REMOVE AFTER MIGRATION | It launches target and grader calls, schedules runs, assembles execution ledgers, and writes old raw reports. Harbor and RewardKit own those operations. |
| `evals/runner_support.py` | REMOVE AFTER MIGRATION | It is only a compatibility facade for old per-skill runners. |
| `evals/model_grading.py` | REMOVE AFTER MIGRATION | It is only a compatibility facade for old per-skill runners. |
| `evals/trace_evidence.py` | REMOVE AFTER MIGRATION | It is only a compatibility facade for old per-skill runners. |
| `skill-writing/scripts/runner_support.py` | SPLIT / ADAPT | Delete Codex CLI arguments, process launch/kill, staging, concurrency, JSONL parsing, retry, and old report writing. Preserve or relocate repository-owned hashing, atomic file operations, case/baseline identity, and other callers required by programmatic validation. |
| `skill-writing/scripts/model_grading.py` | SPLIT / ADAPT | Delete direct grader-model execution and generic grader orchestration after RewardKit migration. Preserve the accepted semantic assertions, calibration fixtures, and fail-closed calibration policy by expressing them through RewardKit criteria and repository validation. |
| `skill-writing/scripts/trace_evidence.py` | SPLIT / ADAPT | RewardKit exposes the trajectory but does not decide repository-specific facts such as whether a required file was successfully read. Preserve those deterministic interpretations, adapt them to Harbor trajectory input, and remove old direct-runner process dependencies. |
| `skill-writing/scripts/check_harbor_results.py` | REMOVED | The Harbor evidence adapter now checks official job/trial completeness and separately preserves skill rewards. The old script duplicated that read and incorrectly required every reward to pass. |
| `skill-writing/harbor/codex-agent/Dockerfile` | RETAIN | This pins the reusable Codex agent environment and avoids installing Codex for every trial. |
| `evals/code-naming/harbor/` | RETAIN | Its native Harbor layout represents all 11 legacy cases. Complete Harbor evidence was converted while preserving three skill-behavior failures, so the duplicate legacy runner, case file, and runner-only test were removed. |

## Contracts, baselines, artifacts, and repository validation

| Artifact | Decision | Evidence and required result |
| --- | --- | --- |
| `skill-writing/scripts/baseline_contract.py` | SPLIT / ADAPT | `skill-writing` still owns baseline acceptance and promotion. Replace direct-runner paths and support-file hashes with Harbor task-set, verifier, skill, model, and artifact identities. |
| `skill-writing/scripts/artifact_contract.py` | SPLIT / ADAPT | Preserve tamper-resistant snapshot, hash, trial, assertion, and calibration evidence checks. Remove assumptions about the old JSONL report, execution ledger, and direct runner. Read Harbor results and collected artifacts instead. |
| `skill-writing/scripts/skill_eval.py` | SPLIT / ADAPT | Keep programmatic repository and baseline validation. Replace `run` execution through the old runner with native Harbor jobs and the repository result gate. |
| `skill-writing/scripts/migrate_baselines.py` | RETAIN / ADAPT ONLY IF SCHEMA CHANGES | Historical evidence migration remains repository governance. |
| `skill-writing/scripts/promote_baseline.py` | RETAIN / ADAPT ONLY IF SCHEMA CHANGES | Harbor does not decide which attempt becomes the accepted current baseline. |
| `skill-writing/scripts/validate_baselines.py` | RETAIN / ADAPT ONLY IF SCHEMA CHANGES | Harbor does not validate repository baseline lifecycle rules. |
| `skill-writing/scripts/validate_skill.py` and `skill-writing/scripts/skill_validation/` | RETAIN | They validate skill and eval contracts without launching behavior trials. |
| `skill-writing/scripts/file_hashing.py` | RETAIN | Content identity is repository-owned and used outside trial orchestration. |
| `skill-writing/scripts/runtime_contract.py` | SPLIT / ADAPT | Keep checks for the pinned repository Harbor/Codex environment; remove requirements that exist only for the legacy direct runner. |
| `skill-writing/scripts/requirements.txt` | SPLIT / ADAPT | Keep dependencies used by retained program checks and Harbor integration; remove dependencies used only by deleted execution or grading code. |
| `skill-writing/references/validation.md` | SPLIT / ADAPT | Replace the legacy runner protocol with Harbor/RewardKit evidence rules while retaining critical fail/unknown, calibration, acceptance, and baseline gates. |
| `skill-writing/references/baselines.md` | SPLIT / ADAPT | Preserve baseline ownership and lifecycle; replace the claim that `evals/<skill>/runner.py` produces evidence. |
| `docs/testing.md` | SPLIT / ADAPT | Preserve repository test entry points and reporting rules; update behavior commands and evidence descriptions to Harbor. |

## Per-skill artifacts

The following decision applies separately to every suite. A suite is changed
only after its own old-to-new mapping and Harbor verification are accepted.

| Artifact pattern | Decision | Rule |
| --- | --- | --- |
| `evals/<skill>/cases.yaml` | MIGRATE CONTENT, THEN REMOVE SOURCE | Prompts, case IDs, critical flags, activation expectations, assertion statements, and grader ownership move to native Harbor task and verifier files. Do not keep two editable case definitions. |
| `evals/<skill>/fixtures/**` | MIGRATE CONTENT, THEN REMOVE SOURCE | Move required initial files or state into the Harbor task environment or verifier-owned fixture data. Preserve semantics and isolation. |
| `evals/<skill>/runner.py` | REMOVE AFTER THAT SKILL MIGRATES | Delete only after every old case/assertion has a verified Harbor equivalent. |
| `tests/<skill>/test_runner.py` | REMOVE OR MIGRATE AFTER THAT SKILL MIGRATES | Delete tests that only test the old runner. Move repository-specific verifier, fixture, or state-transition tests to the retained Harbor/verifier test owner. |
| `evals/<skill>/baselines/current.yaml` | RETAIN AND ADAPT | Preserve the accepted baseline lifecycle, but bind it to Harbor task/verifier/artifact identities. |
| `evals/<skill>/baselines/latest-attempt.yaml` | RETAIN AND ADAPT | Harbor result conversion becomes its producer. |
| `evals/<skill>/baselines/legacy/**` | RETAIN READ-ONLY | Historical evidence is not an execution duplicate. |
| `evals/<skill>/artifacts/**` | RETAIN AS IGNORED RUN OUTPUT | Harbor owns collection; repository rules own retention and baseline references. |

## Custom runner removal manifest

The code-naming runner has migrated and was removed. Each of these remaining 23
files is **REMOVE AFTER THAT SKILL MIGRATES**:

- `evals/article-writing/runner.py`
- `evals/browser-qa/runner.py`
- `evals/caveman/runner.py`
- `evals/code-comments/runner.py`
- `evals/codex-finishing-development-branch/runner.py`
- `evals/codex-memories-maintenance/runner.py`
- `evals/codex-task-create/runner.py`
- `evals/conventional-commits/runner.py`
- `evals/docs-audit/runner.py`
- `evals/durable-context-sync/runner.py`
- `evals/durable-docs-writing/runner.py`
- `evals/grill/runner.py`
- `evals/handoff/runner.py`
- `evals/improve-codebase-architecture/runner.py`
- `evals/memory-maintenance/runner.py`
- `evals/plain-language/runner.py`
- `evals/premise-audit/runner.py`
- `evals/research/runner.py`
- `evals/review-server-side-change-risk/runner.py`
- `evals/skill-lifecycle-sync/runner.py`
- `evals/skill-writing/runner.py`
- `evals/verification-before-completion/runner.py`
- `evals/zoom-out/runner.py`

The six remaining suites currently routed through the shared runner have no per-skill
runner to delete, but their `cases.yaml` content still must migrate before the
shared runner can be removed:

- `codex-task-manage`
- `codex-task-write-review-loop`
- `delivery-partner`
- `diagnose`
- `product-partner`
- `tdd`

## Migration order proposal

The user confirms each skill before implementation. The order below minimizes
the number of new mechanisms introduced at once; it is not authorization to
run the full list automatically.

1. **code-naming** — finish the existing Harbor pilot and prove a complete
   custom-runner migration, including deterministic activation and model
   criteria.
2. **goal-framer** — migrated to one native Harbor task without a custom runner.
3. **codex-task-write-review-loop** — one shared-runner case with mixed
   deterministic/model evidence.
4. **codex-task-manage**, **tdd**, **diagnose** — remaining small shared-runner
   suites before deleting shared-engine assumptions.
5. **article-writing**, **verification-before-completion**, **grill** — establish
   deterministic and routing-heavy custom-runner patterns.
6. **code-comments**, **premise-audit**, **browser-qa**, **caveman**,
   **handoff**, **review-server-side-change-risk**, **codex-task-create**,
   **codex-finishing-development-branch**, **skill-lifecycle-sync** — ordinary
   mixed deterministic/model suites.
7. **zoom-out**, **improve-codebase-architecture**, **research** — workspace,
   fixture, and human-evidence variants.
8. **memory-maintenance**, **codex-memories-maintenance** — memory-store and
   filesystem side effects.
9. **durable-docs-writing**, **durable-context-sync**, **docs-audit**,
   **conventional-commits**, **plain-language**, **skill-writing** — large or
   highly specialized runners and validation protocols.
10. **product-partner** — large shared suite and adjacency behavior.
11. **delivery-partner** — migrate with the separately required GitHub,
    GitLab, official MCP contract, stateful fixture, and real Git work. If
    Delivery Partner priority outweighs migration-risk ordering, move it after
    step 4, but do not weaken its fixture requirements.

## First proposed migration gate: code-naming

The code-naming migration used the following gate before deleting
`evals/code-naming/runner.py` and `tests/code-naming/test_runner.py`:

1. All 11 existing cases and all 17 assertions have a documented native Harbor
   task/RewardKit mapping.
2. The five deterministic activation assertions use trajectory evidence.
3. The twelve semantic assertions use RewardKit model/agent criteria with the
   repository's accepted calibration and fail-closed policy.
4. The Harbor job runs every selected case exactly once, without retries masking failure.
5. The evidence adapter records every required reward and preserves failed or
   unknown assertions without treating them as infrastructure failure.
6. Baseline and artifact conversion for this suite is proven before its old
   accepted baseline is changed.
7. Only then are the code-naming old runner and runner-only tests deleted.
   Skill behavior does not have to pass for the execution system to migrate.

## Goal-framer migration constraint

The `goal-framer` Harbor migration is behavior-preserving. The existing
`preserves-goal-contract` assertion checks, as one all-or-nothing model-graded
claim, whether the `create_goal.objective` value remains self-contained and
retains four distinct parts of the requested contract:

- the requested scope and data constraints;
- explicit non-goals;
- verification requirements;
- stop conditions.

This is a composite assertion: one missing part fails the whole assertion, and
the result does not independently identify which part was lost. The Harbor
migration must preserve the assertion unchanged; it must not split, rename,
add, or remove assertions as part of the runner migration.

After the Harbor migration, a separately reviewed follow-up must split
`preserves-goal-contract` into independently reported atomic assertions for
scope, non-goals, verification, and stop conditions. The exact assertion IDs
and rubrics remain undecided until that follow-up is confirmed.

The migration uses Codex's native `create_goal` inside an isolated Harbor trial.
The verifier checks the recorded trajectory for exactly one successful
`create_goal` invocation and no other Goal tool, so the old fake MCP fixture is
no longer required. The preserved composite assertion evaluates the objective
actually passed to `create_goal`. One full trial completed with all three
assertions passing before the legacy `cases.yaml` and `fake_goal_mcp.py` were
removed.

## Confirmed pending migration: diagnose

`diagnose` remains on the legacy shared runner until RewardKit can preserve its
existing grader-calibration gate. The current contract calibrates the semantic
judge against human labels for `pass`, `fail`, and `unknown`, and blocks target
trials when calibration or rubric preflight does not pass. RewardKit 0.1.7
exposes binary, numeric, and Likert criteria but no tri-state `unknown` outcome
or pre-trial judge-calibration gate.

The user confirmed that this behavior must not be collapsed into a binary
failure or replaced by a repository-owned workaround. Continue migrating the
remaining suites, raise the capability gap upstream, and return to `diagnose`
when the old gate can be represented without changing its semantics.

## Confirmed pending migration: premise-audit

`premise-audit` remains on the legacy shared runner for the same capability
gap. Before any target case runs, its current contract calibrates the semantic
judge against repository-owned `pass`, `fail`, and `unknown` labels and runs a
rubric preflight containing positive, negative, unknown-boundary, and
grader-hacking controls. A failed calibration or preflight blocks the target
trials.

RewardKit 0.1.7 cannot preserve the tri-state `unknown` result or this
pre-trial calibration gate. Do not collapse the contract into binary criteria
and do not add a repository-owned workaround. Continue with the remaining
suites and return to `premise-audit` when the existing gate can be represented
without changing its semantics.
