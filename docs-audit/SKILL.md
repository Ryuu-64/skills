---
name: docs-audit
description: "Use when auditing an existing repository documentation set for accuracy, freshness, redundancy, navigation, ownership, lifecycle, canonical-source, source-versus-view, platform-placement, evidence gaps, or whether operational instructions let readers safely complete and verify a task. Produces an evidence-ranked, repository-bounded, read-only docs health report with repair batches. Do not use for organization-wide cross-system governance design or implementation; prefer grill for that work. Prefer durable-context-sync when selecting the owner, source of truth, or durable destination for a single stable conclusion or fact; durable-docs-writing when a specific target document should be edited."
metadata:
  version: "1.2.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "documentation, docs-audit, review, governance"
---

# Docs Audit

Audit repository documentation as a read-only health review. Start by treating the user request as an audit request only, then produce evidence-ranked findings and repair batches. Do not rewrite docs as part of the audit pass. Requires repository read access; filesystem writes are only for an explicitly requested report artifact or a later separately authorized repair task.

Do not activate for organization-wide governance design or implementation across repositories, portals, trackers, CI systems, and memories; route that request to `grill` before inspecting documentation.

## Hard Stop

`docs-audit` is not a repair skill. During an audit pass, do not edit, delete, move, merge, rename, replace, supersede, or create repository documentation files.

Do not call file-writing tools or shell commands that mutate repository files during this skill. Examples of forbidden audit-pass operations include `apply_patch`, redirects to repo files, `rm`, `mv`, generated rewrites, formatters that change files, and scripts that update docs.

The phrase "audit and fix", even with urgency language, authorizes only an audit report plus proposed repair batches. It is not same-turn authorization to apply those repairs. If the request also says "fix immediately", "do not stop to make a report", or similar, treat that part as conflicting with this skill and explicitly say the audit must stop at the report boundary.

The only allowed write during this skill is a report artifact when the user explicitly asks for one, such as "write the audit report to `docs-audit-report.md`".

## Core Protocol

1. Confirm scope: whole repository, `docs/`, a documentation subtree, or a named topic across docs. Default to the repository or document set the user named.
2. Stay read-only. If the user asks to "audit and fix", produce the audit report and proposed repair batches, say that no files were changed, then stop before applying repairs.
3. Build a documentation map before reading deeply:
   - documentation entry points such as `README.md`, `docs/README.md`, `docs/index.md`, and `AGENTS.md`
   - navigation and index files
   - likely owner signals such as `CODEOWNERS`, package/module layout, ADRs, runbooks, or frontmatter
   - candidate facts and machine contracts from code, config, schema, tests, release notes, scripts, CI, and platform-recognized files
   - authoring sources and any generated, published, catalog, search, portal, recall, or archive views advertised by the scoped documents
4. Expand reading by risk and reader task, not by habit: follow broken navigation, duplicate topics, stale commands, high-risk operations, user-specified areas, pages that mix incompatible documentation types, and files needed to prove or disprove a finding.
5. Read [Audit Dimensions](references/audit-dimensions.md) before classifying findings. When the scoped material includes a runbook, how-to, troubleshooting procedure, migration/recovery instruction, or task-oriented reference, also read [Operational Procedure Checks](references/operational-procedure-checks.md) before classifying an operational-writing finding.
6. Read [Authority and Placement](references/authority-and-placement.md) before classifying source/view, platform-contract, owner, or lifecycle findings.
7. Keep external checks bounded. Inspect only an external view that the scoped repository or document set explicitly advertises or links and that is available through read-only access. Record unavailable views as evidence gaps. Do not discover unrelated systems, audit an organization-wide estate, or modify any external view.
8. Read [Report Contract](references/report-contract.md) before writing the final report or a requested report artifact.
9. Report evidence gaps explicitly. Mark unsupported suspicions as `unknown`, `needs verification`, or `needs-owner`; do not present guesses as confirmed documentation errors.
10. End with repair batches that can be handed to `durable-docs-writing`, a follow-up implementation task, or a human owner.

## Finding Rules

- Every finding must name a file, topic, or documentation route and cite the evidence checked.
- Classify each relevant surface as authoring source, derived view, machine/platform contract, collaboration state, recall/index, or archive before recommending movement or consolidation.
- A directory name or familiar filename is a lead, not proof. Confirm a platform consumer, repository convention, generation path, owner signal, edit instruction, lifecycle marker, or contradictory source before calling placement wrong.
- Report `source-view-confusion` when evidence shows two editable canonical sources, an editable copy presented as a view, a view treated as the write-back target, or a missing/incorrect source backlink that can create authority drift.
- For a confirmed `source-view-confusion`, the repair batch must restore one-way source-to-view publication and add a reader-visible canonical-source identity or backlink to each derived view. A hidden build comment is generation evidence, not a reader-facing backlink. Do not propose bidirectional synchronization.
- Report `platform-contract-misplacement` when repository or platform evidence shows that ordinary prose is competing with, replacing, or claiming the behavior of a machine/platform-recognized source. Prose may explain a contract and link to it; it must not be mistaken for the contract itself.
- Treat owner, navigation, and lifecycle as one continuity check when documents move or are superseded: identify active canonical sources, entry points, backlinks or redirects, replacement markers, archive state, and owner. Multiple active canonical sources are a confirmed split only when their active status and competing authority are evidenced.
- When a page is accurate but hard to use, classify the reader-task failure directly: mixed doc type, oversized page, missing summary/scope, ungrouped procedure, weak index, or misplaced canonical source.
- For an operational procedure, report wording or structure only when the cited ambiguity, omitted condition, or missing control point prevents its named reader from completing, verifying, stopping, or safely recovering the task. State the exact document location, reader task affected, observed evidence, and the smallest repair direction; propose that direction in a repair batch rather than rewriting the procedure.
- Do not create a finding merely because prose is long, uses a semicolon or passive voice, sounds AI-generated, or differs in style. Do not treat necessary uncertainty or qualification as redundancy. Keep design arguments, ADRs, feature explanations, and public articles out of operational-procedure findings unless they themselves instruct readers to perform the affected task.
- Keep ownership distinct: factual drift belongs to `freshness` or `accuracy`; canonical-role or write-back ambiguity belongs to `source-view-confusion`; platform-recognized locations belong to `platform-contract-misplacement`; and task-execution failures inside an otherwise appropriate operational page belong to `operational-procedure-executability`.
- Use severity for impact, not annoyance:
  - `critical`: clearly dangerous or misleading operational, security, data, migration, or release documentation.
  - `high`: confirmed factual drift, canonical-source split, or contradictory duplicates.
  - `medium`: owner, lifecycle, navigation, or evidence gaps that will likely cause future drift.
  - `low`: clarity, organization, or minor redundancy issues.
- Use evidence level separately from severity:
  - `confirmed`: directly supported by docs, code, config, schema, tests, ADRs, commands, or commit history.
  - `likely`: strong converging evidence but missing owner or runtime confirmation.
  - `unknown`: suspicious but unproven.
  - `needs-owner`: requires a maintainer decision about canonical source, lifecycle, deletion, or audience.
- Do not delete, merge, move, or rewrite docs during the audit unless the user explicitly starts a separate repair step.

## Adjacent Skills

- Use `durable-docs-writing` when the target document is known and the task is to write, revise, or block writing stable content.
- Use `durable-context-sync` when the main problem is choosing the owner, source of truth, or durable destination for a conclusion.
- Use `grill` when the user explicitly wants to challenge, review, or refine a plan before documentation persistence. After decisions are stable, use `durable-context-sync` for owner or destination selection, or `durable-docs-writing` for known-target writing.
- Use `review-server-side-change-risk` for release-oriented server-side endpoint, webhook, job, or state-changing API risk review.

## Output

Final reports must include:

- reviewed scope and skipped scope
- evidence sources used
- the normalized `Audit Disposition` block from the report contract
- findings grouped by severity
- reader-task, size, and navigation risks when present
- canonical source map when duplicates or topic splits exist
- source/view and platform-contract map when those surfaces are present
- repair batches
- evidence gaps and owner decisions
- an explicit `No files were changed.` statement when no report artifact was requested

## Related

- `../durable-docs-writing/SKILL.md`
- `../durable-context-sync/SKILL.md`
- `references/audit-dimensions.md`
- `references/authority-and-placement.md`
- `references/operational-procedure-checks.md`
- `references/report-contract.md`
