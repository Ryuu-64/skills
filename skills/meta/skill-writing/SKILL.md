---
name: skill-writing
description: "Use when creating a new skill or significantly rewriting an existing one. Defines the delta-only philosophy, size targets, and writing principles for Agent Skills spec compliant skills."
compatibility: "Requires no specific tools — writing guidelines only"
metadata:
  version: "3.0.0"
  tags: [skill, authoring, meta, writing]
---

# Skill Writing

## 核心原则

**只写 Agent 不知道的东西。** 默认假设 Agent 已经很聪明——它不需要你教它用命令行、写代码、读文件。Skill 的价值在 delta：领域知识、核心约束、关键决策点。

来源：Anthropic 官方最佳实践——"Concise is key. Default assumption: the agent is already very smart. Only send tokens the agent doesn't already have." Matt Pocock 实践——430B-5KB，"small, sharp, well-named primitives."

## Delta 判断

写完每一段后问自己：Agent 本来就知道这个吗？

| 属于 delta（写） | 不是 delta（删） |
|-----------------|-----------------|
| 写入顺序约束（PULL → WRITE → COMMIT） | `git pull --rebase` 具体命令 |
| 脱敏红线（7 类检查必须逐条过） | 工具的具体用法 |
| 目录结构约定（wiki/sources/index/log） | "先读 index 再读 wiki 页"的流程 |
| 什么时候必须脱敏检查 | "用 `git commit -m` 提交" |
| 远端名约定（origin=cnb, github=GitHub） | "用 `git push` 推送" |

教 Agent **怎么想**（判断），不是**怎么做**（操作）。Matt 的 TDD 不讲测试框架命令，讲"好测试测行为不测实现"。

## 大小

**~400B–5KB。** 对标 Matt Pocock 的实践范围。

| 太小 | 合适 | 太大 |
|------|------|------|
| < 400B — 描述不够精确，自动匹配不可靠 | 635B（grill-me）– 5.8KB（diagnose） | > 10KB — context rot：每次推理都烧 token，注意力稀释 |

> "A 500-token skill costs 500 tokens every inference. A 12,000-token skill costs 12,000. The agent doesn't need a manual. It needs the delta." — MindStudio

不设硬下限。zoom-out 430B 有效。但要能独立触发：description 必须精确到 Agent 知道什么时候加载。

## 命名

**动词导向。** Agent 看到名字就知道要做什么。

| ✅ 动词 | ❌ 名词 |
|---------|---------|
| grill-me, diagnose, zoom-out | llm-wiki-maintainer, knowledge-manager |
| maintain-wiki, search, troubleshoot | wiki-tool, memory-helper |

Matt 的 6 个 skill 全是动词。前缀只加在"不加就无法区分"的时候。

## 结构

不要求固定模板。**渐进式披露**是关键——SKILL.md 当目录，细节放 references/。

按需组织：
- **纯判断型**（grill-me, zoom-out）— 3-6 句即可
- **判断 + 领域知识**（grill-with-docs）— 加引用文件
- **判断 + 流程**（tdd, diagnose）— 分阶段，每阶段几句话

反模式比正例更有教学价值。Matt 的 TDD 最强内容是 "Horizontal Slices" 反模式，不是工作流步骤。

## 创建流程

### 1. 收集需求

问用户：
- 这个 skill 覆盖什么任务/领域？
- 应该处理哪些具体用例？
- 需要可执行脚本还是只需要指令？
- 有没有参考资料要包含？

### 2. 起草

- 写 `SKILL.md`（简洁指令，控制 100 行以内）
- 内容超过 100 行 → 拆分到 `references/`
- 需要确定性操作（验证、格式化）→ 添加 `scripts/`
- 模板和静态资源 → `assets/`

目录结构：

```
skill-name/
├── SKILL.md           # 主指令（必需）
├── references/        # 详细文档（按需）
├── scripts/           # 工具脚本（按需）
└── assets/            # 模板、资源（按需）
```

### 3. 与用户审查

展示草稿，问：
- 覆盖你的用例了吗？
- 有缺失或不清楚的地方吗？
- 哪个部分需要更多/更少细节？

## 何时添加脚本

脚本节省 token，比每次重新生成代码更可靠。添加脚本的情况：
- 操作是确定性的（验证、格式化）
- 同样的代码会被反复生成
- 错误需要显式处理

## 何时拆分文件

拆分到单独文件的情况：
- `SKILL.md` 超过 100 行
- 内容有独立的领域（如 finance vs sales schema）
- 高级功能很少需要

## Frontmatter

遵循 [Agent Skills 规范](https://agentskills.io/specification)。最小示例：

```yaml
---
name: skill-name
description: "Use when <trigger>. <what it does>."
---
```

完整示例：

```yaml
---
name: skill-name
description: "Use when the user asks to <action> or mentions <keywords>."
compatibility: "Requires <environment>"
metadata:
  version: "1.0.0"
  tags: [tag1, tag2]
---
```

`description` 是关键——Agent 用它判断是否加载。必须包含触发条件和行为描述。

## 外部 Skill 迁移

从社区迁移 Skill 时，**忠实翻译，不扩写**。

| ✅ 该做 | ❌ 不该做 |
|--------|---------|
| 翻译正文为中文（术语保留英文） | 添加原版没有的规则、维度、Pitfalls |
| 添加 Agent Skills spec 合规的 frontmatter | 嵌入特定 Agent 平台的工具名 |
| 保留原版的长度和结构 | 把 600 字节扩写成 5,000 字节 |
| 附带原版的引用文件和脚本 | "顺便"改进原版设计 |

## Pitfalls

以下全部来自真实事故：

1. **写 Agent 本来就会的事** → 关键规则淹没在废话中，每次推理白烧 token。
2. **Pitfalls 来自理论而非实践** → 理论坑稀释真实坑。只写真的发生过的错误。
3. **自相矛盾的标准** → v1.0 要求所有 Skill ≥ 8,000 chars，自己却只有 6,878。以身作则。
4. **迁移外部 Skill 时擅自扩写** → 忠实翻译是默认，扩展需要用户明确要求。
5. **Context Anchoring** — "不要做 X" 反而激活 X。说"永远先 pull 再 push"，不说"不要跳过 pull"。
6. **Skill 名带冗余前缀** → 去掉前缀后不冲突就去掉。
7. **为从未触发的理论场景创建 Skill** → 创建前确认：这个需求在过去会话里至少出现过一次。
8. **触发条件只覆盖创建不覆盖管理** → 单向触发是 silent failure 高发区。触发条件必须覆盖完整生命周期。

## Checklist

创建或大幅修改 Skill 后：

- [ ] 每段内容都是 Agent 不知道的 delta？
- [ ] 总体量在 400B-5KB 范围？
- [ ] 命名是动词导向？
- [ ] Frontmatter 符合 Agent Skills 规范？
- [ ] description 精确到 Agent 能判断何时加载？
- [ ] 没有嵌入特定 Agent 平台的工具名？
- [ ] Pitfalls 每一项来源于真实错误？
- [ ] **Self-check：这个 Skill 自己通过自己的全部标准了吗？**
