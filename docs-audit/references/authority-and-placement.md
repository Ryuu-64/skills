# Authority and Placement

Read this reference before classifying source/view, platform-contract, owner, or lifecycle findings. The audit remains repository-bounded and read-only.

## Role Map

Classify a surface by behavior and evidence, not by directory alone:

| Role | Meaning | Evidence to seek |
| --- | --- | --- |
| Canonical authoring source | The body an accountable owner edits, reviews, and versions. | Edit instructions, review path, owner, version history, generator input, explicit canonical marker |
| Published or generated view | A rendered or generated copy consumed by readers. | Generated banner, build or publish config, source link, one-way pipeline |
| Catalog, search, or portal view | A discovery and navigation surface. | Catalog metadata, indexed source URL, portal integration, read-only presentation |
| Machine or platform contract | A file or system whose location or schema changes tool behavior. | Platform documentation, repository rules, CI behavior, parser/config references, tests |
| Collaboration state | Proposal, task, review, run status, or evidence tied to an active workflow. | Issue, PR, project, discussion, CI run, artifact metadata |
| Recall or index view | A summary, backlink, or memory that helps readers find the source. | Canonical pointer, last-verified marker, deliberately incomplete summary |
| Archive | Frozen or superseded history that is not a current entry point. | `archived`, `superseded`, replacement link, immutable version or tag |

## `source-view-confusion`

Report this finding when evidence shows one or more of:

- two locations invite edits to the same active body or both claim to be canonical;
- a generated, portal, catalog, search, or recall view is presented as an independent authoring source;
- instructions send changes from the source to a derived view and then back into the source, or tell maintainers to edit the view instead of its generator input;
- a published or indexed view omits or contradicts its canonical-source backlink, owner, or version in a way that can create competing authority;
- a manual copy is described as synchronized but no one-way generation or reconciliation path exists.

Do not report confusion merely because the same content is visible in several places. Multiple read-only views are healthy when they point to one authoring source and the update direction is one-way.

When repairing confirmed confusion, restore a one-way source-to-view flow and a reader-visible canonical-source identity or backlink on the derived view. A build comment, hidden marker, or generator constant proves provenance but does not give portal readers a usable backlink.

## `platform-contract-misplacement`

First prove that a machine or platform recognizes a particular file, schema, or system. Then compare the claimed authority:

- persistent agent instructions may belong in the applicable `AGENTS.md`; an ordinary guide can explain or link to those rules but is not automatically loaded;
- repository metadata and community-health files may have root or platform-defined locations;
- GitHub templates, ownership, workflows, and automation contracts may require `.github/` paths;
- task status, review dialogue, temporary plans, and run evidence retain their native issue, PR, project, discussion, CI, or artifact semantics;
- API, event, data, and validation contracts may be owned by schema, source, configuration, or tests; prose is an explanation or generated reference unless the repository declares otherwise.

These examples are candidate surfaces, not universal placement verdicts. A familiar filename, an absent `.github/` directory, or prose under `docs/` is insufficient by itself. Confirm the target platform, repository convention, consumer, or conflicting behavior. If the consumer or owner cannot be verified, use `unknown`, `needs verification`, or `needs-owner`.

Healthy layouts may include prose beside machine sources. Report a problem only when prose claims machine effect, competes as the write target, or contradicts the effective contract.

## Lifecycle and Owner Continuity

For each moved, renamed, superseded, archived, or duplicated topic, check:

1. exactly one active canonical authoring source, or an explicit division of authority;
2. an identifiable owner or a clearly recorded owner gap;
3. a current navigation entry from advertised indexes;
4. backlinks, redirects, or replacement pointers from old and derived locations where readers may still arrive;
5. lifecycle state such as active, superseded, archived, or unmaintained;
6. removal or demotion of obsolete pages from current search, catalog, and default navigation when verifiable.

A missing owner is not always a confirmed defect: record `needs-owner` when repository evidence cannot identify who decides. A moved page without backlinks or redirects is confirmed only when the old route or advertised inbound link is visible. Otherwise report the backlink surface as not inspected.

## Scope Boundary

The default audit boundary is the user-named repository or document set. An external view enters the evidence boundary only when:

1. an in-scope document explicitly advertises or links it;
2. it can be inspected read-only with available access; and
3. the check is limited to source backlink, owner/version/lifecycle signal, and consistency with the in-scope source.

If any condition fails, name the skipped view and evidence gap. Do not enumerate other portals, wikis, catalogs, memories, issue trackers, or repositories; do not assign their governance; do not write back to them.

## Evidence Decision

| Evidence state | Result |
| --- | --- |
| Direct consumer/config plus conflicting location or behavior | `confirmed` |
| Multiple converging signals but a platform, owner, or runtime surface is unavailable | `likely` |
| Directory/name convention only, or advertised external view is unavailable | `unknown` / `needs verification` |
| Choosing canonical source, owner, deletion, or lifecycle requires authority | `needs-owner` |

Keep severity separate. A potentially dangerous contract with unavailable platform evidence can be high impact and still `unknown`.
