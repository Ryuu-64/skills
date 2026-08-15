---
name: verify-changes
description: "Use when the user asks to verify, check, or test one concrete proposed change, or when another workflow needs candidate-bound evidence proportional to that change and its risk. Selects and runs scoped checks, adding tests only for uncovered accepted behavior, confirmed risk, or a project gate. Prefer verification-before-completion when the question is whether the overall work can be claimed complete, diagnose when a real failure has an unknown cause, and browser-qa for isolated real-browser evidence. 中文触发：验证改动、检查这次修改、按风险选择测试。"
metadata:
  version: "1.1.0"
  source: "Original by Ryuu; extracted from delivery-partner"
---

# Verify Changes

Produce objective evidence for one identified candidate. Own check selection and
execution for the candidate, not delivery coordination, independent review, root-cause
diagnosis, or the final completion claim.

## Protocol

1. Identify the candidate, accepted behavior, change boundary, affected surface,
   known risks, and applicable project gates. Resolve only missing information that
   would materially change the checks.
2. Select the narrowest existing checks that can demonstrate the accepted behavior.
   Broaden them only when the affected surface or an applicable project gate requires
   it.
3. Run the selected checks against the identified candidate. Record the exact command
   or procedure, result, and material environment or scope limitation.
4. Add or expand tests only when the change introduces or corrects accepted behavior
   that existing tests do not cover, a confirmed risk lacks coverage, or an applicable
   project gate requires it. Trace every added test to one of those needs.
5. If test permutations grow while the accepted behavior remains small, stop and
   reset the proposed test scope against the accepted behavior, risk, and project
   gates.
6. If the candidate changes, invalidate affected evidence and rerun the relevant
   checks on the new candidate.

## Evidence receipt

Return a receipt containing:

- the exact candidate identity available to the workflow;
- the accepted behavior, risks, and project gates covered;
- each check actually run, its result, and any material environment limitation;
- tests added or deliberately not added, with the reason;
- every unverified gap.

The receipt stays fresh only while the candidate and relevant inputs, environment,
gates, and target state remain unchanged. Return it to the invoking workflow when one
exists. Do not turn candidate evidence into a claim that the whole delivery is
complete.
