# Evaluation Contract

Use this reference to distinguish structure evidence from behavior evidence.

## Structure

`validate` checks the normative Agent Skills `SKILL.md` frontmatter, directory
name, and instruction body. If `evals/evals.json` exists, it also checks the
official evaluation-guide fields:

- top level: `skill_name`, `evals`;
- each case: `id`, `prompt`, `expected_output`;
- optional: `files`, `assertions`.

`assertions` may be absent before the first evaluation iteration. The Harbor
adapter then grades `expected_output` as the initial criterion. Use
`assertions`, not the incompatible `expectations` spelling, for the default
Agent Skills guide format.

```text
<python> scripts/evaluate.py validate --skill-path <skill> [--evals-path <evals.json>]
```

Missing evals mean behavior is `not_run`; they are not a structure failure.

## Behavior

Run the same selected cases in clean Harbor jobs:

1. with the target Skill;
2. without a Skill, or with `--comparison-skill-path` for a previous version.

The first invocation without `--allow-agent-calls` is a dry plan and writes
nothing. Execute only after reviewing it.

```text
<python> scripts/evaluate.py run \
  --skill-path <skill> \
  --artifact-dir <outside-target> \
  --agent <harbor-agent> \
  --model <target-model> \
  [--environment <harbor-provider>] \
  --judge <rewardkit-judge> \
  [--judge-model <judge-model>] \
  [--verifier-env <API_KEY_VARIABLE>] \
  [--case-id <id>] \
  --allow-agent-calls
```

Repeat `--verifier-env` for host environment variables the judge needs. Pass
names only; export their values in the calling environment.

## Claims

- `pass`: every selected with-skill case has complete RewardKit evidence and a
  required-pass reward of `1.0`.
- `fail`: a selected assertion failed, an input changed, or the backend failed.
- `unknown`: required Harbor or RewardKit evidence is missing or unreadable.
- `not_run`: behavior was not authorized or no cases were executed.

Comparison scores show whether the Skill adds value; they do not rewrite the
with-skill result. Do not infer full-suite quality from selected cases.

Canonical sources: [Agent Skills specification](https://agentskills.io/specification)
and [evaluation guide](https://agentskills.io/skill-creation/evaluating-skills).
