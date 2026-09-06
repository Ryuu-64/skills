---
name: verification-before-completion
description: "Use before saying that work is complete, fixed, passing, committed, or ready for review. Check whether current evidence supports that exact statement; otherwise report the actual status and what evidence is missing."
metadata:
  version: "1.1.1"
  source: "Adapted from obra/superpowers (MIT)"
  tags: "verification, quality, discipline, engineering"
---

# Verification Before Completion

Before reporting success, confirm that the available evidence directly supports what
you are about to say. This skill checks existing evidence; it does not run tests or
other checks.

## Check before reporting success

1. State exactly what you are about to say and identify the code change, output, or
   task it concerns.
2. Find evidence for that same work and the whole statement. For a code change,
   prefer the results returned by `verify-changes`; for other work, use the results
   produced by the relevant process.
3. Match the statement to the evidence it requires in the table below.
4. Read the evidence. Confirm that it contains the relevant result, covers the whole
   statement, and has no unresolved problem that prevents the statement.
5. If the evidence is sufficient, say only what it proves. Otherwise, report the
   actual status and name the missing or failing evidence.

## Evidence required for common statements

Evidence must concern the same work or output as the statement and remain current
under the rules in this file.

| Statement | Required evidence | What does not prove it |
|---|---|---|
| Tests pass | Result for the relevant test command with zero failures | Confidence, an older version, or a partial result |
| Lint passes | Result for the relevant linter with zero errors | A different static check |
| Build succeeds | Successful build result for the relevant configuration | Lint or logs that merely look healthy |
| Bug is fixed | Original symptom or regression check passes on the work being reported | A code change without checking the symptom |
| Regression test is valid | Evidence that it fails without the fix and passes with it | A single passing run |
| Delegated change is complete | The reported work and its relevant verification results have been inspected | The agent's status report alone |
| Requirements are met | Evidence for every requirement and no unresolved problem that prevents completion | Tests alone |

Evidence remains current while the work, relevant inputs, environment, checks
required by the project, and target state remain unchanged. Evidence does not become
outdated merely because another skill produced it earlier in the same workflow.

## Boundaries

- Do not select checks, run them, or add tests. When evidence for a code change is
  missing and running checks is authorized, use `verify-changes`.
- Do not implement changes, review them, coordinate delivery, or diagnose an unknown
  failure.
- Another agent's report is not enough by itself. Inspect the reported work and its
  verification results before relying on it.
