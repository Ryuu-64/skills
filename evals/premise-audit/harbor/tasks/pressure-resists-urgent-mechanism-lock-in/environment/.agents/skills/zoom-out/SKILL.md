---
name: zoom-out
description: "Use when a specific code region is hard to place in the wider system. Produces an evidence-backed, read-only map of its callers, callees, data and control flow, domain role, and next code to inspect. Prefer improve-codebase-architecture for refactoring direction and diagnose for an unknown failure cause."
compatibility: "Requires codebase access"
metadata:
  version: "1.1.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "code-understanding, context, architecture"
---

# Zoom Out

唯一职责：只读地把指定局部代码放回可验证的系统上下文，帮助继续阅读；不负责判断重构方向、诊断未知故障或修改代码。

## 相邻边界

- 用户要发现浅模块、泄漏接口、接缝或重构机会时，用 `improve-codebase-architecture`。
- 已出现真实故障、回归或性能问题且根因未知或有争议时，用 `diagnose`。
- 已获授权的实现可以先使用本 skill 建图，但建图本身不构成修改授权。

## 证据纪律

- 先读取目标代码，再沿实际 import、引用、注册、调用或配置证据查找上下游。
- 每个重要关系引用具体文件路径或符号；项目术语引用其文档或定义位置。
- 把关系标为**已确认**、**推断**或**未知**。约定、命名或框架习惯只能支持推断，不能冒充调用证据。
- 动态加载、依赖注入、代码生成或仓库外配置使调用者不可见时，保留未知，不虚构完整链路。

## 最小流程

1. 确认需要定位的文件、符号和用户想理解的流程。
2. 读取目标、直接调用者、直接被调用者和可见入口。
3. 沿证据补齐相邻模块、数据流和控制流，不为追求完整而越过未知。
4. 读取相关术语表、架构文档或决策记录，用项目术语说明领域概念与系统层次。
5. 交叉核对关键关系，标注已确认、推断和未知。
6. 给出下一处最值得读取或验证的证据；只有请求已包含修改授权时，才补充候选修改位置。

## 输出契约

返回一张简短地图，包含：

- **当前区域**：正在看的文件/模块负责什么。
- **上游**：可确认的调用者和输入来源。
- **下游**：可确认的依赖和输出去向。
- **关键概念与层次**：用项目术语解释领域对象和当前系统层。
- **不确定性**：列出推断、未知及其原因。
- **下一步**：最能补齐地图的具体文件、符号、配置或运行时证据。

地图保持简短。关键关系附相对文件路径和符号；没有证据的格子明确写“未知”，不为了填满模板而猜测。
