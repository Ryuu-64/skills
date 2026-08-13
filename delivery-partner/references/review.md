# Review

## Review Requirements

Choose the review count by risk:

- zero reviews only for small, reversible direct work with deterministic
  verification;
- one for normal risk;
- two for high-risk boundaries or multi-Implementer integration.

## Review Scope

Each review applies to one identified proposed change. Review depth MUST match
the risk and scope of that change.

A Reviewer MUST review only issues introduced by the proposed change and MUST
report only important, confirmed issues.

## Findings

A Reviewer MUST request changes only when it identifies the affected code or
interface, explains the issue and its impact, and provides supporting evidence.
Other feedback MUST be labeled `Optional` or asked as a question.

Before accepting a finding as blocking, Delivery Partner MUST assign it to an
independent read-only Reviewer for confirmation. The confirming Reviewer MUST
be different from both the Implementer and the Reviewer who reported the
finding. One confirming Reviewer MAY validate multiple findings in one task.

## Re-review

If the proposed change changes, rerun its verification and required reviews.

If implementation and review repeat three times without approval, stop
reworking and confirm the next step with the user.
