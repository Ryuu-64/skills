---
name: evaluate-skills
description: "Use when the user asks to independently validate an existing Agent Skill. Produce read-only structural evidence."
metadata:
  version: "1.0.1"
  source: "Original by Ryuu"
---

# Evaluate Skills

Evaluate one existing Agent Skill without changing it.

## Protocol

1. Resolve the exact directory containing `SKILL.md`. Do not require Git or a
   repository layout.
2. Run `scripts/evaluate.py validate --skill-path <path>`.

Run `scripts/evaluate.py --help` for the bundled structural validator.
