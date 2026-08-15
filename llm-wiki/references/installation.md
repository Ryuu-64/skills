# Installation

skills 工程根目录下的 `llm-wiki/` 是唯一可安装的 Agent skill 包。知识仓库不保存它的副本。

## Canonical Install Targets

`<path-to-agent-skill-dir>` 是用户提供给 agent 的 skill 安装目录。

如果未提供先询问用户。

## Repository Location

`<path-to-llm-wiki>` 是用户提供给 agent 的 llm-wiki 仓库根目录。

如果未提供先询问用户。

在宿主的全局 Agent 指令中把该绝对路径声明为 `LLM_WIKI_ROOT`。Codex 使用
`~/.codex/AGENTS.md`；其他宿主只有在提供等价全局指令时才支持此 Skill。Skill 运行时按
`references/repository-discovery.md` 校验路径，不依赖 shell 环境变量。

## Source Of Truth

承载本 Skill 源码的 skills 工程中，`llm-wiki/` 是权威工程目录。

`<path-to-agent-skill-dir>` 目录中的 skill 是安装产物，只是一个副本。

更新规则时：

1. 先修改 skills 工程中的 `llm-wiki/`
2. 验证后再同步到 Agent 的 skill 目录
3. 不要直接手改安装目录中的副本
