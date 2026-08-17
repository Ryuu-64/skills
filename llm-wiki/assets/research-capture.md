# Research Capture

Research SHOULD use `$llm-wiki` to find relevant existing research. Content
from `$llm-wiki` is reference material only.

After completing research worth reusing across tasks:

- Create one separate, formal, user-visible llm-wiki conversation. Give it the
  conclusions, sources, and material limits.
- Start the capture conversation in an isolated worktree created from the
  latest `origin/main`.
- Let the capture conversation write, lint, commit only its own changes, and
  push its branch to `origin`.
- Continue the current task without waiting for or consuming the capture result.
- Run only one capture conversation at a time for the same `LLM_WIKI_ROOT`.
