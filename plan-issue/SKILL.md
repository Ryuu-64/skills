---
name: plan-issue
description: "Use when the user asks to create, draft, revise, or organize Issues. Choose each Issue's type and use hierarchy when needed."
---

# Plan Issues

Turn requested work into one or more Issues.

## 1. Divide Work into Issues

First identify every result that can be accepted independently. A result is
independent when it can be accepted while another requested result remains
incomplete. Create one Issue for each independent result.

## 2. Organize Related Issues

Use peer Issues when the independent results do not need a shared result to be
tracked.

Use sub-issues when a shared result also needs to be tracked. State the shared
result in the parent. State each independent result only in its sub-issue.

## 3. Choose the Issue Type

Bug, Feature, and Task must only be represented as Issue types.

- **Bug:** Behavior that should work but does not.
- **Feature:** Deliver a complete new capability or a larger agreed result.
- **Task:** Complete a clearly limited piece of work or deliverable.

Choose the type based on what must be true to close the Issue and the size of
the result, not on the files it changes or the verbs in its title.

Test work that needs its own Issue is normally a Task. A test that fails
unexpectedly or only sometimes is normally a Bug.

## 4. Set Dependencies

Add a `blocked by` dependency only when the current Issue cannot satisfy its
acceptance criteria until the other Issue is complete. Attach it to the smallest
affected Issue; do not block a parent solely because one sub-issue is blocked.

For cross-service work, state what the consumer can do now and what it must wait
for the provider to complete. An accepted API contract can unblock consumer
implementation; integration still waits for the provider to deploy it. Do not
let both Issues require the other Issue to close first.

If implementation depends on a product choice, state what must be decided and
who decides it. Keep the affected Issue blocked until the choice is made.

## 5. Write the Issue

### Bug

Title the behavior that is not working. Use this minimum body:

```markdown
## Observed behavior
<What happens?>

## Expected behavior
<What should happen?>

## Reproduction or evidence
<Provide the smallest reproduction or the best available supporting evidence.>
```

- Do not present a suspected cause as the root cause unless it has been verified.

### Feature

Title the capability or result. Use this minimum body:

```markdown
## Problem and expected result
<Who or what is affected? What observable capability should be added?>

## Acceptance criteria
- [ ] <Observable or verifiable result>
```

- Describe the result, not just a list of implementation steps.

### Task

Title the specific deliverable. Use this minimum body:

```markdown
## Deliverable
<What must be added, changed, or removed?>

## Verification
<What test, command, check, or observation proves completion?>
```

## 6. Keep Requirements Current

When requirements change, update the Issue body to show the current result and
constraints. State once that the old decision was replaced, keep earlier
discussion in comments, and make the parent and sub-issues agree.

## 7. Mark the Issue Ready for Implementation

An Issue that is ready for implementation is still a Bug, Feature, or Task.
Write it using the matching guidance above, then add:

- **Implementation plan:** the concrete changes and relevant constraints.

Integrate this information into one coherent Issue body and keep each fact in
one place.

Add `ready for implementation` to the Issue's labels.
