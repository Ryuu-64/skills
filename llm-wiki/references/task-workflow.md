# Task Workflow

## Modes

按主导意图选择一种模式：

| Mode | Use when | Completion boundary |
| --- | --- | --- |
| Query | 只查询已有知识、评估已有 research 是否足够，或明确只回答、不写库 | 读取所需页面并回答；不写文件、日志或 Git |
| Distill | 明确要求 llm-wiki research、调研或核验后接入、写回、沉淀、保存，或已授权捕获对话 | 默认先写 `sources/`；未结构化或待脱敏时写 `inbox/`；满足晋升门禁后才写 `wiki/`；同步导航并只写一个任务级日志事件 |
| Maintain | lint、整理、移动、重命名、修 skill、导航或来源治理，以及安装或 Git 同步 | 做最小范围维护并验证命中的规则 |

研究或核验与写回同时出现时选择 Distill。Sufficiency verdict 只决定研究能否停止和
材料可进入哪一层，不覆盖写回意图。

## Protocol Ownership

独立安装的 `llm-wiki` Skill 包完整拥有当前可执行维护协议。知识仓库的 `AGENTS.md` 只保留
入口；`wiki/` 不保存 llm-wiki 自身的操作手册。历史背景、事故和评测记录留在 `sources/`、
eval baseline 或 Git 历史中，不得作为当前执行规则。

## Execution order

按“定位 → 核验 → 写入与脱敏 → 质量检查 → Git”执行，只加载命中的 reference。

- Query 从 `index.md` 定位相关 `wiki/`，必要时追溯 `sources/`；不产生捕获、日志或 Git 副作用。
- Distill 写 `wiki/` 还需用户明确请求，并通过来源、claim 核验、去重、综合和质量门禁。
- 写入知识、导航或日志后执行 hard lint。只有用户明确授权时才提交、推送、同步或发布。
- 报告实际结果、写入层级、验证和缺口；能力不可用时停止对应门禁，不声称未执行步骤已完成。
