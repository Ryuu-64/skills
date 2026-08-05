# State Files

Load this reference only when durable Delivery state is required.

## Layout

Use durable state for delegation, multiple Writers, cross-session recovery, or
explicit audit. Small direct work needs no Delivery state. Use one exact root:

```text
<state-root>/
├── RUN.md
├── research/RES-NNN.md
├── work/W-NNN.md
├── reviews/W-NNN/<candidate>/R-NNN.md
└── COMPLETE.md
```

The coordinator is the only writer. Workers return handbacks; they never edit
this directory. Use local record IDs in filenames and store host handles inside
records. Never guess a root or combine runs.

## RUN.md

New state uses `delivery-files-v2` and records:

- run identity, entry kind, immutable entry locator and SHA-256 digest;
- exact host Goal locator when the host uses a continuous Delivery Goal;
- for Product entry, the complete repository or `portable_inline` artifact
  identity, exact raw-handoff digest, and exact artifact review ID;
- previous run or `none`, coordinator, and exact work root or `none`;
- Writer policy and allowed execution surfaces;
- new-task authority and total/active worker limits;
- requested model policy and fallback authority;
- required review count, reintegration policy, and delivery destination in the
  existing stop-condition field.

Embed the complete accepted entry when no immutable locator exists. Do not
store transcripts, prompts, secrets, or new Product decisions. Verify the entry
identity and digest before resume.

A lone `GOAL.md` with `delivery-files-v1` is a read-only legacy Delivery Run,
not a host Goal. Never rewrite it in place. If `RUN.md` and `GOAL.md` coexist,
stop. A rebuild writes a new v2 run that points to the legacy run.

## Research Record

Create `research/RES-NNN.md` before contact. Record:

- status; bounded question; allowed sources;
- Researcher, assignment, exact host handle;
- requested and host-reported effective model configuration;
- sources, findings, remaining unknowns, and next action.

Reference an existing immutable research contract instead of copying it.
Accept findings only from the recorded Researcher and handle. Accepted research
is immutable.

## Work Record

Create `work/W-NNN.md` before contact. Record:

- status, bounded scope, allowed paths, dependencies, and research inputs;
- source task and digest when the entry is a work root;
- Writer, Writer authority, execution surface, assignment, and exact handle;
- requested and effective model configuration;
- immutable candidate, base or lineage, verification evidence, and next action;
- whether it is final integration.

For reintegration also record the accepted contributor, exact target, affected
and dependency paths, risk, mode, equivalence limits, derived candidate,
publication-base assertion, and superseded derived candidate if any.

One item has one Writer. Parallel active items require explicit non-overlapping
boundaries. Unknown dispatch outcome freezes the item; never duplicate it.

For a work-root entry, every non-final work item binds one exact top-level
`*.task.md` file and its SHA-256. Recheck it before accepting handback, review,
integration, and completion. Final integration uses `Source task: derived` and
names every accepted contributor and candidate.

Accepted work and contributor candidates are immutable. Target advance creates
a new derived integration record; it never rewrites the contributor or reuses
the old derived candidate's review.

## Review Record

Write one `reviews/<work>/<candidate>/R-NNN.md` per independent Reviewer. Record:

- work and exact immutable candidate;
- Reviewer identity and `Read-only: yes`;
- requested and effective model configuration;
- `approved` or `changes-requested`, with evidence.

The Reviewer must be independent of contributing Writers. One Reviewer gets one
record per candidate. Candidate changes use a new directory; review records are
immutable. When required reviews are zero, create none.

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
