---
name: docs-audit
description: "Use when auditing an existing repository documentation set for accuracy, freshness, redundancy, navigation, ownership, lifecycle, canonical-source, or evidence gaps. Produces an evidence-ranked, read-only docs health report with repair batches. Prefer durable-docs-writing when a specific target document should be edited, durable-context-sync when owner or destination is unclear, and grill when the request is to challenge, review, or refine a plan before documenting it."
metadata:
  version: "1.0.0"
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

1. Confirm scope: whole repository, `docs/`, a documentation subtree, or a named topic across docs.
2. Stay read-only. If the user asks to "audit and fix", produce the audit report and proposed repair batches, say that no files were changed, then stop before applying repairs.
3. Build a documentation map before reading deeply:
   - documentation entry points such as `README.md`, `docs/README.md`, `docs/index.md`, and `AGENTS.md`
   - navigation and index files
   - likely owner signals such as `CODEOWNERS`, package/module layout, ADRs, runbooks, or frontmatter
   - candidate facts from code, config, schema, tests, release notes, and scripts
4. Expand reading by risk and reader task, not by habit: follow broken navigation, duplicate topics, stale commands, high-risk operations, user-specified areas, pages that mix incompatible documentation types, and files needed to prove or disprove a finding.
5. Read [Audit Dimensions](references/audit-dimensions.md) before classifying findings.
6. Read [Report Contract](references/report-contract.md) before writing the final report or a requested report artifact.
7. Report evidence gaps explicitly. Mark unsupported suspicions as `unknown` or `needs-owner`; do not present guesses as confirmed documentation errors.
8. End with repair batches that can be handed to `durable-docs-writing`, a follow-up implementation task, or a human owner.

## Finding Rules

- Every finding must name a file, topic, or documentation route and cite the evidence checked.
- When a page is accurate but hard to use, classify the reader-task failure directly: mixed doc type, oversized page, missing summary/scope, ungrouped procedure, weak index, or misplaced canonical source.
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
- findings grouped by severity
- reader-task, size, and navigation risks when present
- canonical source map when duplicates or topic splits exist
- repair batches
- evidence gaps and owner decisions

## Related

- `../durable-docs-writing/SKILL.md`
- `../durable-context-sync/SKILL.md`
- `references/audit-dimensions.md`
- `references/report-contract.md`
