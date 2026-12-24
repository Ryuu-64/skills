---
name: shared-unity-worktree
description: "Use when working in a local Unity project. Record which conversation is using each worktree, prefer reusing idle worktrees to avoid repeated checkouts, and automatically release them for reuse by later conversations when the task is complete."
---

# Shared Unity Worktree

For local Unity projects, prefer reusing existing worktrees.

One project, one file, named after the project directory, located at `~/.agents/local/shared-unity-worktree/<project-directory-name>.md`.

Format example (not a real record):

```markdown
| worktree | occupying conversation |
| --- | --- |
| `E:\CodexWorktrees\nova-shared-1` | `idle` |
| `E:\CodexWorktrees\nova-shared-2` | `01a2a5be-df64-7742-89d2-fadc1ba703d2` |
```

- View: read the current project's record file.
- Occupy: prefer an existing worktree marked `idle` in the record; refuse when it is occupied by another conversation.
- Return: when the task is complete or the worktree is no longer in use, automatically change the row occupied by the current conversation back to `idle` for reuse by later conversations.
