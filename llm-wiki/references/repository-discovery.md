# Repository Discovery

在执行 llm-wiki 任务前，先通过环境变量确认仓库根目录。唯一真源是 `LLM_WIKI_ROOT`。

## Discovery Rule

1. 读取环境变量 `LLM_WIKI_ROOT`
2. 用该值检查根目录判定标记
3. 全部命中后，才可记为本次任务唯一的 `LLM_WIKI_ROOT`
4. 若变量缺失、为空或校验失败，停止自动执行，直接要求用户设置或确认路径

## 根目录判定标记

一个目录只有同时满足以下条件，才可视为 llm-wiki 根目录：

- 存在 `AGENTS.md`
- 存在 `index.md`
- 存在 `log.md`
- 存在 `wiki/`
- 存在 `sources/`
- 存在 `skills/`

## Cross-Platform Notes

`LLM_WIKI_ROOT` 这套规则本身是跨平台的，Windows、Linux、macOS 都可用；区别只在各自读取环境变量的语法：

- PowerShell: `$env:LLM_WIKI_ROOT`
- `cmd.exe`: `%LLM_WIKI_ROOT%`
- bash/zsh/fish: `$LLM_WIKI_ROOT`

## 发现后的使用方式

- 后续 shell / git / 读取命令一律显式设置 `workdir` 为已确认的 `LLM_WIKI_ROOT`
- 引用仓库内规则时，默认从该根目录解析相对路径
- 写入 `wiki/`、`sources/`、`inbox/`、`skills/`、`index.md`、`log.md` 时，一律写入 `LLM_WIKI_ROOT` 下的路径
- 若当前任务跨多个仓库，只把这套规则用于 llm-wiki 本身，不外推到其他仓库
