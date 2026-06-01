# Platform Prerequisites

此 skill 需要：

- 子 Agent / 任务委托机制。
- 明确的实现计划，每个任务有规格说明和验收标准。
- VCS 访问，用于 diff 检查、集成和提交。

不同 Agent 平台的委托机制不同：

- Hermes：使用 `delegate_task`，如果可用。
- Claude Code：使用 Task tool。
- Codex：当已批准的批次/实现计划包含多个相对独立的文件、模块、子系统或验收点时，主动建议使用 sub-agent / delegation / parallel agent work；只有用户明确确认，或已在当前线程授予持续许可时，才实际派生 sub-agent。

如果当前平台没有可用的委托能力，不要模拟这个流程；改为手动执行计划，或把工作拆成 handoff 文档交给新会话。
