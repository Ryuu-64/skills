# Harbor Backend

Load this reference before behavior execution.

## Boundary

The target owns `SKILL.md` and its official-guide eval cases. The evaluator owns
only deterministic validation, temporary dataset materialization, command
orchestration, preservation checks, and the benchmark index. Harbor owns Skill
injection and provenance, environments, jobs, trials, trajectories, artifacts,
and verifier execution. RewardKit owns judge and criteria execution.

The generated Harbor dataset is an intermediate representation under the
caller-selected artifact directory. It is never required inside the target.

## Two conditions

The evaluator runs the generated local dataset with these command shapes:

```text
harbor run -p <dataset> -a <agent> -m <model> \
  --skill <target> --job-name <with-skill> -o <jobs-dir> --yes

harbor run -p <dataset> -a <agent> -m <model> \
  --job-name <without-skill> -o <jobs-dir> --yes
```

For a previous-version comparison, the second command receives that Skill via
`--skill` instead. `--environment <provider>` is passed through to Harbor as
`--env`; if omitted, Harbor chooses its default environment.

## Generated verifier

Each task contains a RewardKit judge configured from the case assertions and
uses `expected_output` as its reference. When assertions are absent,
`expected_output` is also the initial criterion. RewardKit receives the Harbor
trajectory so response-only tasks remain gradable. The generated environment
pins the RewardKit version declared by the adapter.

The evaluator does not reproduce RewardKit scoring, Harbor retry logic, job
state, trajectory parsing, artifact collection, or Skill provenance. It reads
Harbor's job and trial `result.json` files, then writes a `benchmark.json` that
only links paired scores back to those results.

Pass judge credential names with `--verifier-env NAME`. The generated task uses
Harbor's `${NAME}` environment interpolation; the evaluator never accepts or
records the secret value itself.

## Failure behavior

Stop before the comparison job if the with-skill Harbor job fails. Preserve the
generated dataset and any Harbor job directory for diagnosis. A zero reward is
a behavioral failure; missing reward evidence is `unknown`, not zero.

Canonical sources: [Harbor Skills](https://www.harborframework.com/docs/run-jobs/skills),
[local datasets](https://www.harborframework.com/docs/datasets), and
[RewardKit](https://www.harborframework.com/docs/rewardkit).

## Repository-owned suites

The repository's legacy Harbor suites share the evaluator's single command-line
entry point:

```text
<python> scripts/evaluate.py repository-suite <skill>
```

The selected Skill supplies its own `evals/`. Shared task materialization,
filtered Skill injection, image preparation, and Harbor command orchestration
are implementation details owned by `evaluate-skills`.
