# State Files

Load this reference before creating, reading, or updating durable Delivery
state.

## One Durable Run, One Directory

Use this format only when durable state is required for delegation, multiple
Writers, cross-session recovery, or explicit audit. Small, low-risk,
single-session direct work does not need this directory. Reuse a qualifying
host or project state record instead of creating a duplicate. Otherwise use
one exact state directory supplied by the user, project configuration, or
authorized automation:

Delegated or multi-Writer work must not proceed until that qualifying durable
state exists. If it cannot be written now, report it as a prerequisite rather
than as no durable state.

```text
<delivery-state-root>/
├── RUN.md
├── research/
│   ├── RES-001.md
│   └── RES-002.md
├── work/
│   ├── W-001.md
│   └── W-002.md
├── reviews/
│   └── W-002/
│       └── git-<full-oid>/
│           ├── R-001.md
│           └── R-002.md
└── COMPLETE.md
```

The coordinator is the only writer. Researchers, Writers, and Reviewers
return handbacks; the coordinator validates them and writes the corresponding
record.

Use safe local record IDs (`RES-001`, `W-001`, `R-001`, ...). Put host
handles and human identities inside records, never in filenames. Do not
search for a state root or combine several runs in one root.

## Current and Legacy Run Records

New durable state writes only `RUN.md` with `delivery-files-v2`. When reading
existing state, `GOAL.md` with `delivery-files-v1` is a read-only legacy run
record. It is never a Codex Goal, never authorizes a host Goal lifecycle
action, and must not be rewritten in place. Its `Goal` and `goal-policy`
fields are legacy aliases for the run identity and `run-policy`.

If one directory contains both `RUN.md` and `GOAL.md`, fail closed before
reading either as authoritative state. Do not add a migration script. A
legacy record may be completed under its recorded contract; a rebuild creates
a v2 successor run that references the legacy record.

`RUN.md` contains exactly one Delivery Run contract:

```markdown
# Delivery Run

- Format: delivery-files-v2
- Run: <exact run identity>
- Entry kind: product-handoff | work-root | accepted-objective
- Entry locator: embedded | <exact immutable locator>
- Entry digest: sha256:<digest>
- Previous run: none | <exact prior run locator>
- Coordinator: <identity>
- Writer policy: forbidden | explicit-transfer-only | direct-eligible
- Allowed execution surfaces: one or more of current | subagent | existing-task | new-task
- New user-visible tasks: forbidden | explicitly-authorized
- Worker budget: total <positive integer>; active <positive integer>
- Model policy: <pinned/adaptive fields and fallback authority>
- Required reviews: <non-negative integer>
- Reintegration policy: rebuild-required | evidence-gated
- Work root: <exact path or none>
- Stop condition: <bounded condition>
```

`Reintegration policy` is required in v2 run records. A legacy run record that
omits it is interpreted as `rebuild-required`; do not infer
`evidence-gated` from a clean merge or a prior approval.

When `Entry locator` is `embedded`, add a `## Accepted Entry` section with the
complete accepted contract. Otherwise the locator must be immutable and
resolvable, and its exact content must match `Entry digest`. Branches,
mutable documents, paths without a content identity, and a digest without a
locator are not recoverable scope. Resolve and verify the scope before every
resume; if it is unavailable or mismatched, stop.

Do not store transcripts, prompts, secrets, or Product decisions in this
directory.

## Research Record

Create `research/RES-NNN.md` before contacting its Researcher:

```markdown
# Research RES-NNN

- Contract: none | <exact immutable locator>
- Contract digest: none | sha256:<digest>
- Status: planned | started | unknown | failed | accepted
- Question: <one bounded unknown>
- Allowed sources: <exact paths, repositories, domains, or public web>
- Differences: <differences from the referenced contract or none>
- Researcher: <identity>
- Assignment: <stable identity>
- Host handle: pending | unknown | <exact handle>
- Requested model: <profile and optional host config>
- Effective model: pending | unknown | <verified host config>
- Sources: <exact source references or none>
- Findings: <source-backed findings or none>
- Unknowns: <remaining unknowns or none>
- Next action: <one action>
```

When `Contract` resolves to verified, content-fixed boundaries, the
pre-dispatch record contains only that reference and digest, this `Question`,
`Allowed sources`, and `Differences`; do not repeat the fixed contract. Add
dispatch status, assignment, handle, and effective model only as runtime
evidence after contact. With no existing contract, fill the fixed Researcher,
handback, and no-mutation boundaries in full once.

A Researcher may read authorized sources and the candidate workspace but may
not change the candidate or this state directory. Accept the record only when
the assignment and handle match and the findings distinguish exact sources
from remaining unknowns. An accepted research record is immutable. If more
research is needed, create another `RES-NNN.md`.

## Work Record

Create `work/W-NNN.md` before contacting its Writer:

```markdown
# Work W-NNN

- Status: planned | started | unknown | failed | handed-back |
  changes-requested | accepted
- Scope: <bounded outcome>
- Allowed paths: <repository-relative paths or none>
- Dependencies: <W-NNN @ immutable candidate, or none>
- Research inputs: <accepted RES-NNN list or none>
- Source task: <exact *.task.md path | none | derived>
- Source digest: sha256:<digest> | none
- Writer: <identity>
- Writer authorization: run-policy | user-transfer:<evidence>
- Execution surface: current | subagent | existing-task:<exact handle> |
  new-task:pending|<exact handle>
- Assignment: <stable identity>
- Host handle: pending | unknown | <exact handle>
- Requested model: <profile and optional host config>
- Effective model: pending | unknown | <verified host config>
- Candidate: pending | git:<full-oid> | sha256:<digest>
- Candidate lineage: pending | direct | derived-reintegration:<W-NNN @ candidate>
- Original base: pending | none | <immutable candidate/base identity>
- Target base: none | <immutable target-base identity>
- Reintegration evidence: none | <immutable evidence references>
- Evidence: <references or none>
- Final integration: yes | no
- Next action: <one action>
```

One work item has one Writer at a time. `Writer authorization` records why the
coordinator may act as Writer: `run-policy` is valid only for
`direct-eligible`; `user-transfer:<evidence>` is required for
`explicit-transfer-only`; `forbidden` rejects the assignment. Active parallel
work requires explicit, case-insensitively non-overlapping allowed paths.
Missing boundaries overlap.

For work-root input, bind the exact top-level `*.task.md` path and SHA-256
before dispatch, then recompute it before handback acceptance, review,
integration, and completion. A derived final integration item uses
`Source task: derived` and must name every contributing work item together
with its accepted immutable candidate. Work created from an accepted Product
handoff or accepted upstream objective without a task file uses
`Source task: none`; only work-root entries are subject to the task-file digest
checks.

When `RUN.md` names a work root, every non-final work record must name one
exact top-level `*.task.md` file from that root and its SHA-256 digest.
`Source task: none` is invalid for those records; `Source task: derived` is
valid only for final integration.

A normal Writer candidate uses `Candidate lineage: direct` and records the
immutable base it was produced from (or `none` when no such base exists); its
target base and reintegration evidence are `none`. A derived final integration item uses
`Candidate lineage: derived-reintegration:<accepted contributor>` and records
the contributor's original base, exact target base, and immutable
reintegration evidence before dispatch. It names all contributing accepted
work items and candidates in `Dependencies`. The original contributor record
and reviews are not edited.

`RUN.md`, accepted research, and accepted work records are immutable. If one
must change, stop and create a new bounded run. The successor run records the
previous run and reuses the accepted entry identity, content, and digest
unchanged unless a separately accepted Product Partner handoff supplies a
changed Product scope. Creating the successor run does not create or replace a
host Goal.

## Review Record

Map candidate identity to a safe directory name:

- `git:<oid>` becomes `git-<oid>`;
- `sha256:<digest>` becomes `sha256-<digest>`.

Write one `reviews/<work>/<candidate>/R-NNN.md` per independent Reviewer:

```markdown
# Review R-NNN

- Work: W-NNN
- Candidate: <same immutable candidate as the directory>
- Reviewer: <identity>
- Read-only: yes
- Requested model: <profile and optional host config>
- Effective model: unknown | <verified host config>
- Decision: approved | changes-requested
- Evidence: <findings or approval evidence>
```

The Reviewer must be distinct from every Writer contributing to the
candidate. Create at most one record per Reviewer for the same candidate; a
duplicate is invalid rather than a second vote. A new candidate uses a new
directory, so old reviews cannot satisfy it.

Review records are immutable. Findings require a changed candidate and a new
candidate directory; do not overwrite a decision in place.

When `Required reviews` is zero, create no review record. Zero is valid only
for the low-risk direct category defined by the Delivery protocol.

## Completion Record

Write `COMPLETE.md` last and only when every cited research record and every
required work record is accepted, the unique final integration depends on
every contributor at its accepted candidate, task-file digests still match,
verification evidence exists, and the required independent reviews approve
the final candidate.

```markdown
# Delivery Complete

- Run: <run identity>
- Final work: W-NNN
- Final candidate: <immutable candidate>
- Research: <accepted RES-NNN list or none>
- Accepted work: <W-NNN @ candidate list>
- Reviews: <exact review paths or none when zero are required>
- Verification: <evidence>
- Completed at: <timestamp>
```

If any referenced file changes afterward, `COMPLETE.md` is stale and must not
be used as completion evidence.

## Write Discipline

- Read the current records before every transition.
- Change one record per transition and write it atomically through the host's
  file API.
- Never partially overwrite a record, invent missing state, repair an unknown
  dispatch outcome, or reuse a stale review.
- If the host cannot provide an atomic file update or the directory is
  incomplete, stop before delegated side effects.
