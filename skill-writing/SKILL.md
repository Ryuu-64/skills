---
name: skill-writing
description: "Use when deciding or reviewing a reusable skill's responsibility, activation boundary, core instructions, resource layout, or evaluation plan. Produces a concise, testable skill design or review. Do not use for scaffolding an approved design, ordinary copy edits, or repository evaluation operations."
metadata:
  version: "8.0.1"
  author: "Ryuu"
  source: "Original by Ryuu; informed by mattpocock/skills and obra/superpowers"
  tags: "skill, authoring, design, review"
---

# Skill Writing

Design or review the protocol of one reusable skill. Keep generic evaluation
infrastructure out of ordinary target skills. A dedicated evaluator skill may
bundle the reusable runner, evidence contract, backends, and their own tests.

## Scope

This skill owns judgments about:

- whether a repeatable behavior belongs in a reusable skill;
- the skill's single responsibility and adjacent boundaries;
- activation through `name` and `description`;
- the default instruction sequence and degree of freedom;
- placement of task-facing references, scripts, and assets;
- a proportional evaluation plan for the skill's behavior.

It does not own package scaffolding, interface metadata generation, installation,
implementation of an approved design, ordinary meaning-preserving copy edits,
or operation of an evaluator such as `evaluate-skills`.

## Design workflow

1. Collect concrete examples: at least two realistic requests that should use
   the skill and two similar requests that should not.
2. Apply the fit check. A reusable skill is justified when the behavior recurs
   across contexts, activates conditionally from task intent, and requires Agent
   judgment or execution. Repository facts, current task state, platform-owned
   metadata, and mechanically enforceable rules need a different owner.
3. State one responsibility as an observable behavior change. Name the closest
   adjacent boundary and where excluded requests go without copying that
   neighbor's protocol.
4. Write `description` from user intent: trigger first, then action or outcome,
   then only the boundary needed to prevent likely confusion. Do not put the
   workflow or a keyword inventory in frontmatter.
5. Put the default action and decision order in `SKILL.md`. Put details in a
   direct reference only when a clear task condition makes them necessary.
   Keep references focused and one level deep.
6. Keep an instruction only when removing it would change activation, a
   decision, a blocking condition, an output, or verifiable evidence.
7. Exclude generic Agent discipline, adjacent-skill methods, historical
   rationale, and hypothetical future behavior from operational instructions.
8. Add defensive constraints incrementally when user feedback from actual use
   identifies a concrete failure or material risk. Scope each addition to that
   observed problem.
9. Add a script only when the skill directly needs a repeated, deterministic
   operation. Document its runtime and failure behavior. An ordinary target
   skill does not bundle a shared validator or runner; a dedicated evaluator
   owns those mechanics and keeps target-specific cases outside its runtime.
10. Match instruction freedom to the task: use exact steps for fragile
   operations, bounded choices for configurable workflows, and principles for
   judgment-heavy work.
11. Design the smallest evaluation set that can disprove the responsibility,
   routing, and core behavior claims. Read [Evaluation](references/evaluation.md)
   when evaluation design or evidence is part of the request.
12. Read [Multilingual Design](references/multilingual.md) only when selecting or
   migrating the language of a skill's identifier, routing text, instructions,
   or output policy.

Follow the [Agent Skills specification](https://agentskills.io/specification)
for portable frontmatter and bundle structure. Repository policy may add local
constraints but must remain a separate source of truth.

## Review workflow

For an existing skill:

1. Inspect its entry, directly linked resources, and representative evaluations.
2. Separate current evidence from proposed improvements.
3. Report duplicated rules, unclear ownership, unnecessary resources, and
   behavior claims unsupported by tests.
4. Preserve read-only scope unless the user explicitly authorizes changes.

## Output

Return a bounded design or review containing:

- responsibility and non-responsibilities;
- should-use and should-not-use examples;
- proposed `description` when routing changes;
- core workflow and conditional resource map;
- proportional evaluation cases;
- unresolved assumptions or evidence gaps.

Do not call a skill validated merely because its files parse or its structure is
valid. State exactly which behavior evidence exists and which behavior was not
run.
