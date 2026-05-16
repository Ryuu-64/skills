# Mermaid Diagrams

项目文档需要让关系一眼可见时，使用 Mermaid。图只表达稳定结构和流程，不替代正文事实。

## 什么时候画图

优先为这些内容画图：

- 多步骤流程、跨模块调用、异步链路。
- 状态机、生命周期、权限状态、任务状态。
- 模块关系、依赖方向、数据流。
- 决策树或分支规则。

不要为简单列表、单一函数说明、临时讨论过程画图。

## 图和文字的关系

- 正文先写稳定事实、边界和限制。
- Mermaid 图放在能减少跳读成本的位置。
- 图后补 2-5 条关键说明，解释图里最容易误读的边。
- 图里的节点名使用项目已有术语。

## 图型选择

- `flowchart TD`：流程、数据流、模块关系。
- `sequenceDiagram`：跨参与者调用顺序。
- `stateDiagram-v2`：状态机和生命周期。
- `classDiagram`：少量领域对象关系；不要把实现类全画进去。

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

## 自检

- 图是否解释了文字不容易扫描的关系？
- 图里的每个节点是否都是项目读者认识的概念？
- 边的方向是否和真实数据流、调用流或状态迁移一致？
- 删除图后正文是否仍然保留关键事实？
