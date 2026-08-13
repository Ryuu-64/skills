# Ownership and Canonical Placement

Use this reference after proposing an owner candidate. It selects an
authoritative system and lifecycle; it is not a universal repository directory
template.

## Seven placement gates

Apply every gate in order. A later convenience must not override an earlier
ownership or location contract.

1. **Owner** — Who can approve, correct, and retire this fact? Choose the system
   that owner already governs.
2. **Version coupling** — Must the content match a particular code, schema,
   config, release, service, or product version? Strongly coupled facts stay in
   the same version coordinate; cross-project material with an independent
   owner may use an independent docs or knowledge repository.
3. **Stability and lifecycle** — Separate stable facts from proposals, task
   progress, review exchanges, run output, and other time-bound state. Keep
   active state in its native collaboration/evidence system.
4. **Authoring source versus view** — Decide where maintainers edit and review
   the body. A portal, generated site, catalog, search index, mirror, summary,
   or memory record may expose it without becoming another editing source.
5. **Machine or platform contract** — Honor fixed paths and machine consumers
   before human directory preferences.
6. **Access and redaction** — Put unredacted material only where its owner and
   intended readers are authorized. Publish a redacted derivative or restricted
   view instead of copying secrets or internal details into a broader source.
7. **Supersession and archive** — Define how the current entry becomes
   `superseded`, `deprecated`, `archived`, `unmaintained`, version-frozen, or
   removed from default navigation.

If no owner can maintain the result, or two systems both need to edit the same
body, placement is unresolved. Stop before writing.

## Source and view invariant

```text
canonical authoring source
  -> owner review and version history
  -> generator or publisher
  -> portal / catalog / search view
  -> memory / summary / backlink
```

There may be many views but only one canonical authoring source. A view must
identify or link back to its source and owner. Prefer one-way generation or
indexing; do not invent bidirectional synchronization.

## Native owner routes

### Source, schema, and tests

- Local API behavior and implementation-only rationale may belong in source
  comments, docstrings, types, or tests.
- API, event, data, config, and DSL contracts belong in the owner repository's
  machine-readable schema or specification when a machine consumer exists.
- Generated API reference and portals are views of that source, not manually
  maintained parallel tables.
- Do not move a machine-checkable contract into prose merely because `docs/`
  looks more durable.

### Repository root and platform-fixed locations

- Keep short entry and governance files such as `README`, license,
  contribution, security, owner, and agent instructions at the repository or
  directory location recognized by the host and repository policy.
- Keep `CODEOWNERS`, issue/PR templates, community health files, and workflows
  in the platform-recognized root or `.github/` location.
- Stable `AGENTS.md` content is cross-task instruction and routing. Current
  goal IDs, progress, validation results, and task-specific commit/push
  authorization belong to the active task contract or execution plan.
- Fixed discovery precedence is part of the contract; do not relocate these
  files solely to fit a docs taxonomy.

### Owner repository prose

- Put project-specific architecture, feature behavior, migration contracts,
  ADRs, operational runbooks, and project how-to/reference material under the
  owner repository's existing documented layout.
- Component- or operations-specific material may live beside that component or
  operational surface when the same owner and version boundary apply.
- Reuse an existing entry serving the same reader task. Do not create a
  parallel `docs/` tree merely because another repository uses one.
- Before declaring that no entry exists, recursively inspect filenames—not
  every file body—under the repository's declared documentation, component,
  and operations roots. A root-only or arbitrary maximum-depth listing is not
  sufficient when those roots contain nested categories. Then read only the
  plausible candidates.
- When no prose entry exists, first select the reader task and document shape;
  load `../../durable-docs-writing/references/ENGINEERING-DOC-SHAPES.md`.
  Directory examples are proposals subject to repository policy, not global
  defaults.

### Issues, PRs, projects, discussions, and CI

- Keep RFC discussion, task status, open questions, short-term plans, review
  exchanges, reviewer state, and next actions in the issue, PR, project,
  discussion, or designated collaborative design system that owns their
  metadata and lifecycle.
- Keep per-run test counts, logs, screenshots, build output, transient SHAs,
  dashboards, and runtime evidence in CI artifacts, logs, or observability
  systems.
- Do not generically copy these records into `docs/plan/` or `docs/reviews/`.
  An explicit repository policy may designate a versioned proposal or review
  archive, but that is an owner decision, not this skill's fallback.
- After acceptance, promote only the reusable conclusion: a hard-to-reverse
  decision to an ADR, a stable behavior or contract to reference/schema, and an
  operational procedure to a runbook. Leave the discussion and run evidence in
  their native history.

### Independent documentation owners

- Use an independently owned, version-controlled docs repository for
  cross-project developer guides, organization standards, public product docs,
  onboarding, tutorials, or docs tooling that has no natural single code owner.
- Keep service-specific facts in their service sources and link or generate
  them into the independent docs view; do not hand-copy every service's facts.
- Match product-version coupling deliberately. Do not freeze every release by
  default; distinguish current, latest, unreleased, and unmaintained only when
  readers and the owner require it.

### Portals, wikis, and catalogs

- Use portals, API sites, wikis, catalogs, search, alerting, and on-call tools
  for centralized discovery, publication, and operational access.
- Record the canonical source and owner in the view. If the portal itself has
  an independent content owner and review lifecycle, it may be the source for
  that independently owned content—not for imported service facts.

### Dedicated knowledge owners

- Use `llm-wiki` or another dedicated knowledge owner for cross-project
  research, reusable methods, external-source synthesis, and concept
  explanations when that knowledge base owns their review and lifecycle.
- Adopted project rules still belong in the project owner source. The knowledge
  page may explain or cite them without becoming a second project contract.
- Follow the selected knowledge owner's own routing, source, citation,
  redaction, and publication workflow.

### Memory and recall

- Memory owns stable user preferences, local project indexes, path hints,
  cross-session recall summaries, and canonical pointers.
- A useful recall record contains the topic, canonical source/system,
  last-verified date or revision, and a short non-authoritative summary.
- Do not duplicate architecture, API/schema contracts, migration rules,
  runbooks, task state, or review evidence into memory. Recall should send the
  next agent back to the owner source.

### Archive and supersession

- Keep replaced decisions, frozen releases, and historical evidence in the
  owner-approved archive, immutable artifact store, tag, or native task
  history.
- Mark the current source with a forward link when superseded and remove the
  old item from default navigation or search where supported.
- An archive preserves history; it is not the current canonical entry. Do not
  silently fork an outdated page into a new current source.

## User-specified targets

A user-provided path does not automatically prove ownership. If it conflicts
with a machine contract, access boundary, or existing canonical source, report
the conflict and propose the owner-correct target. Follow an explicit exception
only when the user has authority over that owner and accepts the resulting
lifecycle and duplication risk.

## Handoff to writing

Once an internal prose target, facts, language, and authorization are known,
load `durable-docs-writing` and let it own the body. If the selected source is
schema, tests, code, an issue/PR/project record, CI, or another platform-native
object, route to the workflow that owns that object instead of asking
`durable-docs-writing` to manufacture a shadow page.
