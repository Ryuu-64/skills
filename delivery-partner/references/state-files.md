# State Files

Load this reference only when durable Delivery state is required.

## When Required

Use durable state only for delegation, multiple Writers, cross-session
recovery, or explicit audit. Small direct work needs no Delivery state. Use one
exact root:

```text
<state-root>/
├── RUN.md
├── research/RES-NNN.md
├── work/W-NNN.md
├── reviews/W-NNN/<candidate>/R-NNN.md
└── COMPLETE.md
```

The coordinator is the only writer. Writer, Researcher, and Reviewer only
return handbacks; they never edit this directory. Use local record IDs in
filenames and store host handles inside records. Never guess a root or combine
runs.

## RUN.md

Record only what the run needs:

- run identity and entry (requirement statement, work root, or accepted
  upstream objective);
- coordinator, Writer policy, and allowed execution surfaces;
- new-task authority;
- requested model policy and fallback authority;
- required review count, reintegration policy, and delivery destination.

A lone `GOAL.md` with `delivery-files-v1` is a read-only legacy Delivery Run,
not a host Goal. Never rewrite it in place. If `RUN.md` and `GOAL.md` coexist,
stop. A rebuild writes a new v2 run that points to the legacy run.

## Research Record

Create `research/RES-NNN.md` before contact. Record:

- status, bounded question, and allowed sources;
- Researcher, assignment, and exact host handle;
- requested and host-reported effective model configuration;
- sources, findings, remaining unknowns, and next action.

Accept findings only from the recorded Researcher and handle. Accepted
research is immutable.

## Work Record

Create `work/W-NNN.md` before contact. Record:

- status, bounded scope, allowed paths, dependencies, and research inputs;
- source task and digest when the entry is a work root;
- Writer, Writer authority, execution surface, assignment, and exact handle;
- requested and effective model configuration;
- candidate, base or lineage, verification evidence, and next action;
- whether it is final integration.

For reintegration also record the accepted contributor, exact target, affected
and dependency paths, risk, mode, equivalence limits, derived candidate,
publication-base assertion, and superseded derived candidate if any.

One item has one Writer. Unknown dispatch outcome freezes the item; never
duplicate it.

Accepted work and contributor candidates are immutable. Target advance creates
a new derived integration record; it never rewrites the contributor or reuses
the old derived candidate's review.

## Review Record

Prefer existing project review evidence (PR review, CODEOWNERS, required
checks, protected branches); do not write a parallel review record when those
exist. When an independent Reviewer is used, write one
`reviews/<work>/<candidate>/R-NNN.md` per Reviewer and record:

- work and exact immutable candidate;
- Reviewer identity and `Read-only: yes`;
- requested and effective model configuration;
- `approved` or `changes-requested`, with evidence.

One Reviewer gets one record per candidate. Candidate changes use a new
directory; review records are immutable. When required reviews are zero, create
none.

## COMPLETE.md

Write completion last. Record the run, final work and candidate, accepted
research and work, review paths, verification evidence, publication-base
assertion when applicable, evidence that the delivery destination was reached,
and completion time.

`COMPLETE.md` is valid only while every referenced record and identity still
matches, the final candidate is verified, required reviews pass, no final item
supersedes it, and the publication target still matches. Otherwise it is stale.

## Write Discipline

- Read current state before every transition.
- Change one record atomically per transition.
- Never invent missing state, repair an unknown dispatch outcome, or reuse stale
  verification or review.
- Stop before delegated side effects if the directory is incomplete or atomic
  update is unavailable.
