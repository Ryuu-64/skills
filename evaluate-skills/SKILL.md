---
name: evaluate-skills
description: "Use when independently evaluating, testing, benchmarking, or validating an existing Agent Skill from any repository, installed skill directory, or standalone folder. Produces read-only, evidence-bound structure and behavior results without editing the target skill."
compatibility: "Requires Python 3.11+ and PyYAML. Behavioral evaluation through Harbor additionally requires Harbor, Docker, and the selected Agent/model credentials."
metadata:
  version: "0.1.0"
  source: "Original by Ryuu; migrated from the ryuu64-skills evaluation framework"
---

# Evaluate Skills

Evaluate one existing Agent Skill without changing it. Treat the target path,
evaluation cases, execution backend, evidence, and accepted baseline as separate
inputs. Do not require the target to belong to a Git repository.

## Protocol

1. Resolve the exact target skill directory. Require `SKILL.md`; accept an
   optional evaluation suite, comparison skill, policy, and artifact directory.
2. Snapshot the target before execution. Keep generated cases, workspaces,
   reports, and baselines outside the target directory.
3. Run portable structure and resource validation first. Load a repository
   policy only when the caller explicitly supplies one.
4. Establish the requested behavior scope from user-provided cases, cases
   shipped with the target, or a temporary reviewed plan. Do not claim behavior
   validation from structure checks.
5. Before an Agent or model call, show the selected cases, backend, model,
   expected run count, required credentials, and material cost or side effects.
   Run only after that scope is authorized.
6. Use Harbor when isolated task, trajectory, artifact, or verifier evidence is
   required. If the required backend or evidence is unavailable, report the
   affected conclusion as `unknown` or `not_run`.
7. Bind every result to the target snapshot, suite snapshot, backend, model,
   platform, and produced artifacts. Treat Git identity as optional metadata.
8. Report `pass`, `fail`, `unknown`, and `not_run` without promoting a broader
   conclusion. Never modify the target, accept a baseline, install, publish, or
   replace a skill without separate authorization.

## Resources

- Read [Evaluation contract](references/evaluation-contract.md) when selecting
  cases, evidence, or the output conclusion.
- Read [Portability](references/portability.md) when the target or artifacts are
  outside a repository, when comparing platforms, or when resolving paths.
- Read [Baselines](references/baselines.md) only when comparing or accepting a
  versioned baseline.
- Run `scripts/validate_skill.py <skill-path>` for structure-only validation.
- Run `scripts/evaluate.py --help` before using the bundled evaluation CLI.

Keep evaluation artifacts outside the target skill. Target-specific cases and
rubrics remain owned by the target or by an explicitly supplied evaluation
package; the bundled scripts and Harbor backend own only reusable execution and
evidence mechanics.
