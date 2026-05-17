# Installation

`skills/llm-wiki/` 是唯一可安装的 Agent skill。不要把内部 references 拆成多个 skill，也不要安装旧的 `curate-wiki`、`fact-check`、`sync-wiki`、`sanitize-for-wiki`、`draw-diagrams` 或 `llm-wiki-workflow`。

## Canonical Install Targets

使用用户主目录变量，不要写死具体用户名：

```text
Codex:      %USERPROFILE%\.codex\skills\llm-wiki
Claude:     %USERPROFILE%\.claude\skills\llm-wiki
macOS/Linux Codex:  ~/.codex/skills/llm-wiki
macOS/Linux Claude: ~/.claude/skills/llm-wiki
```

## Source Of Truth

仓库内 `skills/llm-wiki/` 是规则源。Agent skill 目录中的副本是安装产物。

更新规则时：

1. 先修改仓库内 `skills/llm-wiki/`
2. 再同步到 Codex / Claude 的 skill 目录
3. 不要直接手改安装目录中的副本

## Repository Location

已安装的 skill 不应依赖固定机器路径。执行时只通过 `LLM_WIKI_ROOT` 定位仓库，并按 `references/repository-discovery.md` 校验根目录标记。

常见设置方式：

- PowerShell: `$env:LLM_WIKI_ROOT = "<path-to-llm-wiki>"`
- `cmd.exe`: `set LLM_WIKI_ROOT=<path-to-llm-wiki>`
- bash/zsh: `export LLM_WIKI_ROOT="<path-to-llm-wiki>"`

如果 `LLM_WIKI_ROOT` 未设置，或设置后未命中根目录标记，停止自动执行并要求用户修正。

## Install Script

Windows 上可从 llm-wiki 仓库根目录运行：

```powershell
.\skills\llm-wiki\scripts\install.ps1
```

脚本只使用 `$env:USERPROFILE` 和当前仓库路径，不写死具体用户名。
