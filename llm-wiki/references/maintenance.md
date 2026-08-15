# Maintenance

本文件约束 Skill 安装，以及 Skill 源码仓库和 llm-wiki 知识仓库中的 Git 边界。

## Source and installation

skills 工程根目录下的 `llm-wiki/` 是唯一权威源码。Agent skill 安装目录中的副本是安装产物；
知识仓库不保存 Skill 副本或操作手册。

安装目标和知识仓库位置必须由用户提供。不要猜测路径：

- `<path-to-agent-skill-dir>`：Agent skill 安装目录。
- `<path-to-llm-wiki>`：llm-wiki 知识仓库根目录。

在宿主的全局 Agent 指令中把知识仓库绝对路径声明为 `LLM_WIKI_ROOT`。Codex 使用
`~/.codex/AGENTS.md`；其他宿主必须提供等价的全局指令。运行时读取该指令，不依赖 shell
环境变量。

更新 Skill 时先修改 skills 工程中的权威源码，验证后再同步到用户提供的安装目录；不得直接
手改安装副本。

## Repository boundary

- Skill 源码仓库与 llm-wiki 知识仓库是两个独立 Git 仓库。
- 维护 Skill 时只操作承载源码的 skills 工程。
- 操作知识仓库时只使用已通过 Startup gate 的 `LLM_WIKI_ROOT`。
- 使用目标仓库已有的 remote、分支和凭据。除非用户明确要求，不增删或改写 remote。
- 推送前只读检查当前分支、`git status --short` 和 `git remote -v`；目标不明确时停止。
- 只 stage 本次任务文件；无法隔离无关 dirty 文件时停止并报告。

## Git flow

只有用户明确授权时才提交、推送或同步。以目标仓库为 workdir：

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

## Drift check

修改 repository discovery、安装、remote、credential 或提交推送规则时，检查 Skill、全局入口
和知识仓库入口是否漂移。处理原则：

- Skill 保存当前可执行协议。
- 知识仓库 `AGENTS.md` 只保留入口摘要并指向 Skill。
- 历史、架构背景和设计依据留在 `sources/`、eval baseline 或 Git 历史。
- `sources/` 是证据层，只追加，不为同步规则而改写历史材料。
