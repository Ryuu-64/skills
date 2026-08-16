# Git

本文件只约束 llm-wiki 知识仓库中的 Git 操作。

## Repository boundary

- 只操作已通过 Startup gate 的 `LLM_WIKI_ROOT`。
- 使用知识仓库已有的 remote、分支和凭据。除非用户明确要求，不增删或改写 remote。
- 推送前只读检查当前分支、`git status --short` 和 `git remote -v`；目标不明确时停止。
- 只 stage 本次任务文件；无法隔离无关 dirty 文件时停止并报告。

## Git flow

只有用户明确授权时才提交、推送或同步。以 `LLM_WIKI_ROOT` 为 workdir：

```text
git pull --rebase <remote> <branch>
... 执行本次修改并验证 ...
git add <本次任务相关文件>
git commit -m "<type>: <description>"
git push <remote> <branch>
```

提交信息遵循 Conventional Commits：`docs:` 用于知识内容，`fix:` 用于错误或规则错配，
`refactor:` 用于移动或重组，`feat:` 用于新增能力。

复用宿主已有凭据。不得把 token、密码或带明文凭据的 remote URL 写入 Skill、知识仓库、
日志或回复；认证失败时报告失败，不自行创建或持久化新凭据。

## Conflict recovery

- 优先 `git pull --rebase`，不主动制造 merge commit。
- push 被拒后先获取并 rebase，再决定是否继续。
- 冲突时逐项核对双方意图；不得自动选择全部 `ours` 或 `theirs`。
- 无法可靠解决时运行 `git rebase --abort`，保留现场并报告。
