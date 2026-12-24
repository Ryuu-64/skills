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

本仓库的改编主要包括：中文翻译、Agent Skills spec 合规 frontmatter、结构整理，以及针对 Codex 工作流的措辞调整。上游来源或借鉴关系见技能列表或相应技能的 `SKILL.md` frontmatter。

## 技能列表

| 技能 | 说明 | 来源 |
|------|------|------|
| [browser-qa](./browser-qa/SKILL.md) | 在隔离真实浏览器中执行有界 Web 场景，并输出逐断言、逐能力的运行证据 | Ryuu |
| [codex-task](./codex-task/SKILL.md) | 创建新的正式 Codex 任务，或安全查找和管理已有任务 | Ryuu |
| [conventional-commits](./conventional-commits/SKILL.md) | 按 Conventional Commits v1.0.0 创建、修改、审查或建议 git commit message | Ryuu |
| [diagnose](./diagnose/SKILL.md) | 以复现、假设、验证为主线的严谨诊断流程 | Ryuu |
| [evaluate-skills](./evaluate-skills/SKILL.md) | 对任意仓库、安装目录或独立文件夹中的 Agent Skill 做只读、证据绑定的结构评估 | Ryuu |
| [explain-foreign-text](./explain-foreign-text/SKILL.md) | 在用户明确要求时解释外语文本的含义、措辞和相关背景 | Ryuu |
| [finish-development-branch](./finish-development-branch/SKILL.md) | 安全完成开发分支；按需审计和回收满足严格安全条件的历史 linked worktree | Ryuu（基于 obra/superpowers 改编） |
| [goal-framer](./goal-framer/SKILL.md) | 将模糊请求整理为包含范围、非目标、完成条件、验证方式和停止条件的目标合约 | Ryuu |
| [grilling](./grilling/SKILL.md) | 按依赖关系分轮追问方案或决策，每轮提出当前可回答的问题与推荐答案 | [mattpocock/skills](https://github.com/mattpocock/skills/tree/fe3b143d813e0d9f0b22531e4e4c5f239745d643/skills/productivity/grilling) |
| [handoff](./handoff/SKILL.md) | 将当前对话压缩为可继续执行的交接材料 | mattpocock/skills |
| [improve-codebase-architecture](./improve-codebase-architecture/SKILL.md) | 从架构和可维护性角度寻找重构机会 | mattpocock/skills |
| [llm-wiki](./llm-wiki/SKILL.md) | 查询、研究、写入和维护独立的 llm-wiki 知识仓库 | Ryuu |
| [observe-and-prove](./observe-and-prove/SKILL.md) | 实机检查页面和屏幕；截图完整、不裁剪；有改前改后图片时，左改前、右改后拼成对比图，用红框标出差异 | Ryuu |
| [plain-language](./plain-language/SKILL.md) | 帮助目标读者首次读懂重要内容，保留并解释必要术语，避免含义不透明的圈内说法，不把自造表达或内部标签说成正式术语 | Ryuu |
| [plan-issue](./plan-issue/SKILL.md) | 创建、起草、修订和组织 Issue，并明确类型、层级和验收条件 | Ryuu |
| [research](./research/SKILL.md) | 对主题、问题、主张或决策开展来源可追溯的研究，并明确证据边界和不确定性 | Ryuu（研究协议改编自 llm-wiki） |
| [review-server-side-change-risk](./review-server-side-change-risk/SKILL.md) | 以精简入口和渐进细则审查服务端入口与状态变更的九维业务、安全、数据、发布与证据风险 | Ryuu |
| [shared-agent-runtimes](./shared-agent-runtimes/SKILL.md) | 查找、验证和复用共享运行时，并按需配置共享目录 | Ryuu |
| [shared-agent-skills](./shared-agent-skills/SKILL.md) | 查找和检查共享 skill 的安装位置，并按需迁移用户 skill | Ryuu |
| [shared-agents-md](./shared-agents-md/SKILL.md) | 查阅、维护共享 `AGENTS.md`，并按需将 Agent 接入共享指令 | Ryuu |
| [shared-unity-worktree](./shared-unity-worktree/SKILL.md) | Record which conversation occupies each worktree in local Unity projects, prefer reusing idle worktrees, and automatically release them when the task is complete | Ryuu |
| [swarm-it](./swarm-it/SKILL.md) | 仅手动触发，为每条任务新建独立、用户可见的正式对话，由各对话创建并执行自己的 Goal | Ryuu |
| [sync-local-skills](./sync-local-skills/SKILL.md) | 默认全量同步和审计本地 skills，也可显式选择一个或多个 skill | Ryuu |
| [unity-editor-profiling](./unity-editor-profiling/SKILL.md) | 分析 Windows 上 Unity Editor 的帧耗时、C# 调用、内存分配、对象保留和卡顿 | Ryuu |

## 致谢

感谢 [mattpocock/skills](https://github.com/mattpocock/skills) 与 [obra/superpowers](https://github.com/obra/superpowers) 的公开分享。这两个项目共同构成了本仓库当前技能体系的主要上游来源。
