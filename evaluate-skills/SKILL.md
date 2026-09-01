---
name: evaluate-skills
description: "Use when the user asks to independently validate, test, or compare an existing Agent Skill. Produce read-only structural and behavioral evidence."
compatibility: "Structural validation requires Python 3.11+ and PyYAML. Behavior evaluation additionally requires Harbor 0.22.0, a configured Harbor environment, and an authorized Agent/model."
metadata:
  version: "1.0.1"
  source: "Original by Ryuu"
---

# Evaluate Skills

Evaluate one existing Agent Skill without changing it. Keep deterministic
structure validation separate from Harbor behavior evidence.

## Protocol

1. Resolve the exact directory containing `SKILL.md`. Do not require Git or a
   repository layout.
2. Run `scripts/evaluate.py validate --skill-path <path>`. A passing structure
   check is not behavioral evidence.
3. For behavior evaluation, use only standard Harbor Tasks in a repository-owned
   Dataset outside the injected Skill directory. If the repository documents a
   deterministic materialization command for its authored cases, run that command
   before Harbor. Do not translate an `evals.json` file or invent an ad hoc
   Dataset inside the evaluation workflow.
4. Prefer the repository's reference Job config and invoke Harbor through the
   same Python environment with UTF-8 mode enabled:
   `<python> -X utf8 -m harbor.cli.main run -c <config>`. Use `run -p <dataset>`
   only for an explicit ad hoc run. See the repository README for the pinned
   Harbor version and removal condition for this compatibility measure.
5. Before Agent calls, show the Dataset, selected tasks, Skill and comparison
   conditions, Agent, model, environment, credentials required by name, likely
   cost, and output location. Never print credential values. Require explicit
   authorization.
6. Use Harbor's native Skill injection, provenance, timeouts, jobs, trials,
   trajectories, verifier results, logs, artifacts, and viewer. Do not wrap
   Harbor in a second process runner or create a parallel benchmark index.
7. If neither a standard Harbor Dataset nor a documented deterministic build for
   one exists, report behavior as `not_run`. Creating or migrating evaluation
   Tasks is separate authoring work, not an implicit evaluation side effect.
8. Report `pass`, `fail`, `unknown`, and `not_run` narrowly. Never edit,
   install, publish, replace, or accept a baseline for the target.

Canonical Harbor references:

- [Tasks](https://www.harborframework.com/docs/tasks)
- [Datasets](https://www.harborframework.com/docs/datasets)
- [Skills](https://www.harborframework.com/docs/run-jobs/skills)

Run `scripts/evaluate.py --help` for the bundled structural validator.
