# Git

以已确认的 `LLM_WIKI_ROOT` 为 workdir。

- 推送前只读检查当前分支、`git status --short` 和 `git remote -v`；目标不明确时停止。
- 只 stage 本次任务文件；无法隔离无关 dirty 文件时停止并报告。
- 创建、审查或改写提交信息时，MUST activate the separate `conventional-commits` skill。

## 单独保存可复用研究时

当全局 Agent 指令要求创建一个单独、用户可见的 llm-wiki 任务来保存可复用研究时：

1. Fetch `origin` and resolve the latest `origin/main` commit.
2. 从该 commit 创建隔离 worktree，并为本次任务创建命名分支；所有写入和 lint 都在该 worktree 中完成。
3. 只 stage 本次任务的改动，创建 Conventional Commit，并把分支推送到 `origin`。
4. 报告分支和 commit；只有推送成功后，本次任务才算完成。
