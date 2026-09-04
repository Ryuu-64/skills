# Maintainer and Edit Placement

Use this reference after proposing the team or person responsible. It selects
the file or system record they edit and its lifecycle; it is not a universal
repository directory template.

## Seven placement gates

Apply every gate in order. A later convenience must not override an earlier
maintenance or location requirement.

1. **Maintainer** — Which team or person can approve, correct, and retire this
   fact? Choose a file or system record they already maintain.
2. **Version coupling** — Must the content match a particular code, schema,
   config, release, service, or product version? Strongly coupled facts stay in
   the same version coordinate; cross-project material with an independent
   maintaining team may use an independent docs or knowledge repository.
3. **Stability and lifecycle** — Separate stable facts from proposals, task
   progress, review exchanges, run output, and other time-bound state. Keep
   active state in the issue, PR, project, discussion, CI run, or evidence
   system that records it.
4. **Edit location and read-only copies** — Decide which file or system record
   maintainers edit and review. A portal, generated site, catalog, search index,
   mirror, summary, or memory record may expose it without becoming another
   editable copy.
5. **Required file, API, or schema location** — Honor the path, object type, or
   format consumed by a validator, generator, API, or host before human
   directory preferences.
6. **Access and redaction** — Put unredacted material only where its maintaining
   team and intended readers are authorized. Publish a redacted output or
   restricted read-only copy instead of copying secrets or internal details
   into a broader editable location.
7. **Supersession and archive** — Define how the current entry becomes
   `superseded`, `deprecated`, `archived`, `unmaintained`, version-frozen, or
   removed from default navigation.

If no team or person can maintain the result, or two systems both need to edit
the same body, placement is unresolved. Stop before writing.

## One edit location

```text
team or person responsible
  -> file or system record they edit and review
  -> generator or publisher
  -> read-only portal / catalog / search output
  -> memory pointer / summary / backlink
```

There may be many generated or indexed outputs but only one place where the
fact is edited. Each output must identify or link back to that file or system
record and the responsible team. Prefer one-way generation or indexing; do not
invent bidirectional synchronization.

## Placement routes

### Code, schema, and tests

- Local API behavior and implementation-only rationale may belong in source
  comments, docstrings, types, or tests.
- API, event, data, config, and DSL definitions belong in the machine-readable
  schema or specification file consumed by the validator, generator, or
  runtime used by the responsible team.
- Name the accepted schema path or API object type. Generated API references
  and portals are read-only outputs, not manually maintained parallel tables.
- Do not move a validator-checked definition into prose merely because `docs/`
  looks more durable.

### Repository root and platform-fixed locations

- Keep short entry and governance files such as `README`, license,
  contribution, security, maintainer, and agent instructions at the repository
  or directory location recognized by the host and repository policy.
- Keep `CODEOWNERS`, issue/PR templates, community health files, and workflows
  in the platform-recognized root or `.github/` location.
- Stable `AGENTS.md` content is cross-task instruction and routing. Current
  goal IDs, progress, validation results, and task-specific commit/push
  authorization belong to the active task record or execution plan.
- Fixed discovery precedence is part of the location requirement; do not
  relocate these files solely to fit a docs taxonomy.

### Repository prose

- Put project-specific architecture, feature behavior, migration requirements,
  ADRs, operational runbooks, and project how-to/reference material under the
  existing documented layout of the repository maintained by the responsible
  team.
- Component- or operations-specific material may live beside that component or
  operational surface when the same team and version boundary apply.
- Reuse an existing entry serving the same reader task. Do not create a
  parallel `docs/` tree merely because another repository uses one.
- Before declaring that no entry exists, recursively inspect filenames—not
  every file body—under the repository's declared documentation, component,
  and operations roots. A root-only or arbitrary maximum-depth listing is not
  sufficient when those roots contain nested categories. Then read only the
  plausible candidates.
- When no prose entry exists, first select the reader task and document shape;
  load `../../durable-docs-writing/references/engineering-doc-shapes.md`.
  Directory examples are proposals subject to repository policy, not global
  defaults.

### Issues, PRs, projects, discussions, and CI

- Keep RFC discussion, task status, open questions, short-term plans, review
  exchanges, reviewer state, and next actions in the issue, PR, project,
  discussion, or designated collaborative design system record that stores
  their metadata and lifecycle.
- Keep per-run test counts, logs, screenshots, build output, transient SHAs,
  dashboards, and runtime evidence in CI artifacts, logs, or observability
  systems.
- Do not generically copy these records into `docs/plan/` or `docs/reviews/`.
  An explicit repository policy may designate a versioned proposal or review
  archive, but the responsible team must choose it; it is not this skill's
  fallback.
- After acceptance, promote only the reusable conclusion: a hard-to-reverse
  decision to an ADR, a stable behavior or API/schema definition to
  reference/schema, and an operational procedure to a runbook. Leave the
  discussion and run evidence in their native history.

### Independent documentation teams

- Use a version-controlled docs repository maintained by an independent team for
  cross-project developer guides, organization standards, public product docs,
  onboarding, tutorials, or docs tooling that has no single responsible code
  team.
- Keep service-specific facts in the files or systems maintained by each service
  team and link or generate them into the published docs; do not hand-copy
  every service's facts.
- Match product-version coupling deliberately. Do not freeze every release by
  default; distinguish current, latest, unreleased, and unmaintained only when
  readers and the maintaining team require it.

### Portals, wikis, and catalogs

- Use portals, API sites, wikis, catalogs, search, alerting, and on-call tools
  for centralized discovery, publication, and operational access.
- Record the responsible team and exact editable file or system record in each
  published or indexed copy. If a separate team edits and reviews distinct
  portal content there, the portal may be the edit location for that content—not
  for imported service facts.

### Dedicated knowledge teams

- Use another knowledge repository maintained by a dedicated team for
  cross-project research, reusable methods, external-source synthesis, and
  concept explanations when that team handles their review and lifecycle.
- Adopted project rules still belong in the project file or system maintained by
  the responsible team. The knowledge page may explain or cite them without
  becoming a second project rule.
- Follow the selected knowledge repository's routing, source, citation,
  redaction, and publication workflow.

### Memory and recall

- Memory stores stable user preferences, local project indexes, path hints,
  cross-session recall summaries, and pointers to the maintained file or system
  record.
- A useful recall record contains the topic, exact editable file or system
  record, responsible team, last-verified date or revision, and a short
  read-only summary.
- Do not duplicate architecture, API/schema definitions, migration rules,
  runbooks, task state, or review evidence into memory. Recall should send the
  next agent back to the file or system where maintainers make changes.

### Archive and supersession

- Keep replaced decisions, frozen releases, and historical evidence in the
  archive, immutable artifact store, tag, or native task history approved by
  the responsible team.
- Mark the current file or record with a forward link when superseded and
  remove the old item from default navigation or search where supported.
- An archive preserves history; it is not the file or system record maintainers
  update for current information. Do not silently fork an outdated page into a
  new current record.

## User-specified targets

A user-provided path does not automatically prove that the responsible team or
consuming tool uses it. If it conflicts with a required validator/generator
path, API object or schema, access boundary, or existing edit location, report
the conflict and propose the file or system record used by the responsible
team. Follow an explicit exception only when the user can authorize changes to
that team-maintained file or system and accepts the resulting lifecycle and
duplication risk.

## Handoff to writing

Once an internal prose target, facts, language, and authorization are known,
load `durable-docs-writing` and let it handle the body. If the selected target is
schema, tests, code, an issue/PR/project record, CI, or another platform-native
object, route to the workflow responsible for that object instead of asking
`durable-docs-writing` to manufacture a shadow page.
