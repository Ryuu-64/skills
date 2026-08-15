# Repository Discovery

在执行任何 llm-wiki 任务前，从全局 Agent 指令读取 `LLM_WIKI_ROOT`。

1. 确认它是绝对路径。
2. 只读确认该目录同时包含 `AGENTS.md`、`index.md`、`log.md`、`wiki/` 和 `sources/`。
3. 声明缺失、路径不是绝对路径或任一标记缺失时停止，要求用户修正全局 Agent 指令。
4. 后续读取、写入、lint 和 Git 命令都显式使用该路径作为 workdir；跨仓库任务只对
   llm-wiki 应用此规则。
