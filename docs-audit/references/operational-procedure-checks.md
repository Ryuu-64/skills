# Operational Procedure Checks

Load this reference only when the scoped material asks readers to carry out a
task: for example a runbook, how-to, troubleshooting procedure,
migration/recovery instruction, or task-oriented reference. This is a
read-only audit for task executability, not a controlled-language linter and
not authorization to rewrite instructions.

## Decision rule

Report a task-execution problem only when all of the
following are evidenced:

1. an identifiable reader task, actor, or operational outcome is in scope;
2. a specific location makes that task materially harder to complete, verify,
   stop, or recover safely; and
3. the report can name the smallest repair direction without inventing missing
   facts or performing the repair.

Otherwise record no finding, or an evidence gap when a required external page,
runtime check, owner, or file that defines a safety condition cannot be inspected. Severity follows the
failed task and credible consequence, not the number of prose symptoms. A
minor ambiguity with a local, reversible consequence is normally `low`; an
unverifiable release, data, migration, or recovery action may be `medium` or
`high` when the consequence is evidenced. Do not use `critical` without clear
dangerous operational evidence.

## Signals to inspect

Use these as focused questions, not a checklist that creates one finding per
sentence.

| Signal | Report only when it affects the task | Evidence and minimal repair direction |
| --- | --- | --- |
| Term drift | The same operational object, environment, command, state, role, or artifact is named differently and a reader could select the wrong thing or fail to correlate steps. | Cite both locations and the task confusion; ask the follow-up writing task to choose and define one term or cross-reference an intentional distinction. |
| Ambiguous actor or reference | A pronoun, omitted subject, or vague role leaves responsibility for a consequential action, handoff, approval, or observation unclear. | Cite the wording and affected actor task; ask the writing task to name the actor or referent. Do not flag harmless prose whose referent is local and unmistakable. |
| Hidden prerequisite | A step assumes required access, starting state, input, dependency, maintenance window, backup, approval, or preceding command that a reasonable reader cannot infer from the in-scope procedure. | Cite the command/action and the missing condition; ask the owner or writing task to state the condition or link to the verified prerequisite. Do not invent credentials, values, or policy. |
| Compound step | One numbered step mixes independently actionable commands, checks, branches, or recoveries so a reader cannot tell what completed before an error or which result controls the next action. | Cite the exact step and failure boundary; ask the writing task to separate the actions or label the branch/result boundary. A compact atomic shell pipeline is not automatically a finding. |
| Mixed control flow | Conditions, actions, expected results, and exception handling are blended such that the reader cannot tell when to act, what outcome to expect, or what path follows a failed condition. | Cite the affected condition/action/result; ask the writing task to make their order and branch explicit. Necessary caveats and conditional detail are not redundancy. |
| Missing verification, stop, or rollback condition | The procedure asks for a state-changing, consequential, or failure-prone action but does not give the reader an available way to verify success, stop before harm, or recover after a defined failure. | Cite the action and missing control point; ask the owner or writing task to add the authoritative verification, stop threshold, or rollback/reference. Do not require a rollback for a read-only, reversible, or explicitly no-rollback task without evidence that one is needed. |

## Boundaries and existing dimensions

- `accuracy` and `freshness` own claims contradicted by current code, config,
  tests, or history. A different term is an operational finding only when task
  interpretation fails, not merely because a preferred vocabulary exists.
- Problems about two files both inviting edits, or instructions that send
  changes from generated output back to its input, belong in the edit-location
  finding. Problems where prose claims behavior actually controlled by code,
  configuration, API definitions, database structures, tests, CI, or a file
  loaded by a named tool belong in the docs-versus-implementation finding. Do
  not duplicate either as a task-execution finding.
- `reader-task-fit`, `documentation-type`, and `size-and-navigability` own page
  selection and navigation failures. Use this dimension only for a concrete
  operational step or control point inside an otherwise relevant procedure.
- ADRs, feature/design documents, trade-off analyses, and public articles are
  normally out of scope for these signals. Do not penalize them for long
  sentences, passive voice, semicolons, authorial voice, or carefully qualified
  explanations. A task-oriented reference can be in scope only for the parts
  that direct an operational action.

## What Each Finding Must Include

Each finding must state, in one record:

- exact file and step, heading, line range, command, or quoted fragment;
- the reader task and consequence affected;
- observed evidence, plus any missing evidence kept as `unknown`, `needs
  verification`, or `needs-owner`;
- the smallest repair direction, such as naming an actor, exposing a
  prerequisite, splitting a branch, or linking the verified rollback procedure.

Never rewrite, rename, reorder, or add procedure text during this audit. Do not
turn style preferences into findings: long sentences, semicolons, passive
voice, generic "AI" style, and an intentional qualifier have no finding unless
the evidence above shows a reader-task failure.

## Notes for a Later Repair

When this audit finds a task-execution problem, the repair notes must state
what the follow-up writer needs to make explicit: the actor
or term, prerequisite, ordered action and branch, expected verification, and
applicable stop, rollback, or escalation control. The handoff must not invent
commands, thresholds, owners, or recovery facts that the audit could not
verify. If the required control is owned outside the repository, record that
owner or evidence gap and leave the actual change to the separately authorized
repair task.
