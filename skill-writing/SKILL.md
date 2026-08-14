---
name: skill-writing
description: "Use only when the requested outcome is a design or validation judgment about whether a proposed rule or artifact policy belongs in a reusable skill, or about a skill's responsibility, routing, instruction protocol, instruction-language choices, eval evidence, or canonical baseline contract. Produces a bounded, testable protocol and blocks unsupported claims. Implementing an already-approved specification and ordinary meaning-preserving copy edits are outside this responsibility."
compatibility: "All bundled validation and evaluation scripts require exactly Python 3.14.6 with PyYAML; behavioral validation also requires an eval runner, CI adapter, or non-interactive isolated Agent run"
metadata:
  version: "7.0.0"
  author: "Ryuu"
  source: "Original by Ryuu; informed by mattpocock/skills and obra/superpowers"
  tags: "skill, authoring, meta, validation"
---

# Skill Writing

When designing or reviewing a reusable skill, cumulatively load only the references directly matched by the current task. Do not preload unrelated references. When multiple conditions apply, read every matching reference.

| Current task | Read in full |
|---|---|
| Placement of a new instruction or artifact policy | [Placement](references/placement.md) |
| Responsibility, adjacent boundaries, description, or routing cases | [Routing](references/routing.md) |
| An oversized main file, resource separation, or progressive disclosure | [Structure](references/structure.md) |
| Constraint-heavy, meta, safety, or anti-pattern-dense design | [Anchoring](references/anchoring.md) |
| Scripts, system commands, filesystem operations, or cross-platform claims | [Portability](references/portability.md) |
| Frontmatter fields or the official specification | [Frontmatter](references/frontmatter.md) |
| `name`, `description`, instruction body, or output language | [Language](references/language.md) |
| Evals, assertions, graders, validation scope, or completion status | [Validation](references/validation.md) |
| Baseline schema, acceptance, current / attempt / legacy | [Validation](references/validation.md) and [Baselines](references/baselines.md) |
