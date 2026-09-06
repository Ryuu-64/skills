---
name: verify-changes
description: "Use when the user asks to verify or test one concrete change, output, or task, or before saying that work is complete, fixed, passing, committed, or ready for review. Run appropriate existing checks when needed, decide what the results support, and report the actual status without modifying the work."
metadata:
  version: "3.0.0"
  source: "Original by Ryuu; incorporates completion checks adapted from obra/superpowers (MIT)"
---

# Verify Changes

Verify one identified change, output, or task and report only the status that the
current results support. This skill can run checks or assess results that already
exist. It does not modify the work being checked.

## Verify the work

1. Identify the work and the exact statement to verify. For a change, record the
   expected behavior, changed area, known risks, and checks required by the project.
2. Find results that concern the same work and cover the whole statement.
3. When results are missing and running checks is authorized, select the narrowest
   existing checks that demonstrate the expected behavior. Broaden them only when the
   changed area, a known risk, or a project requirement makes that necessary.
4. Run the selected checks and read their complete results. Record the exact command
   or procedure, outcome, and any important environment or scope limitation.
5. If the work, relevant inputs, environment, required checks, or target state changes,
   treat the affected results as out of date and rerun the relevant checks.
6. Compare the statement with the results it requires in the table below.
7. If the results are sufficient, report only what they prove. Otherwise, report the
   actual status and name every missing or failing result.

## Results required for common statements

Results must concern the same work or output as the statement and remain current under
the rules above.

| Statement | Required result | What does not prove it |
|---|---|---|
| Tests pass | The relevant test command reports zero failures | Confidence, an older version, or a partial result |
| Lint passes | The relevant linter reports zero errors | A different static check |
| Build succeeds | The relevant build succeeds for the required configuration | Lint or logs that merely look healthy |
| Bug is fixed | The original symptom or regression check passes on the work being reported | A code change without checking the symptom |
| Regression test is valid | It fails without the fix and passes with it | A single passing run |
| Delegated change is complete | The reported work and its relevant verification results have been inspected | The agent's status report alone |
| Requirements are met | Every requirement has supporting results and no unresolved problem prevents completion | Tests alone |

## Report

Include:

- the exact work or output checked;
- the expected behavior, risks, and project requirements covered;
- every check used, its result, and any important limitation;
- the status supported by those results;
- every unverified part or failed check.

Return the results to the workflow that requested them when one exists.

## Boundaries

- Do not modify the work or add, remove, or change tests.
- Do not perform independent review, coordinate delivery, or diagnose a failure whose
  cause is unknown.
- Another agent's report is not enough by itself. Inspect the reported work and its
  verification results before relying on it.
