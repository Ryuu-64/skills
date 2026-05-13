# Skills
This repository is organized as an Agent Skills root.

Each direct child directory that contains a `SKILL.md` is intended to be discoverable by an agent scanner.

Notes:

- Skill directories live at the repository root, not under category folders.
- Optional skill resources stay inside the skill directory in `references/`, `scripts/`, or `assets/`.
- The `maintain-wiki` skill is repository-specific to `llm-wiki`; the others are general-purpose.
AI Agent Skills 集合。遵循 [Agent Skills 规范](https://agentskills.io/specification)。

## 许可

MIT License。本项目中的技能改编自 [mattpocock/skills](https://github.com/mattpocock/skills)，原作者 Matt Pocock，MIT 许可。

改编内容：中文翻译、Agent Skills spec 合规 frontmatter、部分结构和措辞调整。每个技能的 `SKILL.md` frontmatter 中标注了来源。

## 技能列表

### 元技能（Meta）
| 技能 | 说明 |
|------|------|
| [skill-writing](skills/meta/skill-writing/SKILL.md) | 写技能的核心哲学：delta-only、大小、命名 |
| [write-a-skill](skills/meta/write-a-skill/SKILL.md) | 写技能的操作流程：收集需求 → 起草 → 审查 |

### 生产力（Productivity）
| 技能 | 说明 |
|------|------|
| [grill-me](skills/productivity/grill-me/SKILL.md) | 需求深度审讯，一次一个问题直到对齐 |
| [caveman](skills/productivity/caveman/SKILL.md) | 超压缩通信模式，砍掉 ~75% token |
| [handoff](skills/productivity/handoff/SKILL.md) | 对话压缩为交接文档，新 Agent 可直接接手 |

### 工程（Engineering）
| 技能 | 说明 |
|------|------|
| [grill-with-docs](skills/engineering/grill-with-docs/SKILL.md) | 审讯 + 构建领域术语表 + ADR |
| [zoom-out](skills/engineering/zoom-out/SKILL.md) | 跳出代码细节，给出高层次系统视角 |
| [improve-codebase-architecture](skills/engineering/improve-codebase-architecture/SKILL.md) | 发现深化机会，防止代码变泥球 |
| [tdd](skills/engineering/tdd/SKILL.md) | 红绿重构循环 + 反模式教学 |
| [diagnose](skills/engineering/diagnose/SKILL.md) | 6 阶段严谨调试循环：先建反馈循环 |

### 研究（Research）
| 技能 | 说明 |
|------|------|
| [maintain-wiki](skills/research/maintain-wiki/README.md) | → 入口在 llm-wiki 仓库 `skills/maintain-wiki/SKILL.md` |

## 致谢

核心技能设计来自 [Matt Pocock](https://github.com/mattpocock) 的 [skills](https://github.com/mattpocock/skills) 仓库（71K+ stars）。感谢 Matt 将个人 `.claude` 目录开源为公共资产。
