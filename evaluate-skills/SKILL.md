---
name: evaluate-skills
description: "Use when independently validating, testing, or comparing an existing Agent Skill from a repository, installed directory, or standalone folder. Produces read-only structure and behavior evidence without editing the target."
compatibility: "Requires Python 3.11+ and PyYAML. Harbor behavior runs additionally require Harbor 0.22.0, Docker or another configured Harbor environment, an Agent/model, and judge credentials."
metadata:
  version: "1.0.0"
  source: "Original by Ryuu"
---

# Evaluate Skills

Evaluate one existing Agent Skill without changing it. Treat Agent Skills
structure, evaluation cases, the execution backend, and produced evidence as
separate concerns.

## Protocol

1. Resolve the exact directory containing `SKILL.md`. Do not require Git or a
   repository layout.
2. Run `scripts/evaluate.py validate --skill-path <path>`. A passing structure
   check is not behavioral evidence.
3. For behavior evaluation, use the target's `evals/evals.json` or an explicit
   file in the format described by the official Agent Skills evaluation guide.
   Missing evals do not make the Skill structurally invalid; report behavior as
   `not_run` until cases are supplied.
4. Select the smallest relevant case set. Before Agent calls, show the target,
   cases, with-skill comparison, backend, Agent, target model, judge, network
   mode, artifact directory, expected two Harbor jobs, required verifier
   environment-variable names and availability, and likely cost. Never print
   credential values. Require explicit authorization.
5. Keep the artifact directory outside the target and comparison Skill. Hash
   every input before and after the run.
6. Use Harbor as the default replaceable backend. Materialize a temporary local
   Harbor dataset outside the target, then run it once with `--skill` and once
   without a Skill or with the supplied previous Skill.
7. Preserve Harbor job, trial, trajectory, artifact, RewardKit, and provenance
   evidence. Read Harbor's result indexes; do not rediscover or reinterpret its
   artifacts. Add only a small paired benchmark index that points back to them.
8. Report `pass`, `fail`, `unknown`, and `not_run` narrowly. Never edit,
   install, publish, replace, or accept a baseline for the target.

Repository-owned legacy Harbor suites use the same evaluator entry point:
`scripts/evaluate.py repository-suite <skill>`. This mode selects only that
Skill's own `evals/`, while shared Harbor orchestration remains implementation
owned by `evaluate-skills`.

## Resources

- Read [Evaluation contract](references/evaluation-contract.md) when selecting
  cases or interpreting results.
- Read [Harbor backend](references/harbor.md) before a behavior run.
- Read [Portability](references/portability.md) when resolving paths, artifacts,
  comparison Skills, or cross-platform claims.
- Run `scripts/evaluate.py --help` for the bundled CLI.
