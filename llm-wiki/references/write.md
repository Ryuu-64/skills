# Write

## Choose the layer

- 尚未结构化、仍依赖对话上下文或待脱敏：写入 `inbox/YYYY-MM-DD-<topic>.md`。
- 脱敏后的研究或决策记录、原始资料或外部 URL：写入
  `references/<中文主题>/.../<中文标题>.md`。文件名不保留日期前缀，frontmatter `title`
  必须与文件名一致。纯规则维护或已有页面小修不强制新增 concept。
- 稳定的跨来源知识：只有用户明确要求新增或更新 wiki，并满足下述条件后，才写入
  `wiki/<中文主题分类>/<中文主题名>.md`。
- 当前任务进度：留在项目任务文档或回复中，不进入 llm-wiki。

用户说“沉淀、保存、写回知识库、如果值得就记下来”时，表示允许保存研究或决策记录，但不表示
允许新增或更新 wiki 页面。即使用户要求跳过 `references/`，或表示内容已经成熟，也仍须记录
provenance（内容和结论来自哪里），并满足写入 wiki 的全部条件。

新 concept 只写入 `references/`。迁移期间，`sources/` 只保存尚未迁移的旧 concept；查询、
链接解析、lint 和维护同时读取两个目录。按主题分批迁移，每批同时移动页面并修复相关链接、
`sources[].resource` 和导航，不在 `sources/` 留重定向或占位页。全部迁移后删除这段兼容规则。

## Write page metadata

新建或实质修改非保留 Markdown 时，按 [Metadata contract](metadata-contract.md) 写 frontmatter。

- `type` 必须结合正文的主要语义角色逐页决定，不能根据目录名机械推断。
- `sources` 只记录本页真实直接使用的材料，可指向 bundle 内的 concept、外部 URL 或两者。
  按 OKF 的 `per-claim attribution` 规则，正文中的具体事实或结论使用与 `sources[].id` 对应的
  Markdown footnote 标明来源。关系链接留在有语境正文或 `Related`。

## 保存对话中的研究或决策记录

用户允许保存后，写入脱敏的研究或决策记录，不保存聊天逐字稿。至少记录：

- 问题、范围和可复用结论；
- 用户材料、外部事实、Agent 推断和偏好的证据边界；
- 已核验来源、反证、未知项与适用条件；
- 当前保存在哪一层，以及写入 wiki 还缺少哪些条件。

当前对话和 Agent 分析只能作为“待验证的对话判断”，不能为外部事实作证。

## 写入 wiki 前必须满足的条件

新增或更新 wiki 页面前，逐项确认：

1. 用户明确要求新增或更新 wiki 页面，而不只是保存研究或决策记录。
2. `references/` 中的 concept 已保存用户材料、外部来源和对话判断，并说明各自的证据边界。
3. 需要外部事实时，`research` skill 已核验关键事实和结论；所用来源适合当前问题，已处理冲突
   和适用范围，证据足以支持这些结论。
4. 内容基于来源形成新的结构、比较、解释或稳定方法，而不是改写一份来源材料。
5. 已检查现有 wiki，确定更新哪个页面，或在哪里新建页面。
任一条件不满足，或关键事实仍未知时，停止在 `references/`；仍高度依赖上下文或未完成脱敏时，
停止在 `inbox/`。

## Maintain structure

- 新增或重命名页面时不维护根级全库索引；页面文件、路径和 frontmatter 是可搜索的唯一清单。
- 移动 `references/` 中的 concept 或迁移 `sources/` 旧 concept 时，修复 wikilink、Markdown
  相对链接、`sources[].resource`、来源目录和相关 wiki 来源段。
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
