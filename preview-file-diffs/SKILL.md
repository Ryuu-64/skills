---
name: preview-file-diffs
description: "Use when the user wants to modify text in a file."
---

# Preview File Diffs

1. Read the current target files. Present each file's proposed edits in a separate unapplied fenced `diff` block that names the file.

   For a rename, state the old and new file name in one block.
2. Revise the diff from feedback. Do not modify files until the user explicitly approves it.
3. Immediately before applying, re-read the targets. If they changed, update the diff and request approval again; otherwise apply exactly the approved edits and report the result.

## Example

```diff
old-name.txt -> new-name.txt

-Old A
+Revised A
```

This edit has not been applied.
