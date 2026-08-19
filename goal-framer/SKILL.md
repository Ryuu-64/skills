---
name: goal-framer
description: "Use when the user asks to turn a vague intent, subagent task, or Codex Goal into an executable, verifiable objective, or asks whether Codex Goal is appropriate. Owns carrier selection and goal framing only; approved execution, design tradeoffs, and Goal lifecycle management are out of scope."
metadata:
  version: "2.0.1"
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

- `Objective`: one observable outcome.
- `Constraints`: combine scope, non-goals, context, and authorization boundaries provided by the user.
- `Completion and verification`: pair success criteria with the commands, tests, or artifacts that prove them.
- `Stop conditions`: include only for work spanning turns, external dependencies, or task-specific risks.

Omit fields that do not apply. Do not invent permissions, budgets, environments, or implementation choices. Ask one blocking question only when missing information would materially change the objective.

When the user explicitly authorizes creation of a Codex Goal, pass the final self-contained contract verbatim as `create_goal.objective`; do not replace it with a summary or a reference to earlier chat. Otherwise return only the objective text.
