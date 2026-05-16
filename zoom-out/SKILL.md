---
name: zoom-out
description: "Use when you're unfamiliar with a section of code or need to understand how it fits into the bigger picture. Tell the agent to zoom out and give broader context or a higher-level perspective."
compatibility: "Requires codebase access"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "code-understanding, context, architecture"
---

# Zoom Out

当局部代码看不清时，先往上一层建立地图，再回到具体实现。

## 最小流程

1. 定位当前代码所在模块、入口和主要调用者。
2. 找出相邻模块、数据流和控制流。
3. 用项目领域术语描述这块代码负责的概念。
4. 说明当前文件位于整体流程的哪一层。
5. 给出下一步最值得阅读或修改的位置。

## 输出契约

返回一张简短地图，包含：

- **当前区域**：正在看的文件/模块负责什么。
- **上游**：谁调用它，输入从哪里来。
- **下游**：它调用谁，输出流向哪里。
- **关键概念**：用项目术语解释相关领域对象。
- **下一步**：继续理解或修改时应看哪里。

如果项目已有术语表、架构文档或决策记录，优先使用那些词汇，不重新发明命名。
