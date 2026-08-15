# Diagram Types

Mermaid 只用于让结构化关系更容易读清。图表达稳定结构、流程和状态，不替代正文事实。

## 什么时候画图

优先为这些内容画图：

- 多步骤流程、跨模块调用、异步链路。
- 状态机、生命周期、权限状态、任务状态。
- 模块关系、依赖方向、数据流。
- 决策树、分支规则、降级或回退链。

不要为简单列表、单一字段说明、单点结论或临时讨论过程画图。正文或表格已经足够清楚时，不要硬上 Mermaid。

## 图型选择

| 场景 | 图类型 |
|------|--------|
| 架构/层级 | `graph TD` |
| 流程/管线 | `flowchart TD/LR` |
| 决策树 | `flowchart TD` |
| 时间演化 | `flowchart LR` |
| 同步关系 | `flowchart LR` |
| 降级/回退链 | `flowchart TD` |
| 跨参与者调用顺序 | `sequenceDiagram` |
| 状态机/生命周期 | `stateDiagram-v2` |
| 少量领域对象关系 | `classDiagram` |

## 原则

有结构化关系时优先 Mermaid；只是列点或表格时不要硬上图。

## 模板

流程：

```mermaid
flowchart TD
  A["输入/触发"] --> B["核心处理"]
  B --> C{"分支条件"}
  C -->|成功| D["结果"]
  C -->|失败| E["错误处理"]
```

调用顺序：

```mermaid
sequenceDiagram
  participant User
  participant App
  participant API
  User->>App: 操作
  App->>API: 请求
  API-->>App: 响应
  App-->>User: 更新界面
```

状态机：

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Active: publish
  Active --> Archived: archive
  Archived --> [*]
```
