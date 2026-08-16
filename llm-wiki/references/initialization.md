# Initialization

When the user explicitly asks to initialize llm-wiki:

1. Confirm that the user-specified knowledge repository root is an absolute path
   containing `AGENTS.md`, `index.md`, `logs/`, `wiki/`, and `sources/`.
2. Write `LLM_WIKI_ROOT: <absolute repository path>` to
   `~/.agents/AGENTS.md`. Update an existing declaration instead of appending a
   duplicate.
3. Copy `assets/research-capture.md` verbatim to
   `~/.agents/research-capture.md`.
4. Ensure `~/.agents/AGENTS.md` contains the following text exactly once:

   ```md
   After completing source-backed research worth reusing across tasks, MUST read and follow `.agents/research-capture.md` in the current user's home directory.
   ```
