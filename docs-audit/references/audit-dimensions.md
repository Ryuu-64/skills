# Audit Dimensions

Use this reference to classify docs-audit findings. Report only findings that have evidence or an explicit evidence gap.

## Dimensions

| Dimension | Check | Typical Evidence |
| --- | --- | --- |
| Accuracy | Docs contradict current code, config, schema, tests, ADRs, scripts, or commands. | Source files, config files, schema, tests, command output, ADRs |
| Freshness | Docs describe old paths, commands, dependencies, lifecycle states, release procedures, or behavior. | Git history, current tree, package scripts, CI config, changelog |
| Redundancy | Multiple pages cover the same topic and either diverge or create maintenance load. | Similar headings, near-duplicate paragraphs, topic maps, repeated procedures |
| Navigation | Readers cannot reach important docs from the advertised entry points, or links/routes are stale. | `README.md`, `docs/README.md`, index files, link checks |
| Ownership | The likely maintainer, module owner, or canonical source is unclear. | `CODEOWNERS`, module layout, frontmatter, ADRs, commit history |
| Lifecycle | Draft, accepted, deprecated, superseded, stale, archived, or deleted status is missing or contradictory. | ADR state, status fields, replacement links, timestamps |
| Documentation Type | Tutorial, how-to, reference, and explanation content are mixed in ways that confuse reader intent. | Page structure, reader task, headings, Diataxis-style type boundary |
| Traceability | Strong claims lack a source of truth or cannot be verified later. | ADR links, issue/PR references, code/schema paths, external standards |

## Recommendation Types

- `delete`: clearly obsolete or harmful content with a better canonical source.
- `merge`: duplicate docs should be consolidated into one canonical page.
- `move`: content belongs under a different docs area or index.
- `rewrite`: target content is useful but inaccurate, confusing, or structurally mixed.
- `mark-stale`: facts cannot be safely updated yet, but readers need a warning.
- `needs-owner`: maintainer decision needed before changing canonical source, lifecycle, or deletion.
- `no-action`: checked and acceptable, often noted for high-risk areas.

## Evidence Levels

- `confirmed`: direct proof from repository docs, code, config, schema, tests, ADRs, commands, or commit history.
- `likely`: strong converging evidence but one validation surface is missing.
- `unknown`: suspicious but not enough evidence to treat as an issue.
- `needs-owner`: the next step is an ownership or product decision, not more agent inference.

## Reporting Standard

Do not collapse evidence level into severity. A high-severity suspected deployment error with weak evidence is `unknown` or `needs-owner`, not `critical confirmed`.
