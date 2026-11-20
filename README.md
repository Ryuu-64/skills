# Skills

AI Agent Skills 集合，遵循 [Agent Skills 规范](https://agentskills.io/specification)。

这个仓库本身就是一个 skills root。每个直接子目录如果包含 `SKILL.md`，就应当能被 agent 扫描并发现。

## 仓库结构

- 技能目录直接放在仓库根目录，不再按 `meta/`、`engineering/` 之类的分类目录嵌套。
- 每个技能的附加资源放在自己的目录内，例如 `references/`、`scripts/`、`assets/`。
- 技能应只保留本仓库维护的通用或可复用技能；项目专属技能跟随对应项目仓库维护。

## 结构检查

`evaluate-skills` 面向任意仓库、安装目录或独立文件夹中的单个 Agent
Skill。结构检查不调用模型：

```text
<python> evaluate-skills/scripts/evaluate.py validate --skill-path <skill目录>
```

`<python>` 表示 Python 3.11 或更高版本，并安装了
`evaluate-skills/scripts/requirements.txt` 中的依赖。

## 许可与来源

本仓库整体使用 [MIT License](./LICENSE)。

本仓库包含由 Ryuu64 编写和维护的技能，也包含改编自 [mattpocock/skills](https://github.com/mattpocock/skills) 与 [obra/superpowers](https://github.com/obra/superpowers) 的技能。

本仓库的改编主要包括：中文翻译、Agent Skills spec 合规 frontmatter、结构整理，以及针对 Codex 工作流的措辞调整。上游来源或借鉴关系会在相应技能的 `SKILL.md` frontmatter 中标注。

## 技能列表

| 技能 | 说明 | 来源 |
|------|------|------|
| [article-writing](./article-writing/SKILL.md) | 起草、改写和审稿文章、博客、电子通讯、观点文和长篇公开写作 | Ryuu |
| [browser-qa](./browser-qa/SKILL.md) | 在隔离真实浏览器中执行有界 Web 场景，并输出逐断言、逐能力的运行证据 | Ryuu |
| [codex-task](./codex-task/SKILL.md) | 创建新的正式 Codex 任务，或安全查找和管理已有任务 | Ryuu |
| [codex-task-write-review-loop](./codex-task-write-review-loop/SKILL.md) | 编排两个已存在的正式 Codex 任务 | Ryuu |
| [conventional-commits](./conventional-commits/SKILL.md) | 按 Conventional Commits v1.0.0 创建、修改、审查或建议 git commit message | Ryuu |
| [deliver-issues](./deliver-issues/SKILL.md) | 由 Coordinator 协调已有 Issue 的实现、验证和必要评审 | Ryuu |
| [deliver-issues-chatgpt-review](./deliver-issues-chatgpt-review/SKILL.md) | 保留 `deliver-issues` 的 Reviewer 分工，由 Implementer 在内置浏览器中使用 ChatGPT 完成最终 PR 评审 | Ryuu（原创） |
| [diagnose](./diagnose/SKILL.md) | 以复现、假设、验证为主线的严谨诊断流程 | mattpocock/skills |
| [docs-audit](./docs-audit/SKILL.md) | 只读审查项目文档体系，输出带证据的健康报告和修复批次 | Ryuu |
| [durable-context-placement](./durable-context-placement/SKILL.md) | 在 repo docs 与 Codex memories 之间定位持久上下文、判断 owner 和落点，并编排授权写回 | Ryuu |
| [durable-docs-writing](./durable-docs-writing/SKILL.md) | 将稳定结论写入已知的 repo doc 或 Codex memory | Ryuu |
| [evaluate-skills](./evaluate-skills/SKILL.md) | 对任意仓库、安装目录或独立文件夹中的 Agent Skill 做只读、证据绑定的结构评估 | Ryuu |
| [finish-development-branch](./finish-development-branch/SKILL.md) | 安全完成开发分支；按需审计和回收满足严格安全条件的历史 linked worktree | Ryuu（基于 obra/superpowers 改编） |
| [goal-framer](./goal-framer/SKILL.md) | 将模糊请求整理为包含范围、非目标、完成条件、验证方式和停止条件的目标合约 | Ryuu |
| [grill](./grill/SKILL.md) | 审讯方案并收敛关键决策；默认逐个推进，可小批量处理互不阻塞的低风险决策 | mattpocock/skills |
| [handoff](./handoff/SKILL.md) | 将当前对话压缩为可继续执行的交接材料 | mattpocock/skills |
| [improve-codebase-architecture](./improve-codebase-architecture/SKILL.md) | 从架构和可维护性角度寻找重构机会 | mattpocock/skills |
| [llm-wiki](./llm-wiki/SKILL.md) | 查询、研究、写入和维护独立的 llm-wiki 知识仓库 | Ryuu |
| [memory-maintenance](./memory-maintenance/SKILL.md) | 审计、合并和安全维护已声明的记忆存储，并按需加载 Codex memories adapter | Ryuu |
| [merge-pull-request](./merge-pull-request/SKILL.md) | 测试并合并单个 Pull Request，或将需要修改的 Pull Request 退回原 Implementer | Ryuu |
| [mvp-scope](./mvp-scope/SKILL.md) | 为已选定的产品或功能方向确定最小端到端首版 | Ryuu |
| [observe-and-prove](./observe-and-prove/SKILL.md) | 跑起来看真实结果而不是读代码猜；界面、命令行输出、报表和文档都适用，改后用完整改前改后截图和红框标出差异 | Ryuu |
| [plain-language](./plain-language/SKILL.md) | 帮助目标读者首次读懂重要内容，保留并解释必要术语，避免含义不透明的圈内说法，不把自造表达或内部标签说成正式术语 | Ryuu |
| [premise-audit](./premise-audit/SKILL.md) | 审查问题定义、既有机制与关键前提是否有证据支撑 | Ryuu |
| [preview-file-diffs](./preview-file-diffs/SKILL.md) | 在修改文本文件前预览可审阅 diff，根据反馈修订，并只应用用户明确批准的编辑 | Ryuu |
| [product-partner](./product-partner/SKILL.md) | 以宿主中性的合同设计持续澄清产品价值、业务优先级与边界，维护用户明确接受的版本化 requirement baseline；多宿主行为仍待验证 | Ryuu |
| [qa](./qa/SKILL.md) | 判断具体软件改动是否测够，并报告证据缺口、剩余风险和 QA 结论 | Ryuu |
| [research](./research/SKILL.md) | 对主题、问题、主张或决策开展来源可追溯的研究，并明确证据边界和不确定性 | Ryuu（研究协议改编自 llm-wiki） |
| [review-server-side-change-risk](./review-server-side-change-risk/SKILL.md) | 以精简入口和渐进细则审查服务端入口与状态变更的九维业务、安全、数据、发布与证据风险 | Ryuu |
| [run-in-app-chatgpt-review](./run-in-app-chatgpt-review/SKILL.md) | 在 Codex 内置浏览器中让 ChatGPT 独立审查软件改动，并修复和复审直至通过 | Ryuu |
| [setup-shared-agent-runtimes](./setup-shared-agent-runtimes/SKILL.md) | 初始化共享 Agent 运行时目录及其复用规则 | Ryuu |
| [setup-shared-agent-skills](./setup-shared-agent-skills/SKILL.md) | 将当前 Agent 的用户 skill 迁移到共享目录并设为默认安装位置 | Ryuu |
| [setup-shared-agents-md](./setup-shared-agents-md/SKILL.md) | 为当前 Agent 设置共享的 `AGENTS.md` 指令文件 | Ryuu |
| [sync-local-skills](./sync-local-skills/SKILL.md) | 默认全量同步和审计本地 skills，也可显式选择一个或多个 skill | Ryuu |
| [source-code-comments](./source-code-comments/SKILL.md) | 写、改、审查源码内注释，强调意图、约束、风险和契约 | Ryuu |
| [zoom-out](./zoom-out/SKILL.md) | 拉高视角理解模块在整体系统中的位置 | mattpocock/skills |

## 致谢

感谢 [mattpocock/skills](https://github.com/mattpocock/skills) 与 [obra/superpowers](https://github.com/obra/superpowers) 的公开分享。这两个项目共同构成了本仓库当前技能体系的主要上游来源。
