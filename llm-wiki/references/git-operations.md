# Git Operations

本文件约束 llm-wiki 知识仓库中的 Git 操作；不规定特定托管平台、仓库地址或凭据方案。

## Repository Boundary

- 知识仓库与 Skill 源码仓库是两个独立 Git 仓库。
- 在知识仓库中只操作已确认的 `LLM_WIKI_ROOT`；维护 Skill 时只操作承载其源码的 skills 工程。
- 使用目标仓库已经配置的 remote、分支和凭据。除非用户明确要求，不新增、删除或改写 remote。
- 推送前先只读检查当前分支、`git status --short` 和 `git remote -v`；无法确定目标时停止。

## Normal Sync Flow

所有命令的 workdir 必须是已通过 `references/repository-discovery.md` 确认的 `LLM_WIKI_ROOT`。

```text
git pull --rebase <remote> <branch>
... 写入 LLM_WIKI_ROOT 下的文件 ...
git add <本次任务相关文件>
git commit -m "<type>: <description>"
git push <remote> <branch>
```

只 stage 本次任务相关文件。工作区有无关 dirty 文件时，不要顺手 stage；无法隔离时停止并报告。

## Commit Message

提交信息遵循 Conventional Commits。常用类型：

- `docs:` 新增或更新 wiki 页面、source 页面。
- `fix:` 修正错误、修复断链、补 frontmatter 或修正可执行规则错配。
- `refactor:` 重组目录、重命名或移动文件。
- `feat:` 新增模板、工具或集成能力。

## Credentials

复用宿主环境已经配置的凭据机制。不得把 token、密码或带明文凭据的 remote URL 写入
Skill、知识仓库、日志或聊天输出。认证失败时报告失败，不自行创建或持久化新凭据。

## Installed Skill Sync

Skill 源码更新后的安装同步只在 skills 工程与用户提供的安装目录之间进行，不经过知识仓库。
安装目标与权威来源见 `references/installation.md`。

## Drift Check

当修改 Git、remote、credential、repository discovery、安装路径或提交推送规则时，至少检查：

```powershell
rg -n "git push|remote|credential|LLM_WIKI_ROOT" AGENTS.md wiki/知识库
git remote -v
```

处理原则：

- 独立安装的 `llm-wiki` Skill 保存当前可执行规则
- `AGENTS.md` 只保留入口级摘要并指向 skill
- 历史、架构背景、复盘和设计依据留在 `sources/`、eval baseline 或 Git 历史中
- `sources/` 是证据层，只追加不改写
