# Routing

Responsibility determines whether a skill should exist. `description` determines whether it is loaded. Define the boundary before choosing wording.

## Four inputs

1. **Single responsibility**: What one class of Agent behavior does this skill change?
2. **Positive cases**: How will users express requests that should activate it?
3. **Negative cases**: Which similar requests should not activate it, and where should they route instead?
4. **Outcome**: What judgment, protocol, or result does activation produce?

If the negative cases cannot be stated, the boundary is not yet separated clearly enough.

## Minimum description

```yaml
description: "Use when <trigger>. <action or outcome>. Prefer <adjacent skill> when <necessary boundary>."
```

- **Trigger**: User intent, task state, or symptom; not merely a list of topic words.
- **Action/outcome**: What loading the skill resolves.
- **Boundary**: Include only when an adjacent skill is easy to confuse with this one.
- **Workflow**: Keep it in the body, not in `description`.

## Routing cases

At minimum, write:

- two realistic requests that should activate the skill;
- two similar-looking requests that should not activate it;
- one boundary case for each adjacent skill;
- eval coverage for these cases after a description or responsibility change.

Positive hits alone are insufficient. Both missed activation and accidental activation are routing regressions.

## Common boundaries

| Type | Owns | Does not own |
|---|---|---|
| Design/quality skill | Responsibility, routing, protocol, validation evidence | Initialization or platform-file generation |
| Scaffolding/generator skill | Directories, resources, metadata, templates | Deciding quality boundaries for the user |
| Coordination skill | Entry conditions, subprocess selection, minimum sequencing | Copying the detailed rules of execution skills |
| Execution skill | One protocol or judgment | Overall coordination |

Keep one source of truth for each rule. Express boundaries in terms of responsibility, not whether a directory contains a particular file.
