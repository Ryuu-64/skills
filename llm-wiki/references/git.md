# Git

以已确认的 `LLM_WIKI_ROOT` 为 workdir。

- 推送前只读检查当前分支、`git status --short` 和 `git remote -v`；目标不明确时停止。
- 只 stage 本次任务文件；无法隔离无关 dirty 文件时停止并报告。
- 创建、审查或改写提交信息时，MUST activate the separate `conventional-commits` skill。

## Research capture conversations

For a research capture conversation:

1. Fetch `origin` and resolve the latest `origin/main` commit.
2. Create an isolated worktree and a named capture branch from that exact commit. Perform all writing and linting in that worktree.
3. Stage only the capture conversation’s changes, create a Conventional Commit, and push the capture branch to `origin`.
4. Report the pushed branch and commit. The capture is complete only after the push succeeds.
