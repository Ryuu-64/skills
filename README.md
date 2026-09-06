# Skills

AI Agent Skills 集合，遵循 [Agent Skills 规范](https://agentskills.io/specification)。

这个仓库本身就是一个 skills root。每个直接子目录如果包含 `SKILL.md`，就应当能被 agent 扫描并发现。

## 仓库结构

- 技能目录直接放在仓库根目录，不再按 `meta/`、`engineering/` 之类的分类目录嵌套。
- 每个技能的附加资源放在自己的目录内，例如 `references/`、`scripts/`、`assets/`。
- 技能应只保留本仓库维护的通用或可复用技能；项目专属技能跟随对应项目仓库维护。

## 测试

归属于具体 Skill 的仓库级测试统一放在仓库根级
`tests/skills/<skill>/` 中，并通过
`<python> -m pytest tests/skills/<skill>` 单独运行。不要把仓库测试放进
`<skill>/tests/` 或其他会随 Skill 注入 agent sandbox 的目录。

`evaluate-skills` 面向任意仓库、安装目录或独立文件夹中的单个 Agent
Skill。结构检查不调用模型：

```text
<python> evaluate-skills/scripts/evaluate.py validate --skill-path <skill目录>
```

`<python>` 表示 Python 3.11 或更高版本，并安装了
`evaluate-skills/scripts/requirements.txt` 中的依赖。

行为评估只使用标准 Harbor Tasks、Dataset 和参考 Job 配置。Harbor 0.22.0
在 Python 3.12–3.14 的 Windows 默认代码页下不能可靠读取 UTF-8 任务文件，
因此通过启用 UTF-8 mode 的同一 Python 环境调用：

```text
<python> -X utf8 -m harbor.cli.main run -c <config>
```

CI 若直接调用 `harbor`，只为该步骤设置 `PYTHONUTF8=1`。升级到显式按
UTF-8 读取任务文件的 Harbor 版本后，应移除这项临时兼容措施。

人工维护的 case source 位于 `evals/harbor/cases/<skill>/`；公共 verifier 和
Docker/test 模板只在 `evals/harbor/shared/` 保留一份。运行前先把所需 case
物化为 Git 忽略的标准 Harbor Dataset：

```text
<python> evals/harbor/materialize.py --skill <skill>
```

物化结果位于 `artifacts/harbor/generated-datasets/<skill>/`，参考 Job 配置位于
`configs/harbor/run_<skill>.yaml`，Job 产物写入
`artifacts/harbor/<skill>/`。生成的 Dataset 是可重建的运行产物，不应编辑或
提交；发布时才把物化结果保存为版本化快照。评测资产仍位于注入的 Skill
目录之外。`materialize.py` 只组装 Task 文件，不包装 Harbor 进程，也不生成
平行的 benchmark 索引。详见 [`evaluate-skills`](./evaluate-skills/SKILL.md)
和 [`evals/harbor`](./evals/harbor/README.md)。

从仓库根目录运行，例如：

```text
<python> evals/harbor/materialize.py --skill research
<python> -X utf8 -m harbor.cli.main run -c configs/harbor/run_research.yaml
```

Harbor 行为评估使用仓库声明的稳定版本，可通过
`evaluate-skills/scripts/requirements-harbor.txt` 安装。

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
| [codex-task-write-review-loop](./codex-task-write-review-loop/SKILL.md) | 编排两个已存在的正式 Codex 任务，以唯一 Writer 和只读 Reviewer 完成有界写审修复闭环 | Ryuu |
| [conventional-commits](./conventional-commits/SKILL.md) | 按 Conventional Commits v1.0.0 创建、修改、审查或建议 git commit message | Ryuu |
| [delivery-partner](./delivery-partner/SKILL.md) | 主动发现并编排仓库交付工作，推进实施、验证、评审、集成与完成 | Ryuu |
| [delivery-partner-chatgpt-review](./delivery-partner-chatgpt-review/SKILL.md) | 保留 Delivery Partner 的 Reviewer 角色，由 Implementer 在内置浏览器中使用 ChatGPT 完成最终 PR 评审 | Ryuu（原创） |
| [diagnose](./diagnose/SKILL.md) | 以复现、假设、验证为主线的严谨诊断流程 | mattpocock/skills |
| [docs-audit](./docs-audit/SKILL.md) | 只读审查项目文档体系，输出带证据的健康报告和修复批次 | Ryuu |
| [durable-context-placement](./durable-context-placement/SKILL.md) | 在 repo docs 与 Codex memories 之间定位持久上下文、判断 owner 和落点，并编排授权写回 | Ryuu |
| [durable-docs-writing](./durable-docs-writing/SKILL.md) | 将稳定结论写入已知的 repo doc 或 Codex memory | Ryuu |
| [evaluate-skills](./evaluate-skills/SKILL.md) | 对任意仓库、安装目录或独立文件夹中的 Agent Skill 做只读、证据绑定的结构与行为评估 | Ryuu |
| [finish-development-branch](./finish-development-branch/SKILL.md) | 安全完成开发分支；按需审计和回收满足严格安全条件的历史 linked worktree | Ryuu（基于 obra/superpowers 改编） |
| [goal-framer](./goal-framer/SKILL.md) | 将模糊请求整理为包含范围、非目标、完成条件、验证方式和停止条件的目标合约 | Ryuu |
| [grill](./grill/SKILL.md) | 审讯方案并收敛关键决策；默认逐个推进，可小批量处理互不阻塞的低风险决策 | mattpocock/skills |
| [handoff](./handoff/SKILL.md) | 将当前对话压缩为可继续执行的交接材料 | mattpocock/skills |
| [improve-codebase-architecture](./improve-codebase-architecture/SKILL.md) | 从架构和可维护性角度寻找重构机会 | mattpocock/skills |
| [llm-wiki](./llm-wiki/SKILL.md) | 查询、研究、写入和维护独立的 llm-wiki 知识仓库 | Ryuu |
| [memory-maintenance](./memory-maintenance/SKILL.md) | 审计、合并和安全维护已声明的记忆存储，并按需加载 Codex memories adapter | Ryuu |
| [plain-language](./plain-language/SKILL.md) | 帮助目标读者首次读懂重要内容，保留并解释必要术语，避免含义不透明的圈内说法，不把自造表达或内部标签说成正式术语 | Ryuu |
| [premise-audit](./premise-audit/SKILL.md) | 审查问题定义、既有机制与关键前提是否有证据支撑 | Ryuu |
| [preview-file-diffs](./preview-file-diffs/SKILL.md) | 在修改文本文件前预览可审阅 diff，根据反馈修订，并只应用用户明确批准的编辑 | Ryuu |
| [product-partner](./product-partner/SKILL.md) | 以宿主中性的合同设计持续澄清产品价值、业务优先级与边界，维护用户明确接受的版本化 requirement baseline；多宿主行为仍待验证 | Ryuu |
| [research](./research/SKILL.md) | 对主题、问题、主张或决策开展来源可追溯的研究，并明确证据边界和不确定性 | Ryuu（研究协议改编自 llm-wiki） |
| [review-changes](./review-changes/SKILL.md) | 只读审查一个明确候选改动，仅报告本次引入且有证据的重要问题 | Ryuu |
| [review-server-side-change-risk](./review-server-side-change-risk/SKILL.md) | 以精简入口和渐进细则审查服务端入口与状态变更的九维业务、安全、数据、发布与证据风险 | Ryuu |
| [run-in-app-chatgpt-review](./run-in-app-chatgpt-review/SKILL.md) | 在 Codex 内置浏览器中让 ChatGPT 独立审查软件改动，并修复和复审直至通过 | Ryuu |
| [setup-shared-agent-runtimes](./setup-shared-agent-runtimes/SKILL.md) | 初始化共享 Agent 运行时目录及其复用规则 | Ryuu |
| [setup-shared-agent-skills](./setup-shared-agent-skills/SKILL.md) | 将当前 Agent 的用户 skill 迁移到共享目录并设为默认安装位置 | Ryuu |
| [setup-shared-agents-md](./setup-shared-agents-md/SKILL.md) | 为当前 Agent 设置共享的 `AGENTS.md` 指令文件 | Ryuu |
| [sync-local-skills](./sync-local-skills/SKILL.md) | 默认全量同步和审计本地 skills，也可显式选择一个或多个 skill | Ryuu |
| [source-code-comments](./source-code-comments/SKILL.md) | 写、改、审查源码内注释，强调意图、约束、风险和契约 | Ryuu |
| [verification-before-completion](./verification-before-completion/SKILL.md) | 在说工作已完成、已修好或检查已通过前，确认已有证据确实支持这句话 | obra/superpowers |
| [verify-changes](./verify-changes/SKILL.md) | 对一个明确候选改动选择并执行与行为和风险相称的检查，产出候选绑定的证据回执 | Ryuu |
| [zoom-out](./zoom-out/SKILL.md) | 拉高视角理解模块在整体系统中的位置 | mattpocock/skills |

## 致谢

感谢 [mattpocock/skills](https://github.com/mattpocock/skills) 与 [obra/superpowers](https://github.com/obra/superpowers) 的公开分享。这两个项目共同构成了本仓库当前技能体系的主要上游来源。
