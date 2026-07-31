# Skills

AI Agent Skills 集合，遵循 [Agent Skills 规范](https://agentskills.io/specification)。

这个仓库本身就是一个 skills root。每个直接子目录如果包含 `SKILL.md`，就应当能被 agent 扫描并发现。

## 仓库结构

- 技能目录直接放在仓库根目录，不再按 `meta/`、`engineering/` 之类的分类目录嵌套。
- 每个技能的附加资源放在自己的目录内，例如 `references/`、`scripts/`、`assets/`。
- 技能应只保留本仓库维护的通用或可复用技能；项目专属技能跟随对应项目仓库维护。

## 开发计划

- [Product/Delivery 有界执行与预算治理](./docs/plan/product-delivery-bounded-execution-budget-governance.md)：P0 通用契约与 P1 硬预算实现已合入并完成 deterministic 验证；P1 完整行为验收及 P2–P4 仍待推进。

## 分析与设计输入

- [obra/superpowers Skill 体系对本仓库的启发](./docs/analysis/obra-superpowers-skill-system-lessons.md)：记录默认交付路线、渐进式披露、不可变审查包、循环断路器和跨 skill 验证方面的启发；当前状态为 `DEFERRED`，不代表已批准实施。

## 许可与来源

本仓库整体使用 [MIT License](./LICENSE)。

本仓库包含三类内容：改编自 [mattpocock/skills](https://github.com/mattpocock/skills) 的技能、改编自 [obra/superpowers](https://github.com/obra/superpowers) 的技能，以及由 Ryuu64 编写的原创技能。

本仓库的改编主要包括：中文翻译、Agent Skills spec 合规 frontmatter、结构整理，以及针对 Codex 工作流的措辞调整。每个技能的 `SKILL.md` frontmatter 都会单独标注来源信息；改编技能标注上游来源，原创技能标注作者或借鉴关系。

## 技能列表

| 技能 | 说明 | 来源 |
|------|------|------|
| [article-writing](./article-writing/SKILL.md) | 起草、改写和审稿文章、博客、电子通讯、观点文和长篇公开写作 | Ryuu（原创） |
| [caveman](./caveman/SKILL.md) | 超压缩通信模式，减少无效 token 开销 | mattpocock/skills |
| [code-comments](./code-comments/SKILL.md) | 写、改、审查源码内注释，强调意图、约束、风险和契约 | Ryuu（原创） |
| [conventional-commits](./conventional-commits/SKILL.md) | 按 Conventional Commits v1.0.0 创建、修改、审查或建议 git commit message | Ryuu（原创） |
| [code-naming](./code-naming/SKILL.md) | 为类、方法、变量、测试等代码标识符命名或改名 | Ryuu（原创） |
| [codex-task-create](./codex-task-create/SKILL.md) | 创建新的、用户可直接继续对话的正式 Codex 任务 | Ryuu（原创） |
| [codex-task-manage](./codex-task-manage/SKILL.md) | 查找、读取、打开、监控、续接或 fork 已存在的 Codex 任务 | Ryuu（原创） |
| [product-partner](./product-partner/SKILL.md) | 以宿主中性的合同设计持续澄清产品价值、业务优先级与边界，维护用户明确接受的版本化 requirement baseline；多宿主行为仍待验证 | Ryuu（原创） |
| [delivery-partner](./delivery-partner/SKILL.md) | 以宿主中性的交付合同接收准确产品交接、明确工作目录或已接受目标；内部完成工作选择、派工、审查、验证、恢复与反馈，具体 worker/session transport 由可选宿主 adapter 映射；多宿主行为仍待验证 | Ryuu（原创） |
| [codex-task-write-review-loop](./codex-task-write-review-loop/SKILL.md) | 编排两个已存在的正式 Codex 任务，以唯一 Writer 和只读 Reviewer 完成有界写审修复闭环 | Ryuu（原创） |
| [codex-memories-maintenance](./codex-memories-maintenance/SKILL.md) | 维护 Codex 本地 memories 文件夹的合并、摘要、审计、extension 和空态规则 | Ryuu（原创） |
| [diagnose](./diagnose/SKILL.md) | 以复现、假设、验证为主线的严谨诊断流程 | mattpocock/skills |
| [docs-audit](./docs-audit/SKILL.md) | 只读审查项目文档体系，输出带证据的健康报告和修复批次 | Ryuu（原创） |
| [durable-context-sync](./durable-context-sync/SKILL.md) | 在 repo docs 与 Codex memories 之间定位持久上下文、判断 owner 和落点，并编排授权写回 | Ryuu（原创） |
| [durable-docs-writing](./durable-docs-writing/SKILL.md) | 将稳定结论写入已知的 repo doc 或 Codex memory | Ryuu（原创） |
| [goal-framer](./goal-framer/SKILL.md) | 将模糊请求整理为包含范围、非目标、完成条件、验证方式和停止条件的目标合约 | Ryuu（原创） |
| [grill](./grill/SKILL.md) | 审讯方案并收敛关键决策；默认逐个推进，可小批量处理互不阻塞的低风险决策 | mattpocock/skills |
| [handoff](./handoff/SKILL.md) | 将当前对话压缩为可继续执行的交接材料 | mattpocock/skills |
| [improve-codebase-architecture](./improve-codebase-architecture/SKILL.md) | 从架构和可维护性角度寻找重构机会 | mattpocock/skills |
| [review-server-side-change-risk](./review-server-side-change-risk/SKILL.md) | 以精简入口和渐进细则审查服务端入口与状态变更的九维业务、安全、数据、发布与证据风险 | Ryuu（原创） |
| [skill-lifecycle-sync](./skill-lifecycle-sync/SKILL.md) | 同步和审计本地 skill 安装面，支持 dry-run、退役归档、例外保留和指纹验证 | Ryuu（原创） |
| [skill-writing](./skill-writing/SKILL.md) | 设计与审查 skill 的职责、routing、可执行协议和验证证据 | Ryuu（原创，参考 mattpocock/skills 与 obra/superpowers） |
| [tdd](./tdd/SKILL.md) | 用红绿重构循环实现功能或修复缺陷 | mattpocock/skills |
| [verification-before-completion](./verification-before-completion/SKILL.md) | 在宣称完成前强制做验证闭环 | obra/superpowers |
| [zoom-out](./zoom-out/SKILL.md) | 拉高视角理解模块在整体系统中的位置 | mattpocock/skills |

## 致谢

感谢 [mattpocock/skills](https://github.com/mattpocock/skills) 与 [obra/superpowers](https://github.com/obra/superpowers) 的公开分享。这两个项目共同构成了本仓库当前技能体系的主要上游来源。
