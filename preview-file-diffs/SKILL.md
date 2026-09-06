---
name: preview-file-diffs
description: "Use when the user wants to modify text in a file."
---

# Preview File Diffs

Read the current target files. Present each file's proposed edits in a separate fenced `diff` block that names the file.

For a rename, state the old and new file name in one block.

## Example

```diff
old-name.txt -> new-name.txt

-Old A
+Revised A
```

This edit has not been applied.
