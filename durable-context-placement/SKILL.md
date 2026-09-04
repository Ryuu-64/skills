---
name: durable-context-placement
description: "Use when durable information lacks a known maintaining team, edit location, or lifecycle. Identify who maintains it, where they edit it, and how it will be superseded."
compatibility: "Requires read access to candidate maintainer indexes or systems. Writing requires explicit authorization for the selected file or system."
metadata:
  version: "3.0.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "documentation, durable-context, canonical-source, routing"
---

# Durable Context Placement

Choose the team or person responsible for durable context and the exact file or
system record they edit. This skill routes placement; once a prose target and
its facts are known, `durable-docs-writing` handles body creation or revision.

## Core protocol

1. Classify the input before choosing a directory: stable fact or enforced
   definition, active proposal/task/review state, run evidence, generated or
   published read-only copy, recall pointer, or superseded history.
2. Propose the responsible team or person from the request. Before reading
   workspace docs, memories, or connected-system content, record:

   ```text
   maintainer candidate: <team or person who can approve and maintain the fact>
   remaining uncertainty: <minimum question the next read must resolve>
   ```

3. Read only the smallest maintainer index, repository instruction, required
   platform path/API/schema rule, or candidate file or system record needed to
   resolve that uncertainty. Do not scan whole documentation or memory trees.
   Before creating a new prose target or claiming none exists, recursively
   enumerate relative filenames under the repository-declared docs,
   component-docs, and operations roots; then read only plausible candidates.
   Filename discovery is not permission to load every file body.
4. Load
   [`references/ownership-and-placement.md`](references/ownership-and-placement.md)
   and apply its gates in order: maintainer, version coupling, lifecycle, edit
   location versus generated or read-only copies, required platform/API/schema
   location, access/redaction, then supersession/archive.
5. Name exactly one file or system record where maintainers edit the fact.
   Treat portals, catalogs, generated sites, mirrors, summaries, and memory
   entries as read-only copies or pointers unless a separate team edits,
   reviews, and retires that content there. If two locations would both edit
   the same body, stop and resolve which team maintains it; do not propose
   bidirectional sync.
6. Keep active plans, task status, review discussion, and per-run CI evidence in
   their native issue, PR, project, discussion, or CI/artifact system by
   default. Promote only stable conclusions to an ADR, reference, API/schema
   definition, or runbook maintained by the responsible team.
7. Follow current authorization. In read-only mode, report the responsible team,
   exact edit location, generated or read-only copies/pointers, lifecycle, and
   what would be written without writing it.

## Transition to execution

- When an authorized prose target and source facts are resolved, finish this
  routing phase, load `../durable-docs-writing/SKILL.md` completely, and let it
  create or revise the body in the same task.
- When the selected edit location is code, schema, tests, a platform-native
  record, or another non-prose system, report that exact target and route to the
  applicable implementation workflow; do not turn it into a parallel docs page.
- If facts remain unstable, access/redaction is unresolved, the responsible
  team will not be able to maintain the target, or the required writing
  workflow is unavailable, stop with the selected candidate and evidence gap.
  When the eventual target is prose, explicitly name `durable-docs-writing` as
  the workflow that must handle any later body creation or revision.

## Boundaries

- Reading user-named context during ordinary implementation does not activate
  this skill when no responsible team, edit-location, placement, or lifecycle
  decision is requested.
- Known-target internal prose writing belongs directly to
  `durable-docs-writing`.
- Unresolved design trade-offs belong to `grill`; public long-form writing to
  `article-writing`; portable session continuation to `handoff`.
- This skill does not redesign a repository documentation tree, migrate all
  existing content, or make a generated publication, catalog entry, or recall
  record another editable copy.

## Final report

Report the responsible team or person; exact repository and file path, or
system record; any generated outputs and read-only copies or recall pointers;
the platform path, API, or schema rule that constrains that choice; the
lifecycle/supersession rule; sources read; writes performed; and blocked or
deliberately unwritten content. For read-only work, explicitly say that no
write occurred because the request was read-only.

## Related

- `references/ownership-and-placement.md`
- `../durable-docs-writing/SKILL.md`
- `../durable-docs-writing/references/engineering-doc-shapes.md` when a resolved
  prose target still needs a document shape, reader task, split, or navigation
  decision.
