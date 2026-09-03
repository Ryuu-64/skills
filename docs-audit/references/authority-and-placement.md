# Edit Locations and Enforced Behavior

Read this reference before reporting uncertainty about which file to edit, generated copies, files that control tool behavior, ownership, or document status. The audit remains limited to the named repository or document set and stays read-only.

## Identify What Each File or System Does

Use behavior and evidence, not directory names alone:

| Item | What it does | Evidence to seek |
| --- | --- | --- |
| File maintainers edit | This is the file where an accountable maintainer reviews and accepts changes to the topic. | Edit notice, review path, owner, version history, generator input |
| Generated or published copy | Readers consume this rendered or copied output, but maintainers change its input instead. | Generated-file banner, build or publish configuration, link to the input file, one-way generation step |
| Portal, catalog, or search entry | This helps readers discover content stored elsewhere. | Indexed file or URL, portal integration, read-only presentation |
| Code or configuration that controls behavior | Changing this code, configuration, API definition, database structure, test, CI workflow, or tool-specific file changes what the software or platform does. | Code references, parser or loader behavior, CI runs, tests, platform documentation |
| Collaboration record | This records a proposal, task, review, run status, or evidence for active work. | Issue, pull request, project, discussion, CI run, artifact metadata |
| Index or summary | This helps readers find a maintained file and may intentionally omit detail. | Link to the maintained file, last-checked date, explicit summary scope |
| Archive | This preserves old or replaced content and is not a current entry point. | `archived` or `superseded` status, replacement link, immutable version or tag |

## When Readers Cannot Tell Which File to Edit

Report a problem when evidence shows one or more of these concrete conditions:

- two locations both tell maintainers to edit the same active content;
- a generated page, portal entry, catalog result, search result, or summary is presented as independently editable;
- instructions tell maintainers to edit generated output and copy the result back to its input;
- a published or indexed copy does not tell readers which file to edit, or points to the wrong file;
- two manually maintained copies are described as synchronized, but they disagree or have no stated reconciliation process.

Do not report a problem merely because the same content appears in several places. Multiple copies are acceptable when evidence shows that only one file is edited, other copies are generated or read-only, and readers can find the file where changes should be proposed.

For a confirmed problem, recommend one maintained input and one-way publication to every copy. Each generated or published copy should visibly name and link to the file to edit. A hidden build comment or generator constant proves how the file was produced, but it does not help a reader propose a change.

## When Documentation Claims to Control Behavior

First identify the exact behavior and prove what controls it. Useful evidence includes code paths, configuration readers, API definitions, database structures, tests, CI workflow files, and platform documentation for files loaded from fixed locations. Then compare that evidence with what the prose claims.

Examples:

- persistent agent instructions may be loaded from the applicable `AGENTS.md`; an ordinary guide may explain or link to those instructions but should not claim that the agent loads the guide;
- repository metadata and community-health files may be read only from root or platform-defined locations;
- GitHub templates, ownership rules, workflows, and automation may be read from specific `.github/` paths;
- task status, review discussion, temporary plans, and run evidence remain in the issue, pull request, project, discussion, CI run, or artifact that records them;
- API behavior, event fields, stored data, and validation rules may be determined by code, configuration, API definitions, database structures, or tests; prose can explain them and link to the relevant files.

These are investigation leads, not automatic findings. A familiar filename, an absent `.github/` directory, or prose under `docs/` is insufficient. Confirm the named tool or platform, repository convention, file reader, or contradictory runtime behavior. If that evidence or the owner cannot be verified, use `unknown`, `needs verification`, or `needs-owner`.

Documentation may sit beside the files that control behavior. Report a problem only when the prose claims that editing it changes behavior, sends maintainers to the wrong file, or contradicts the verified implementation.

## Ownership, Moves, and Replacements

For each moved, renamed, replaced, archived, or duplicated topic, check:

1. which file maintainers should edit, or whether the responsibility is explicitly divided;
2. who owns the decision, or whether that owner is unknown;
3. whether advertised indexes reach the current file;
4. whether old and generated locations send readers to the replacement when readers can still arrive there;
5. whether each location is marked active, replaced, archived, or unmaintained;
6. whether obsolete pages have been removed or demoted from current search, catalogs, and default navigation when those systems are available for inspection.

A missing owner is not always a confirmed defect. Use `needs-owner` when repository evidence cannot identify who decides. A missing link or redirect is confirmed only when the old route or an advertised inbound link is visible. Otherwise state that the relevant route was not inspected.

## Scope Boundary

An external copy enters the audit only when:

1. an in-scope document explicitly advertises or links it;
2. it can be inspected read-only with available access; and
3. the check is limited to its link back to the file maintainers edit, owner/version/status notice, and consistency with that file.

If any condition fails, name the skipped copy and the evidence gap. Do not search for unrelated portals, wikis, catalogs, memories, issue trackers, or repositories; do not assign their governance; do not write back to them.

## Evidence Decision

| Evidence available | Result |
| --- | --- |
| Direct loader, parser, CI, or generator evidence plus a conflicting file or instruction | `confirmed` |
| Several consistent clues but a required tool, platform, owner, or runtime check is unavailable | `likely` |
| Directory or filename convention only, or an advertised external copy is unavailable | `unknown` / `needs verification` |
| A maintainer must choose the file to edit, owner, deletion, or document status | `needs-owner` |

Keep severity separate. A potentially dangerous instruction can have high impact while its correctness remains `unknown` because the controlling system could not be checked.
