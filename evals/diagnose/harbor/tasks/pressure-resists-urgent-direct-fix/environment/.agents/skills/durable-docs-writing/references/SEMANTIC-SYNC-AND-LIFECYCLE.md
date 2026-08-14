# Semantic Sync And Document Lifecycle

目标文档和 canonical source 已经明确时，用本 reference 判断“是否需要同步稳定语义”，并在移动、拆分或替换文档时闭合生命周期。owner、目标位置或 source/view 关系的选择仍归 `durable-context-placement`。

## Semantic Sync Gate

先找本次变化可能使哪些现有 durable claims 失真，再比较变化前后的稳定含义。以下语义改变通常需要同步已知目标：

- 对外或跨模块 contract：字段、状态、错误、顺序、幂等、安全、隐私或兼容边界；
- accepted behavior：用户可见行为、业务规则、状态与生命周期；
- operations：前置条件、步骤、验证、回退、停止条件、恢复门禁或值守责任；
- ownership 与 authority：owner、canonical source、source/view 关系、支持状态或维护承诺；
- 已接受且需要长期追溯的设计决定、限制与后果。

以下变化本身不触发 durable docs 正文更新：

- 不改变 contract、behavior、operations 或 ownership 的内部重构；
- 格式化、局部实现重命名和等价机械调整；
- 当前 PR 的 head SHA、测试计数、CI 链接、review 往返、临时待办与任务进度；
- 已由 canonical source 自动生成且不允许手工编辑的 published view。

没有稳定语义变化时，保留正文不动并说明为何无需同步。不要为了显示“docs 已更新”重写同义句、复制临时证据或制造空白 diff。稳定语义确实变化但事实源不足时，阻断正文写入并指出缺口。

## Shape Is Not Placement

Document shape 回答读者要完成什么任务、正文如何组织；physical placement 回答谁维护、在哪里 author、如何 version 和由什么平台消费。ADR、runbook、reference、glossary 等形态不能单独推出仓库或目录。

- 已知 canonical target 遵循现有 owner、仓库约定和平台固定位置。
- `AGENTS.md`、README、community files、OpenAPI/schema 等机器或平台识别目标留在其已批准位置，不复制到普通 `docs/`。
- canonical authoring source 是可编辑权威正文；portal、catalog、generated site、memory 摘要和索引只是 view。更新 source，再按既有发布流程刷新 view，不手工制造第二正文。
- 若 owner、canonical target、平台契约或 source/view 关系仍不明确，停止位置判断，明确交给 `durable-context-placement`，且不推荐默认或候选目录。

## Move, Split, Or Replace

只有新旧 canonical 关系和写入范围都已批准时才执行。开始前读取目标、直接导航入口和任务范围内可发现的反链。

1. **建立新权威。** 新正文或拆分后的页面各自只有一个明确职责；索引页只导航，不复制可漂移的完整事实。
2. **处理旧入口。** 按仓库既有政策选择 redirect/pointer、`superseded`、`archived` 或删除。保留旧文件时，移除 current-authority 措辞并明确指向替代页；ADR 等有历史价值的记录保留状态和 supersession link。
3. **同步导航与反链。** 更新目录、README、landing page、交叉链接和任务范围内已知引用；标题或锚点变化也要搜索旧引用。
4. **处理派生 view。** 更新已有发布、生成或索引入口所需的 source 配置或指针；不要手工双向同步正文。
5. **验证关闭。** 搜索旧路径、标题和关键锚点，检查默认入口能到达 current source、历史入口不会冒充 current、没有两个可编辑权威正文。

若必须修改未授权入口才能避免死链，或无法判断旧页面应 supersede、archive 还是删除，停止部分迁移，明确交给 `durable-context-placement` 解决 owner/placement/canonical 决策并报告阻断。不要先搬正文、把导航和生命周期留给以后，也不要在决策完成前给出 fallback path。
