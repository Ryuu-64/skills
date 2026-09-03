---
name: docs-audit
description: "Use when the user asks to audit an existing repository documentation set. Produce a read-only, evidence-ranked health report with prioritized repair batches."
metadata:
  version: "1.2.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "documentation, docs-audit, review, governance"
---

# Docs Audit

Audit repository documentation as a read-only health review. Start by treating the user request as an audit request only, then produce evidence-ranked findings and repair batches. Do not rewrite docs as part of the audit pass. Requires repository read access; filesystem writes are only for an explicitly requested report artifact or a later separately authorized repair task.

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
   - behavior that can be checked against code, configuration, API definitions, database schemas, tests, release scripts, CI workflows, and files read by a named tool or platform
   - the file maintainers are told to edit for each topic, how published copies are produced, and which generated, portal, search, index, or archive copies are read-only
4. Expand reading by risk and reader task, not by habit: follow broken navigation, duplicate topics, stale commands, high-risk operations, user-specified areas, pages that mix incompatible documentation types, and files needed to prove or disprove a finding.
5. Read [Audit Dimensions](references/audit-dimensions.md) before classifying findings. When the scoped material includes a runbook, how-to, troubleshooting procedure, migration/recovery instruction, or task-oriented reference, also read [Operational Procedure Checks](references/operational-procedure-checks.md) before classifying an operational-writing finding.
6. Read [Edit Locations and Enforced Behavior](references/authority-and-placement.md) before reporting uncertainty about which file to edit, generated copies, files that control tool behavior, ownership, or document status.
7. Keep external checks bounded. Inspect only an external page or copy that the scoped repository or document set explicitly advertises or links and that is available through read-only access. Record unavailable pages as evidence gaps. Do not discover unrelated systems, audit an organization-wide estate, or modify any external page.
8. Read [Report Format](references/report-contract.md) before writing the final report or a requested report artifact.
9. Report evidence gaps explicitly. Mark unsupported suspicions as `unknown`, `needs verification`, or `needs-owner`; do not present guesses as confirmed documentation errors.

## Finding Rules

- Every finding must name a file, topic, or documentation route and cite the evidence checked.
- Before recommending movement or consolidation, identify each relevant item as one of: the file maintainers edit, a generated or read-only copy, a file or system that controls behavior, a collaboration record, an index, or an archive.
- A directory name or familiar filename is a lead, not proof. Confirm which tool or platform reads the file, the repository convention, the generation path, the owner, the edit instructions, the document status, or the contradictory implementation before saying a file is in the wrong place.
- Report the concrete edit problem when two locations both invite edits to the same topic, a generated copy is presented as independently editable, maintainers are told to copy changes back from generated output, or readers cannot tell which file to change. Name both locations and quote or summarize the conflicting instructions.
- For a confirmed edit-location problem, the repair batch must choose one maintained input, generate or publish copies in one direction, and put a reader-visible notice on each copy that names and links to the file to edit. A hidden build comment proves how a file was produced but does not tell readers where to propose a change. Do not propose synchronization in both directions.
- Report a docs-versus-implementation problem when repository evidence shows that prose claims to control behavior actually determined by code, configuration, an API definition, a database schema, a test, a CI workflow, or a file read by a named tool. State the claimed behavior, the file or system that actually controls it, and how that was verified. Prose may explain and link to the controlling definition.
- When documents move or are replaced, check the maintained file, owner, active entry points, old links or redirects, replacement notice, and archive status together. Report two conflicting maintained versions only when evidence shows that both are active, both invite manual edits, and their content or claimed scope conflicts.
- When a page is accurate but hard to use, name the reader problem directly: mixed document purposes, oversized page, missing summary or scope, ungrouped procedure, weak index, or an unclear file to edit.
- For an operational procedure, report wording or structure only when the cited ambiguity, omitted condition, or missing control point prevents its named reader from completing, verifying, stopping, or safely recovering the task. State the exact document location, reader task affected, observed evidence, and the smallest repair direction; propose that direction in a repair batch rather than rewriting the procedure.
- Do not create a finding merely because prose is long, uses a semicolon or passive voice, sounds AI-generated, or differs in style. Do not treat necessary uncertainty or qualification as redundancy. Keep design arguments, ADRs, feature explanations, and public articles out of operational-procedure findings unless they themselves instruct readers to perform the affected task.
- Do not hide the finding behind an internal category name. Say whether the problem is outdated or inaccurate content, conflicting instructions about which file to edit, documentation that claims behavior controlled elsewhere, or an unusable operational step. Keep task-execution failures inside an otherwise appropriate procedure separate from file-location problems.
- Use severity for impact, not annoyance:
  - `critical`: clearly dangerous or misleading operational, security, data, migration, or release documentation.
  - `high`: confirmed factual mismatch or contradictory duplicates that both invite maintenance.
  - `medium`: owner, document-status, navigation, or evidence gaps that will likely produce contradictory or abandoned docs later.
  - `low`: clarity, organization, or minor redundancy issues.
- Use evidence level separately from severity:
  - `confirmed`: directly supported by docs, code, config, schema, tests, ADRs, commands, or commit history.
  - `likely`: strong converging evidence but missing owner or runtime confirmation.
  - `unknown`: suspicious but unproven.
  - `needs-owner`: requires a maintainer decision about which file to edit, document status, deletion, or audience.
- Do not delete, merge, move, or rewrite docs during the audit unless the user explicitly starts a separate repair step.

## Output

Final reports must include:

- reviewed scope and skipped scope
- evidence sources used
- the normalized `Audit Summary` block from the report format
- findings grouped by severity
- reader-task, size, and navigation risks when present
- a `Where Each Topic Is Maintained` table when duplicates or topic splits exist
- a `Where Enforced Behavior Comes From` table when documentation claims behavior controlled by code, configuration, API definitions, database schemas, tests, CI, or tool-specific files
- repair batches
- evidence gaps and owner decisions
- an explicit `No files were changed.` statement when no report artifact was requested

## Related

- `references/audit-dimensions.md`
- `references/authority-and-placement.md`
- `references/operational-procedure-checks.md`
- `references/report-contract.md`
