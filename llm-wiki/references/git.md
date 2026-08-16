# Git

本文件只约束 llm-wiki 知识仓库中的 Git 操作。

## Repository boundary

- 只操作已通过 Startup gate 的 `LLM_WIKI_ROOT`。
- 使用知识仓库已有的 remote、分支和凭据。
- 推送前只读检查当前分支、`git status --short` 和 `git remote -v`；目标不明确时停止。
- 只 stage 本次任务文件；无法隔离无关 dirty 文件时停止并报告。

## Git flow

以 `LLM_WIKI_ROOT` 为 workdir。创建、审查或改写提交信息时，MUST activate the separate
`conventional-commits` skill。

## Conflict recovery

- 优先 `git pull --rebase`，不主动制造 merge commit。
- push 被拒后先获取并 rebase，再决定是否继续。
- 冲突时逐项核对双方意图；不得自动选择全部 `ours` 或 `theirs`。
- 无法可靠解决时运行 `git rebase --abort`，保留现场并报告。
