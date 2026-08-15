# Assertion Matrix

Evidence must identify the same candidate or output as the claim and remain fresh
under the rules in `SKILL.md`.

| Claim | Required evidence | Insufficient substitute |
|---|---|---|
| Tests pass | Result for the relevant test command with zero failures | Confidence, an older candidate, or a partial result |
| Lint passes | Result for the relevant linter with zero errors | A different static check |
| Build succeeds | Successful build result for the relevant configuration | Lint or logs that merely look healthy |
| Bug is fixed | Original symptom or regression check passes on the candidate | A code change without symptom evidence |
| Regression test is valid | Evidence that it fails without the fix and passes with it | A single passing run |
| Delegated change is complete | Inspected candidate plus the relevant verification receipt | The agent's status report alone |
| Requirements are met | Requirement-by-requirement evidence and no unresolved blocker | Tests alone |
