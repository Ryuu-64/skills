---
name: plan-issue
description: "Use when the user asks to create, draft, revise, or organize Issues. Choose each Issue's type and use hierarchy when needed."
---

# Plan Issues

## 1. Divide Work into Issues

Each leaf Issue (an Issue with no sub-issues) must cover exactly one task that
delivers one independently acceptable result. Do not create separate Issues for
routine implementation or verification steps that belong to the same result.
Split results that can be accepted separately into separate leaf Issues.

## 2. Organize Related Issues

Use peer Issues when the independent results do not need a shared result to be
tracked.

Use sub-issues when a shared result also needs to be tracked. State the shared
result in the parent. State each independent result only in its sub-issue.

Do not repeat the relationship with sub-issues in the Issue body.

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

If implementation depends on a product choice, state what must be decided and
who decides it. Keep the affected Issue blocked until the choice is made.

## 5. Write the Issue

The Issue body must only state what must be delivered and how completion is
determined. Do not write progress or status.

When writing an Issue, MUST use `plain-language` from the start.
Write the Issue title, section headings, and body in the language the user uses.
Use plain lists for acceptance criteria; do not use checkboxes.

### Bug

Title the behavior that is not working. Use this minimum body:

```markdown
## Observed behavior
<What happens?>

## Expected behavior
<What should happen?>

## Reproduction or evidence
<Give the smallest reproduction. If none is available, give concise evidence
that establishes the problem and link to longer logs or reports.>
```

- Do not present a suspected cause as the root cause unless it has been verified.

### Feature

Title the capability or result. Use this minimum body:

```markdown
## Problem and expected result
<Who or what is affected? What observable capability should be added?>

## Acceptance criteria
- <Observable or verifiable result>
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
