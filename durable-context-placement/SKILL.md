---
name: durable-context-placement
description: "Use when durable context has no clear owner or canonical authoring source, or when a stable conclusion needs its authoritative system and lifecycle selected. Routes by ownership, version coupling, native location contracts, access, and supersession across source, repositories, collaboration systems, knowledge owners, memory, and archives. Do not use for ordinary implementation work when the exact context sources are already named and no placement decision is requested; prefer durable-docs-writing when an internal prose target and its source facts are known."
compatibility: "Requires read access to candidate owner indexes or systems. Writing requires explicit authorization for the selected owner."
metadata:
  version: "3.0.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "documentation, durable-context, canonical-source, routing"
---

# Durable Context Placement

Choose the owner and canonical authoring source for durable context. This skill
routes placement; once a prose target and its facts are known,
`durable-docs-writing` owns body creation or revision.

## Core protocol

1. Classify the input before choosing a directory: stable fact or contract,
   active proposal/task/review state, run evidence, published view, recall
   pointer, or superseded history.
2. Propose the fact owner from the request. Before reading workspace docs,
   memories, or connected-system content, record:

   ```text
   owner candidate: <who can approve and maintain the fact>
   remaining uncertainty: <minimum question the next read must resolve>
   ```

3. Read only the smallest owner index, repository instruction, platform
   contract, or candidate source needed to resolve that uncertainty. Do not
   scan whole documentation or memory trees. Before creating a new prose
   target or claiming none exists, recursively enumerate relative filenames
   under the repository-declared docs, component-docs, and operations roots;
   then read only plausible candidates. Filename discovery is not permission to
   load every file body.
4. Load
   [`references/OWNERSHIP-AND-PLACEMENT.md`](references/OWNERSHIP-AND-PLACEMENT.md)
   and apply its gates in order: owner, version coupling, lifecycle, authoring
   source versus view, machine/platform location, access/redaction, then
   supersession/archive.
5. Name exactly one canonical authoring source. Treat portals, catalogs,
   generated sites, mirrors, summaries, and memory entries as views or pointers
   unless they independently own the fact. If two locations would both edit
   the same body, stop and resolve the owner conflict; do not propose
   bidirectional sync.
6. Keep active plans, task status, review discussion, and per-run CI evidence in
   their native issue, PR, project, discussion, or CI/artifact system by
   default. Promote only stable conclusions to an owner-controlled ADR,
   reference, contract, or runbook.
7. Follow current authorization. In read-only mode, report the selected source,
   views/pointers, lifecycle, and what would be written without writing it.

## Transition to execution

- When an authorized prose target and source facts are resolved, finish this
  routing phase, load `../durable-docs-writing/SKILL.md` completely, and let it
  create or revise the body in the same task.
- When the selected canonical source is code, schema, tests, a platform-native
  record, or another non-prose system, report that target and route to the
  applicable implementation workflow; do not turn it into a parallel docs page.
- If facts remain unstable, access/redaction is unresolved, the owner will not
  be able to maintain the target, or the required writing workflow is
  unavailable, stop with the selected candidate and evidence gap. When the
  eventual target is prose, explicitly name `durable-docs-writing` as the
  workflow that must own any later body creation or revision.

## Boundaries

- Reading user-named context during ordinary implementation does not activate
  this skill when no owner, canonical-source, placement, or lifecycle decision
  is requested.
- Known-target internal prose writing belongs directly to
  `durable-docs-writing`.
- Unresolved design trade-offs belong to `grill`; public long-form writing to
  `article-writing`; portable session continuation to `handoff`.
- This skill does not redesign a repository documentation tree, migrate all
  existing content, or make a published/catalog/recall view a second source.

## Final report

Report the owner, canonical authoring source, any derived views or recall
pointers, lifecycle/supersession rule, sources read, writes performed, and
blocked or deliberately unwritten content. For read-only work, explicitly say
that no write occurred because the request was read-only.

## Related

- `references/OWNERSHIP-AND-PLACEMENT.md`
- `../durable-docs-writing/SKILL.md`
- `../durable-docs-writing/references/ENGINEERING-DOC-SHAPES.md` when a resolved
  prose owner still needs a document shape, reader task, split, or navigation
  decision.
