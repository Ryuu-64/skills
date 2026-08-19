---
name: goal-framer
description: "Use when the user asks to turn a vague intent, delegated task, or platform goal into an executable, verifiable objective, or asks whether a platform's goal feature fits the work."
metadata:
  version: "2.1.0"
  source: "Original by Ryuu"
  tags: "goal, planning, delegation, validation"
---

# Goal Framer

Compress an underspecified intent into an executable, verifiable objective with a clear stopping point.

## Platform goals

When a request involves Codex Goal, you MUST read [Codex Goal](references/codex-goal.md).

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
