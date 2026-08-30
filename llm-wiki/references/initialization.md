# Initialization

When the user explicitly asks to initialize llm-wiki:

1. Confirm that the user-specified knowledge repository root is an absolute path
   containing `AGENTS.md`, `logs/`, `wiki/`, and `references/`. A migrating repository
   may also contain the optional legacy `sources/` directory.
2. Copy `assets/global-agents.md` into `~/.agents/AGENTS.md`, replacing
   `<知识库的完整路径>` with the absolute repository path.
3. If `~/.agents/AGENTS.md` already contains `LLM_WIKI_ROOT` or either of the
   two llm-wiki research instructions, update those lines instead of adding
   duplicates.
