# Engineering Doc Shapes

Use this reference when stable internal facts in an already selected target need a document shape, split, or navigation decision before writing.

## Shape Is Not Placement

Document shape describes the reader task and content structure. It does not choose a repository, directory, owner, canonical authoring source, or platform location. Follow the already approved target and repository conventions. If a split or move would require a new physical target whose owner or canonical status is not settled, route that placement decision to `durable-context-placement` before writing; do not suggest a conventional or fallback directory.

Platform-recognized targets such as `AGENTS.md`, README/community files, or machine-readable specifications stay in their approved locations. A portal, catalog, generated site, or memory pointer can be a view of canonical content without becoming a second editable source.

## Shape First

Before adding substantial content, identify the reader task:

| Reader task | Document shape | Write pattern |
| --- | --- | --- |
| Understand accepted feature behavior | Feature doc | Stable rules, lifecycle, states, boundaries, examples only when they clarify behavior |
| Understand system/module design | Design or architecture doc | Summary, scope, non-scope, context, design, tradeoffs, consequences, open limits |
| Understand a hard-to-reverse decision | ADR | One decision, context, decision, consequences, status, supersession links |
| Perform an operational task | Runbook or how-to | Preconditions, steps grouped by phase, verification, rollback or stop conditions |
| Look up facts repeatedly | Reference | Scan-friendly headings, tables, field/API/config entries, source links |
| Align vocabulary | Glossary or terminology doc | Term, definition, relationships, ambiguity, non-meaning |
| Preserve transient plan context | Plan or review doc | Current decision state, alternatives, unresolved questions, next actions |

If the existing target cannot serve the reader task without becoming confusing, do not force the content into it. Report that the target shape is mismatched and suggest a split, move, or index update. If the user still requires the known target, add only a short pointer or scoped section and note the structural risk.

## Size And Split Signals

Split or propose a new page when:

- one page starts serving multiple primary reader tasks;
- a runbook or how-to grows beyond one task closure or mixes normal flow, rollback, and background explanation;
- a design doc contains multiple independent decisions that deserve separate ADRs;
- a reference page becomes hard to scan for a specific field, command, API, term, or state;
- a README starts carrying facts that belong in feature, architecture, decision, or reference docs.

Do not split when the content is small, stable, and the existing heading already serves the same reader task.

## Navigation

Longer documentation is acceptable only when readers can find the right entry point. Add or preserve navigation when:

- a new page is created;
- a page is split;
- a canonical source replaces duplicate content;
- an operational, migration, security, data, release, or recovery doc is moved away from the README.

Prefer a short index entry plus one canonical page over copying the same facts into multiple locations.

When a page is moved, split, or replaced, navigation is not complete until old entry points and known backlinks are updated and the old body is redirected, marked `superseded`/`archived`, or removed under the repository's lifecycle policy. Use `SEMANTIC-SYNC-AND-LIFECYCLE.md` for that closure.

## Writing Rules

- Start long internal docs with the conclusion, scope, and non-scope before details.
- Keep stable facts separate from decision history, rejected options, and current implementation chores.
- Put durable facts in prose or tables before optional diagrams.
- Use examples to clarify a rule, not to become the only statement of the rule.
- Preserve uncertainty when source facts are incomplete; do not upgrade plan notes into accepted behavior.
