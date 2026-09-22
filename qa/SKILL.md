---
name: qa
description: "Use when the user asks for QA."
metadata:
  version: "0.1.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "qa, coverage, testing, release-readiness, evidence"
---

# QA

Review existing evidence only. Do not run checks, diagnose failures, or change
code.

## Workflow

1. Identify the exact change or version being reviewed and the expected product
   behavior.
2. List the most important scenarios, highest risk first. Include relevant
   normal use, errors, edge cases, status changes, permissions, data variations,
   and existing behavior that might break.
3. Compare each scenario with available tests, checks, and latest results.

## Check Each Scenario

Record two separate answers for every important scenario:

- **Is it tested?** Use `yes` when available tests or documented checks cover
  all important behavior, `partly` when they cover only some, `no` when none was
  found, and `unknown` when the available information is insufficient.
- **Latest result:** Use `passed` when a reliable result for this version and
  test setup confirms the expected behavior, `failed` when it contradicts the
  expected behavior, `not run` when no current result exists, and `unknown`
  when an existing result is old, unreliable, or cannot be tied to this version.

Use requirements to identify expected behavior, test or check contents to
answer **Is it tested?**, and a current result or supplied direct observation
to answer **Latest result**. Cite each source under supporting information. For
`unknown`, state what information is missing.

Use code coverage to find code that may be untested, not as proof that the
product works. Report only coverage from this version and test run, and compare
it only with a target already set by the project or user.

## QA Result

- `pass`: every important scenario is tested and has a current passing result,
  with no important information missing.
- `concerns`: every important scenario can be judged and none is known to have
  failed, but lower-risk gaps remain.
- `blocked`: an important scenario failed or cannot be judged because an
  essential test, result, or required information is missing or unreliable.

## Output

```markdown
## QA Summary
- Change reviewed:
- QA result: pass | concerns | blocked
- Why:
- Remaining risk:
- What is needed next: <!-- concerns or blocked only -->

## Scenario Review
| Important scenario | Is it tested? | Latest result | Supporting information |
| --- | --- | --- | --- |

## Code Coverage (how much code the automated tests ran)
- Reported coverage: <!-- percentage and report source, or unavailable with a reason -->
```
