---
name: verify-changes
description: "Use when the user asks to verify or test one concrete proposed change. Run risk-proportional existing checks without modifying the candidate and return candidate-bound evidence."
metadata:
  version: "2.0.0"
  source: "Original by Ryuu; extracted from delivery-partner"
---

# Verify Changes

Produce objective evidence for one identified candidate. Own check selection and
execution for the candidate, not candidate or test changes, delivery coordination,
independent review, root-cause diagnosis, or the final completion claim.

## Protocol

1. Identify the candidate, accepted behavior, change boundary, affected surface,
   known risks, and applicable project gates. Resolve only missing information that
   would materially change the checks.
2. Select the narrowest existing checks that can demonstrate the accepted behavior.
   Broaden them only when the affected surface or an applicable project gate requires
   it.
3. Run the selected checks against the identified candidate. Record the exact command
   or procedure, result, and material environment or scope limitation.
4. If the candidate changes, invalidate affected evidence and rerun the relevant
   checks on the new candidate.

## Evidence receipt

Return a receipt containing:

- the exact candidate identity available to the workflow;
- the accepted behavior, risks, and project gates covered;
- each check actually run, its result, and any material environment limitation;
- every unverified gap.

The receipt stays fresh only while the candidate and relevant inputs, environment,
gates, and target state remain unchanged. Return it to the invoking workflow when one
exists. Do not turn candidate evidence into a claim that the whole delivery is
complete.
