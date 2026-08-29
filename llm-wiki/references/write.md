# Write

## Choose the layer

- 尚未结构化、仍依赖对话上下文或待脱敏：写入 `inbox/YYYY-MM-DD-<topic>.md`。
- 对话捕获、原始资料、外部 URL 或研究记录：写入
  `sources/<中文主题>/<中文标题>.md`。文件名不保留日期前缀，frontmatter `title` 必须与
  文件名一致。纯规则维护或已有页面小修不强制新增 source。
- 稳定的跨来源知识：只有用户明确要求新增或更新 wiki，并通过下述晋升门禁后，才写入
  `wiki/<中文主题分类>/<中文主题名>.md`。
- 当前任务进度：留在项目任务文档或回复中，不进入 llm-wiki。

“沉淀、保存、写回知识库、如果值得就记下来”授权捕获，但不自动授权晋升 wiki。用户要求
跳过 source 或称内容已经成熟，也不能替代 provenance 与质量门禁。

## Write new concept frontmatter

新建的非保留 Markdown 直接使用本地 OKF 契约，不再复制 legacy 模板字段：

```yaml
---
type: <根据正文的主要语义角色填写描述性字符串>
title: <页面标题>
description: <一句话摘要>
---
```

- `type` 必须结合正文逐页决定；目录名与 legacy `source_type` 不能机械决定它，也没有闭集枚举。
- `title`、`description` 是本地最小集必填；可选 `tags` 必须为非空字符串列表。
- `status` 可省略，省略即 `stable`；出现时只用 `draft`、`stable`、`deprecated`。
- `sources` 只记录本页真实直接使用的材料，可指向 bundle 内 concept、外部 URL 或两者；每项必须有
  `resource`。正文不再人工维护一份通用来源清单，claim attribution 使用与 `sources[].id` 对应的
  Markdown footnote，关系链接留在有语境正文或 `Related`。
- `generated`、`verified` 都可省略；只有真实 actor 与时间已知时才写。不得猜测 ID，也不得从邮箱、
  Windows 用户名等环境信息自动生成 actor。
- 新页面不写 `created`、`updated`。旧页面按迁移批次保留，不因小修被迫一次性改完。

## Capture conversations

用户授权捕获后，保存脱敏的研究或决策记录，不保存聊天逐字稿。至少记录：

- 问题、范围和可复用结论；
- 用户材料、外部事实、Agent 推断和偏好的证据边界；
- 已核验来源、反证、未知项与适用条件；
- 当前落点，以及晋升还缺少什么。

当前对话和 Agent 分析只能作为“待验证的对话判断”，不能为外部事实作证。

## Wiki promotion gate

写入 `wiki/` 前逐项确认：

1. **明确授权**：用户明确要求新增或更新 wiki，而不只是捕获或保存。
2. **来源存在**：`sources/` 已记录用户材料、外部来源和对话判断的证据边界。
3. **研究通过**：需要外部事实时，已由 `research` skill 核验关键 claim、来源适配性、冲突、
   适用范围和证据充分性。
4. **综合增量**：内容形成跨来源结构、比较、解释或稳定方法，不是改写单条 source。
5. **去重与落点**：已检查现有 wiki，并确定应更新的页面或新增位置。
任一项为 false 或关键事实仍未知时，停止在 `sources/`；仍高度依赖上下文或未完成脱敏时，
停止在 `inbox/`。

## Maintain structure

- 新增或重命名页面时不维护根级全库索引；页面文件、路径和 frontmatter 是可搜索的唯一清单。
- 移动 source 时修复 wikilink、Markdown 相对链接、来源目录和相关 wiki 来源段。
- 有实质写入时更新当月日志；一次用户任务或 pipeline run 只写一个顶层事件。

## Redact before writing

用户已授权保存时，先脱敏再写入：

| Category | Replace with |
| --- | --- |
| 公司、产品、客户或合作方 | 行业类别或角色 |
| 项目代号 | 系统类型 |
| 代码片段 | 去除业务细节后的技术模式 |
| IP、域名或内部 URL | 系统角色或位置 |
| 精确数字 | 不可反推业务的数量级 |
| 人名或团队名 | 职责或组织角色 |

开源工具、通用设计模式、公开 API、论文和公开价格通常可保留。

## Write one log event

日志写入 `logs/YYYY/YYYY-MM.md`；`logs/index.md` 只保存月份导航。

- 顶层事件以 `- ` 开头，放在 `## YYYY-MM-DD` 下；同日追加到该日期块末尾。
- 月文件日期从旧到新。新月份创建 `# Log YYYY-MM`，并把月份链接加到日志索引顶部。
- 事件只概括结果、范围和证据边界，不写逐文件流水账、完整过程或敏感信息。
- 已完成月份只追加，不移动、压缩或重写旧事件。
