# Git

Use only when the user asks for Git status, commit, sync, or history around the memories folder.

## Rules

- Run Git commands with the memories folder as the working directory.
- Start with `git status --short`.
- Stage only files changed for the current memory maintenance task.
- Do not commit, push, reset, clean, or rewrite history unless explicitly requested.
- If unrelated dirty files exist, leave them alone and report them separately.

## Commit Message

When asked to commit, use a concise Conventional Commit style such as:

```text
docs(memory): consolidate Codex memories
```

Use a narrower scope if the change is only an audit, extension ingest, or summary refresh.
