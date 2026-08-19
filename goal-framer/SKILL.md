---
name: goal-framer
description: "Use when the user asks to turn a vague intent, subagent task, or Codex Goal into an executable, verifiable objective, or asks whether Codex Goal is appropriate."
metadata:
  version: "2.0.2"
  source: "Original by Ryuu"
  tags: "goal, planning, delegation, validation"
---

# Goal Framer

Compress an underspecified intent into an executable, verifiable objective with a clear stopping point.

## Selection

- When the user only asks whether to use Codex Goal, recommend it only if the work must continue across turns and has a verifiable stopping condition. Otherwise recommend direct execution or an objective contract. Answer with one conclusion and a brief reason.

## Objective contract

Include only applicable fields:

```text
Objective:
Constraints:
Completion and verification:
Stop conditions:
```

- `Objective` MUST describe one observable outcome.
- `Constraints` MUST capture the limits the user gave.
- `Completion and verification` MUST state how success will be verified.
- `Stop conditions` MUST state when work should stop before completion.

If the user asks you to create a Codex Goal, `create_goal.objective` MUST contain the full goal text.
