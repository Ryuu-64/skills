# Instruction and Artifact Placement

This reference answers only the ownership question that precedes skill design: whether an instruction or artifact policy belongs in a reusable skill protocol. It does not replace project-document information architecture, repository governance, or platform specifications.

## Decision inputs

Establish the following first:

1. **Owner**: Who may approve, maintain, and retire this rule or artifact?
2. **Reuse scope**: Is it stable across projects, or does it describe only one repository, team, or current task?
3. **Lifecycle**: Is it a long-lived invariant, or a Goal, progress record, authorization, checkpoint, or one-time evidence?
4. **Execution**: Does an Agent need to judge and act after a condition is met, or can tooling enforce it mechanically?
5. **Consumer**: Does a host, platform, or schema require fixed fields and a fixed location?

If owners conflict or two locations both seek to be editable sources of truth, stop encoding the rule and select one canonical owner first.

## Minimum placement

- **Skill**: A cross-project task protocol that activates conditionally from task intent and requires Agent judgment or execution. Only after this placement is accepted should work continue on its single responsibility, routing, protocol, and evals.
- **`AGENTS.md` / project docs**: Repository-specific, long-lived invariants, commands, forbidden paths, and conditional navigation. Keep `AGENTS.md` as a short entry; let documentation owned by the project carry the detailed contract.
- **Goal / ExecPlan / issue / task contract**: The current Goal, progress, temporary scope, one-time authorization, verification result, and checkpoint timing. This state changes during execution and does not belong in long-lived agent guidance.
- **Formatter / linter / CI / hook / platform protection**: Formatting, static rules, and protection boundaries that can be checked or enforced deterministically. A skill may require running the gate, but prose is not enforcement.
- **Platform-defined location**: Metadata, schema, templates, and interface files consumed by a host or tool. Preserve the platform-required path and shape. Interface metadata generation and packaging for a skill package belongs to the applicable generator; other artifacts belong to their corresponding creator or platform tool.
- **Specialized knowledge owner**: Cross-project references, research, organization standards, or a complete document-location matrix that does not form an executable task protocol should live in an independent knowledge base, governance repository, or documentation owner. A skill references it only when needed.

Keep one canonical source for each rule. A skill must not copy repository facts, current task state, tool configuration, or platform metadata into a second source of truth.

## Artifact declarations from producing skills

When correct skill behavior materially depends on an artifact's destination, the skill that produces that artifact may declare a minimum contract:

- artifact class;
- owner or recipient;
- lifecycle or promotion event;
- persistence default;
- which repository, task, or platform policy decides the concrete destination.

For example, review evidence is temporary by default and an accepted decision is durable by default, but being generated does not mean being accepted. Declare only fields that affect this skill's behavior. Do not copy a complete documentation-placement matrix, directory manual, or every platform rule into every producing skill.

## Review result

Return a bounded placement judgment:

```text
content: <instruction or artifact policy under review>
owner: <canonical owner>
destination: <Skill | repository guidance/docs | task system | tooling | platform location | knowledge owner>
reason: <reuse scope, lifecycle, execution mode, or consumer>
next: <if Skill, continue responsibility/routing/protocol/eval; otherwise stop skill encoding>
unknown: <unresolved owner or platform conflict>
```

Placing content in another system does not authorize this skill to write or modify that system. It only ends the current skill-placement judgment.
