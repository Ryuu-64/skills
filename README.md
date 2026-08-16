# Skills

AI Agent Skills 集合，遵循 [Agent Skills 规范](https://agentskills.io/specification)。

这个仓库本身就是一个 skills root。每个直接子目录如果包含 `SKILL.md`，就应当能被 agent 扫描并发现。

## 仓库结构

- 技能目录直接放在仓库根目录，不再按 `meta/`、`engineering/` 之类的分类目录嵌套。
- 每个技能的附加资源放在自己的目录内，例如 `references/`、`scripts/`、`assets/`。
- 技能应只保留本仓库维护的通用或可复用技能；项目专属技能跟随对应项目仓库维护。

## 测试

跨平台统一入口：

```text
<python> evaluate-skills/scripts/evaluate.py check --repo-root .
<python> evaluate-skills/scripts/evaluate.py status --repo-root .
```

`<python>` 表示 Python 3.11 或更高版本，并安装了 `evaluate-skills/scripts/requirements.txt` 中的依赖。`check` 只运行不调用模型的确定性检查；`status` 只读盘点 Harbor evidence 与 baseline。行为测试必须显式使用 `run --skill <name> --allow-llm` 并选择 `--case-id` 或 `--full`；只有通过的完整 attempt 才能由 `accept-baseline --skill <name>` 接受。覆盖范围、结果含义和 fail-closed 规则见 [Repository Evaluation Adapter](./docs/testing.md)。

## 共享 Skill 约定

- [共享 Skill 的私有上下文边界（设计提案）](./docs/references/private-context-boundary.md)：待评审的共享能力协议、本机私有资料与 memory 索引分工，以及相关 skill 的候选优化项和验证案例。

## 许可与来源

本仓库整体使用 [MIT License](./LICENSE)。

本仓库包含三类内容：改编自 [mattpocock/skills](https://github.com/mattpocock/skills) 的技能、改编自 [obra/superpowers](https://github.com/obra/superpowers) 的技能，以及由 Ryuu64 编写的原创技能。

本仓库的改编主要包括：中文翻译、Agent Skills spec 合规 frontmatter、结构整理，以及针对 Codex 工作流的措辞调整。每个技能的 `SKILL.md` frontmatter 都会单独标注来源信息；改编技能标注上游来源，原创技能标注作者或借鉴关系。

## 技能列表

| 技能 | 说明 | 来源 |
|------|------|------|
| [agent-runtimes](./agent-runtimes/SKILL.md) | 在 `~/.agents/runtimes/` 统一复用和安装 Agent 所需运行时 | Ryuu（原创） |
| [article-writing](./article-writing/SKILL.md) | 起草、改写和审稿文章、博客、电子通讯、观点文和长篇公开写作 | Ryuu（原创） |
| [browser-qa](./browser-qa/SKILL.md) | 在隔离真实浏览器中执行有界 Web 场景，并输出逐断言、逐能力的运行证据 | Ryuu（原创） |
| [source-code-comments](./source-code-comments/SKILL.md) | 写、改、审查源码内注释，强调意图、约束、风险和契约 | Ryuu（原创） |
| [conventional-commits](./conventional-commits/SKILL.md) | 按 Conventional Commits v1.0.0 创建、修改、审查或建议 git commit message | Ryuu（原创） |
| [codex-task](./codex-task/SKILL.md) | 创建新的正式 Codex 任务，或安全查找和管理已有任务 | Ryuu（原创） |
| [product-partner](./product-partner/SKILL.md) | 以宿主中性的合同设计持续澄清产品价值、业务优先级与边界，维护用户明确接受的版本化 requirement baseline；多宿主行为仍待验证 | Ryuu（原创） |
| [delivery-partner](./delivery-partner/SKILL.md) | 编排已有需求的实施、验证、评审、集成与完成，不复制各执行 skill 的具体协议 | Ryuu（原创） |
| [verify-changes](./verify-changes/SKILL.md) | 对一个明确候选改动选择并执行与行为和风险相称的检查，产出候选绑定的证据回执 | Ryuu（原创） |
| [review-changes](./review-changes/SKILL.md) | 只读审查一个明确候选改动，仅报告本次引入且有证据的重要问题 | Ryuu（原创） |
| [codex-task-write-review-loop](./codex-task-write-review-loop/SKILL.md) | 编排两个已存在的正式 Codex 任务，以唯一 Writer 和只读 Reviewer 完成有界写审修复闭环 | Ryuu（原创） |
| [finish-development-branch](./finish-development-branch/SKILL.md) | 安全完成开发分支；按需审计和回收满足严格门禁的历史 linked worktree | Ryuu（基于 obra/superpowers 改编） |
| [memory-maintenance](./memory-maintenance/SKILL.md) | 审计、合并和安全维护已声明的记忆存储，并按需加载 Codex memories adapter | Ryuu（原创） |
| [diagnose](./diagnose/SKILL.md) | 以复现、假设、验证为主线的严谨诊断流程 | mattpocock/skills |
| [docs-audit](./docs-audit/SKILL.md) | 只读审查项目文档体系，输出带证据的健康报告和修复批次 | Ryuu（原创） |
| [durable-context-placement](./durable-context-placement/SKILL.md) | 在 repo docs 与 Codex memories 之间定位持久上下文、判断 owner 和落点，并编排授权写回 | Ryuu（原创） |
| [durable-docs-writing](./durable-docs-writing/SKILL.md) | 将稳定结论写入已知的 repo doc 或 Codex memory | Ryuu（原创） |
| [goal-framer](./goal-framer/SKILL.md) | 将模糊请求整理为包含范围、非目标、完成条件、验证方式和停止条件的目标合约 | Ryuu（原创） |
| [grill](./grill/SKILL.md) | 审讯方案并收敛关键决策；默认逐个推进，可小批量处理互不阻塞的低风险决策 | mattpocock/skills |
| [premise-audit](./premise-audit/SKILL.md) | 审查问题定义、既有机制与关键前提是否有证据支撑 | Ryuu（原创） |
| [handoff](./handoff/SKILL.md) | 将当前对话压缩为可继续执行的交接材料 | mattpocock/skills |
| [improve-codebase-architecture](./improve-codebase-architecture/SKILL.md) | 从架构和可维护性角度寻找重构机会 | mattpocock/skills |
| [llm-wiki](./llm-wiki/SKILL.md) | 查询、研究、写入和维护独立的 llm-wiki 知识仓库 | Ryuu（原创） |
| [review-server-side-change-risk](./review-server-side-change-risk/SKILL.md) | 以精简入口和渐进细则审查服务端入口与状态变更的九维业务、安全、数据、发布与证据风险 | Ryuu（原创） |
| [skill-lifecycle-sync](./skill-lifecycle-sync/SKILL.md) | 同步和审计本地 skill 安装面，支持 dry-run、退役归档、例外保留和指纹验证 | Ryuu（原创） |
| [skill-writing](./skill-writing/SKILL.md) | 设计与审查 skill 的职责、routing、核心协议、资源布局和适度评测计划 | Ryuu（原创，参考 mattpocock/skills 与 obra/superpowers） |
| [evaluate-skills](./evaluate-skills/SKILL.md) | 对任意仓库、安装目录或独立文件夹中的 Agent Skill 做只读、证据绑定的结构与行为评估 | Ryuu（原创） |
| [verification-before-completion](./verification-before-completion/SKILL.md) | 在做正面状态断言前，审核已有证据是否支持该断言 | obra/superpowers |
| [zoom-out](./zoom-out/SKILL.md) | 拉高视角理解模块在整体系统中的位置 | mattpocock/skills |

## 致谢

感谢 [mattpocock/skills](https://github.com/mattpocock/skills) 与 [obra/superpowers](https://github.com/obra/superpowers) 的公开分享。这两个项目共同构成了本仓库当前技能体系的主要上游来源。
