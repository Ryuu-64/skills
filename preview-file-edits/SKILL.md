---
name: preview-file-edits
description: "Use when the user wants to inspect, revise, and approve exact text-file edits as a diff before any file is changed."
---

# Preview File Edits

1. Read the current target files and present the proposed edits as an unapplied fenced `diff`.
2. Revise the diff from feedback. Do not modify files until the user explicitly approves it.
3. Immediately before applying, re-read the targets. If they changed, update the diff and request approval again; otherwise apply exactly the approved edits and report the result.

## Example

```diff
-Old line
+Revised line
```

This edit has not been applied.
