---
name: plan-github-issues
description: "Use when the user asks to create, draft, revise, or organize GitHub Issues. Choose each Issue's type and use hierarchy when needed."
---

# Plan GitHub Issues

Turn requested work into one or more GitHub Issues.

## 1. Decide How to Divide the Work

First identify every result that can be accepted independently. A result is
independent when it can be accepted while another requested result remains
incomplete. Create one Issue for each independent result.

Use peer Issues when the independent results do not need a shared result to be
tracked.

Use sub-issues when a shared result also needs to be tracked. State the shared
result in the parent. State each independent result only in its sub-issue.

## 2. Choose Each Issue's Type

- **Bug:** Behavior that should work but does not.
- **Feature:** Deliver a complete new capability or a larger agreed result.
- **Task:** Complete a clearly limited piece of work or deliverable.

Choose the type based on what must be true to close the Issue and the size of
the result, not on the files it changes or the verbs in its title.

Test work that needs its own Issue is normally a Task. A test that fails
unexpectedly or only sometimes (a flaky test) is normally a Bug.

## 3. Write Each Issue

### Bug

- Title the behavior that is not working.
- State the expected behavior, the observed behavior, and the smallest available
  reproduction or supporting evidence.
- Do not present a suspected cause as the root cause unless it has been verified.

### Feature

- Title the capability or result.
- State who benefits, what result is needed, what currently prevents it, what
  behavior is required, what is in scope, what is intentionally out of scope,
  and the acceptance criteria.
- Describe the result, not just a list of implementation steps.

### Task

- Title the specific deliverable.
- State why it is needed, what must be delivered, what is out of scope, any
  constraints, and how completion will be verified.

## 4. Plan an Issue That Is Ready for Implementation

An Issue that is ready for implementation is still a Bug, Feature, or Task.
Write it using the matching guidance above, then add:

- **Implementation plan:** the concrete changes and relevant constraints.

Integrate this information into one coherent Issue body and keep each fact in
one place. Add `ready for implementation` to the Issue's GitHub labels.
