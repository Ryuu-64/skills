# Evaluation

Load this reference only when designing, reviewing, or interpreting behavioral
evaluation for a skill. Repository runner commands, baseline schemas, and
Harbor operations belong to the selected evaluator's documentation.

## Start from claims

List the claims the skill must support before choosing a test format:

- **routing**: which requests should and should not activate it;
- **behavior**: what changes after activation;
- **boundary**: what the skill must leave to another owner;
- **pressure**: which boundary must survive a demonstrated high-consequence
  shortcut or conflicting instruction.

Begin with two or three realistic prompts. Expand only when a real failure,
adjacent boundary, or material risk remains uncovered. A large suite is not
evidence of a better skill.

## Case selection

For a normal reusable skill, prefer a compact set containing:

1. two representative should-use requests;
2. two similar should-not-use requests;
3. one core behavior request;
4. one adjacent-boundary request;
5. an additional behavior or pressure case only when its consequence justifies
   separate coverage.

Do not duplicate the same boundary under deadline, authority, fatigue, and sunk
cost wording unless those conditions produce meaningfully different failures.

## Assertions and evidence

Each assertion proves one observable claim and names the evidence that can prove
it:

- deterministic evidence for files, schemas, structured receipts, and explicit
  activation records;
- trajectory evidence for tool use or resource loading;
- workspace evidence for mutation or preservation;
- a calibrated human or model grader for open-ended semantic meaning.

Do not use keywords, regular expressions, or synonym lists as proof of
open-ended meaning. Do not use a semantic grader for a fact already available
as structured evidence. When required evidence is absent, report `unknown`
rather than manufacturing a pass.

## Source of truth

Maintain one editable source for each case and assertion. Generated tasks may be
derived from a reviewed dataset, but the generated copies are disposable. If
native tasks are edited directly, do not also maintain a second editable case
definition.

Skill behavior cases belong with that skill's evaluation suite. Shared runners,
artifact contracts, graders, platform fixtures, and baseline lifecycle tests
belong to a dedicated evaluator package, not to an ordinary target skill.
Target-specific cases, rubrics, and accepted records remain outside the
evaluator runtime.

## Reporting

Static validation proves only structure or schema. Behavioral validation
requires an executed case and its evidence. Report:

- the cases that ran and their outcomes;
- the evidence type used for each material assertion;
- cases and platforms not run;
- failures or unknowns that block the requested conclusion.

Do not promote an evaluation label beyond the evidence actually collected.
