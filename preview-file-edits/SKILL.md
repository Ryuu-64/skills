---
name: preview-file-edits
description: "Use when the user wants to review or revise exact text-file edits before they are applied. Show a diff without changing files, then apply only after clear approval."
---

# Preview File Edits

Let the user decide the exact edits before files change.

1. Read the target files without modifying them.
2. Show each proposed edit in a fenced `diff` code block, using `-` for removed lines and `+` for added lines, and clearly say it has not been applied.
3. Revise the diff from the user's feedback. Keep files unchanged until the user clearly asks to apply it.
4. Before applying, re-read the files. If they changed during review, update the diff and ask again.
5. Apply only the approved edits and report what was applied.

## Example

```diff
-Old line
+Revised line
```

This edit has not been applied.
