# Delivery Protocol

## Entry

Delivery starts from an existing requirement statement: an Issue, a spec, or
a user statement. A verified local result is not completion when
delivery requires a destination result, such as a merged PR or a closed Issue.

## Assign Work

- A Researcher answers one bounded question with sources and remaining
  unknowns.
- One work item has one bounded write/resource scope.

Record the assignment before contacting the worker. After contact, record the
exact handle or `failed`/`unknown`.
Never duplicate an assignment whose outcome is unknown. Accept returned
results only from the recorded worker and handle.

The coordinator tracks all assignment state in its own context; Delivery
writes no state files.

## Parallel Work

Parallel Writers need independent, ready work with proven non-overlapping
boundaries; otherwise serialize or replan. At most 12 conversations may be
active at once.

Parallel outputs need one owned integration work item whose dependencies cover
every accepted contributor selected for the delivery. It produces the only final
candidate; contributor candidates stay immutable.

Before waiting, process returned or failed work and advance other authorized,
independent, ready work. Wait only for active work or an exact blocker.
Continue, urgency, CI failure, compaction, and a new batch do not transfer
Writer ownership.

## Model Selection

Choose configuration in this order: explicit user setting, project or role
default, then task complexity, risk, and failure evidence. The host adapter
maps the selected profile to an available model and reasoning configuration.

- `fast`: bounded low-risk work with deterministic checks;
- `research`: bounded evidence gathering;
- `default`: normal delivery;
- `deep`: difficult diagnosis, architecture, integration, or high uncertainty;
- `review`: independent or high-risk review.

Record the requested and host-reported effective configurations separately;
missing effective metadata stays `unknown`.

## Candidate and Review

Bind every candidate to verification evidence. Explicit review requirements
take precedence. Otherwise:

- Prefer existing project review and verification evidence: PR review,
  CODEOWNERS, required checks, and protected branches.
- Size review to risk: zero independent Reviewers only for small, reversible
  direct work with deterministic verification; one independent
  Reviewer for normal risk; two for high-risk boundaries or multi-Writer
  integration.

A Reviewer reports against exactly one candidate. A candidate change
invalidates its earlier review and verification.

If a work item's write-review loop reaches 3 rounds without approval, treat it
as failed: stop reworking and confirm the next step with the user.

## Target Changes

When the target base advances, sync the accepted contribution onto the latest
target: merge or rebase the new base in and resolve conflicts first, then
re-verify and let required reviews pass on the updated target. Confirm the
target has not advanced again immediately before publishing, and never force
or overwrite the target.

## Complete

Complete only when all required work is accepted, an integrated final candidate
exists when needed, that candidate is verified, every required review passes,
and no assignment or blocking finding remains. When a target applies, it must
not have advanced since the last sync.
