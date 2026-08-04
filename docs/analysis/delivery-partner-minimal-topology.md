# Delivery Partner 最小拓扑

## 当前对外拓扑

仓库对用户只暴露两个长期伙伴：

```mermaid
flowchart TD
    P["Product Partner<br/>确定做什么、优先级和范围"] -->|"确认后的需求"| D["Delivery Partner<br/>负责把事情交付完成"]

    Q["明确的工作目录"] --> D
    G["已经接受的上游目标<br/>包括现有 Codex Goal"] --> D

    D --> S["复杂交付才建本机 Run 状态<br/>一组 Markdown 文件"]
    D --> U{"是否有阻塞执行的未知事实"}
    U -->|"有"| E["一个或多个只读 Researcher<br/>返回来源和未知项"]
    U -->|"没有"| T{"选择执行方式"}
    E --> T

    T --> T1["当前对话直接执行"]
    T --> T2["一个 Writer"]
    T --> T3["多个边界互不冲突的 Writer"]

    T1 --> R["按风险为零个或多个独立 Reviewer"]
    T2 --> R
    T3 --> R

    R --> V["验证与完成判断"]
    V -->|"产品问题或范围变化"| P
```

- `product-partner` 决定产品目标、业务优先级、接受范围和需求修订。
- `delivery-partner` 在已接受范围内负责实现、审查、验证和完成。
- 工作目录只是 Delivery Partner 的一种输入，不是第三个 Skill。
- Researcher、Writer 和 Reviewer 是一次交付中的临时角色，不是新的
  长期伙伴。
- 当前对话可以担任 Writer；只有明确的 Writer policy 和 ownership
  允许时才能修改候选。
- 状态只服务一台电脑上的一个本地 coordinator，不包含多机器共识。

## 重写前的实现为什么不算最小

最小重写前的 `delivery-partner` 已经接近一个通用工作流引擎：

- 主 `SKILL.md` 约 210 行，十个直接 reference 合计约 2100 行；
- `delivery_state.py` 约 3000 行并暴露 21 个状态子命令；
- 四个 Python 模块分别承担队列、状态、编排和有界执行；
- 状态同时建模 work、attempt、claim、lease、effect、permit、cycle、
  usage、decision、reconciliation 和 completion gap；
- 行为 suite 把大量尚未经过真实使用的场景都设成 critical。

这些机制不一定错误，但它们早于真实使用反馈，增加了 Agent 加载、
调用、恢复和验证的成本。本节保留为做减法的设计依据，不描述重写后
的安装面。

## 当前最小实现

第一版只保留能够解决最初问题的闭环。Researcher、Writer 和 Reviewer
都可以有多个，但数量必须由未知问题、实际工作边界和审查要求决定，
不能为了“更强”默认扩张：

```mermaid
flowchart TD
    I["已确认需求／明确工作文件／已接受目标"] --> C["Delivery Partner<br/>当前对话负责协调"]
    C --> M["按工作类型和风险<br/>选择模型配置"]
    M --> RS["可选 Researcher A…N<br/>只读查证"]
    RS --> E["已接受的来源、结论和未知项"]
    E --> W1
    E --> W2
    E --> WN
    M --> W1["Writer A<br/>也可以是当前对话"]
    M --> W2["Writer B"]
    M --> WN["Writer N"]
    W1 --> H["集成后的候选身份<br/>commit SHA 或文件摘要"]
    W2 --> H
    WN --> H
    H --> R1["Reviewer A<br/>只读"]
    H --> R2["Reviewer B<br/>只读"]
    R1 --> G{"所需审查是否全部通过"}
    R2 --> G
    G -->|"通过"| X["验证并完成"]
    G -->|"不通过"| C
    X -->|"范围或产品问题"| P["Product Partner"]
```

### 必须保留

1. 三种入口：Product handoff、一个明确工作文件或目录、已接受目标。
2. Product 与 Delivery 的职责边界。
3. 一个 coordinator；在任何会产生候选的执行前，先记录宿主无关的
   执行拓扑：`direct`、`single-writer` 或 `multi-writer`，以及选择依据、
   角色分工、并行边界和不分派角色的理由。该记录不是自动扩容机制；它
   只让直接执行和分派执行同样可审计。
4. 存在阻塞未知时分配一个或多个有界、只读 Researcher；按真实独立工作
   边界分配一个或多个 Writer；按风险和审查要求分配一个或多个只读
   Reviewer。
5. `Writer policy` 不是 coordinator 可自行放宽的开关。`direct-eligible`
   必须有接受的交接、用户授权或持久项目规则作为来源；来源缺失时使用
   `explicit-transfer-only`，或停止请求授权。Coordinator 只有在这项来源
   已记录时才能同时担任 Writer。
6. Researcher 只返回带来源的事实和仍未知项，不修改候选或 Delivery
   状态；需要产出正式交付物时应改用 Writer。
7. Coordinator 可担任 Writer，但 Writer ownership 必须明确；“继续”
   “确认”“修复”不能暗中转移角色。
8. 每个 work item 同一时间只能有一个 Writer。多个 Writer 只能处理
   scope 或 allowed paths 明确且互不重叠的 work item；集成工作本身也
   必须归属于一个明确 Writer。
9. 每个 Reviewer 必须绑定同一个精确候选身份并保持只读；候选变化后
   该候选的全部旧审查失效。需要几位 Reviewer 由 run 的 review
   requirement 明确给出，不写死为一位。
10. 委托、多 Writer、跨 session 恢复或显式审计时使用一个本机持久
    Run 状态源；低风险单 session direct 路径不建状态。
11. 完成必须有集成后的候选、验证证据，并满足当前候选明确要求的全部
   Reviewer 通过记录。
12. 工作目录位置由用户、项目配置或授权自动化明确提供，不写死路径。
13. Delivery Partner 根据 research/work item、角色和风险自适应选择模型配置；
    用户明确指定时优先服从用户，宿主不支持时保持 `unknown` 或降级，
    不能假装请求的配置已经生效。
14. 目标分支前进时保留已接受 contributor candidate C；在精确最新目标 T
    上创建派生集成候选 I，并把验证、fresh review 和发布目标断言绑定到 I。
    无关 drift 可机械重放，依赖变化、冲突或手工适配进入 semantic
    integration；只有边界内无法保持已接受行为时才 rework。高风险增加 I 的
    验证和审查强度，不因为 base drift 自动要求从零重写 C。

### Core 与宿主 adapter 的边界

交付 core 的 Delivery Run 是本地的、可恢复的执行合同；需要持久状态时，
`RUN.md` 及其 research、work、review 和 completion 记录是本次 run 的完成
依据。Researcher、Writer、
Reviewer、`direct`/`single-writer`/`multi-writer` 拓扑和 Writer 授权都属于
这个通用 core，不能依赖某一种任务、agent 或模型工具。

宿主 adapter 只负责把抽象角色映射为本机机制。例如，Codex adapter 可以把
角色映射为当前任务、subagent 或既有任务。现有 Codex Goal 只是一种上游
entry/objective；Delivery Partner 不因激活、委托、恢复或 rebuild 创建、替换、
暂停、恢复或清除它。没有 Codex Goal 的宿主仍必须能完整执行 Delivery core。

因此，core 不出现 Codex 工具名、task ID 或 host-specific Goal 格式，只声明
不管理宿主 Goal 生命周期；adapter 也不得借“平台支持”绕过 core 的 scope、
ownership、review 或 evidence 门。

### 第一版暂不需要

- 通用 claims 图、自动 wave 规划和自适应扩缩容；第一版只允许
  coordinator 显式建立边界互不重叠的 work items；
- coordinator lease、fencing epoch 和一次性 dispatch permit；
- token、cost、request 等精细预算控制；
- effect intent/ack 的通用副作用事务框架；
- decision、cycle、completion-gap 的完整状态机；
- bootstrap、raw checkpoint 和复杂恢复协议；
- 自动训练、成本预测或跨宿主优化的重型模型调度器；
- 通用 tool capability prefetch；
- 数据库或 snapshot 迁移；
- 多机器协调。

如果后续真实故障证明其中某项必要，再用失败案例把它加回来。

## 最小状态模型

状态不用数据库、JSON 或专用程序。只有委托、多 Writer、跨 session 恢复或
显式审计才创建；每个持久 Delivery Run 使用一个明确的目录：

```text
<delivery-state-root>/
├── RUN.md
├── research/
│   ├── RES-001.md
│   └── RES-002.md
├── work/
│   ├── W-001.md
│   └── W-002.md
├── reviews/
│   └── W-002/
│       └── git-<完整提交身份>/
│           ├── R-001.md
│           └── R-002.md
└── COMPLETE.md
```

- `RUN.md`：run identity、上游 entry/objective locator、coordinator、Writer
  policy 及其授权来源、执行拓扑及其依据、审查数量和停止条件。现有宿主
  Goal handle 只能作为 upstream entry locator，不能由 Delivery 管理生命周期。
  Reintegration policy 使用 `rebuild-required`、`mechanical-only` 或推荐的
  `adaptive`；legacy `evidence-gated` 只按 `mechanical-only` 读取。
- `research/RES-NNN.md`：一个 Researcher 的一个有界问题，包含来源、
  结论、仍未知项、宿主 handle 和请求/实际模型。多个文件自然表示多个
  Researcher。
- `work/W-NNN.md`：一个 Writer 的一个有界工作，包含分工、宿主 handle、
  请求/实际模型、候选和证据。多个文件自然表示多个 Writer。
- `reviews/.../R-NNN.md`：一个只读 Reviewer 对一个不可变候选的决定。
  候选一变就使用新目录，旧审查自然不能复用。
- `COMPLETE.md`：最后才写，绑定最终候选、所有已接受工作、审查和验证。

coordinator 是这个目录的唯一写入者。Researcher、Writer 和 Reviewer
只返回交接结果；coordinator 核对后把结果写入对应文件。宿主只需要能
精确读写文件和计算 SHA-256，不需要安装 Python、数据库、shell
wrapper 或平台专用命令。

## 最小自适应模型选择

核心只判断模型档位，不硬编码某个平台的模型名称：

| 档位 | 适用工作 |
| --- | --- |
| `fast` | 小型、低风险、容易用确定性测试验证的工作 |
| `research` | 有界资料查证，明确记录来源和仍未知项 |
| `default` | 普通实现、文档和常规修复 |
| `deep` | 架构、疑难诊断、跨模块集成或高不确定性工作 |
| `review` | 独立审查、安全边界和高风险完成判断 |

选择顺序保持简单：

1. 用户明确指定的模型配置；
2. run 或项目配置中的角色默认值；
3. 根据工作复杂度、风险和失败历史选择档位；
4. 宿主 adapter 把档位映射为当前平台实际可用的模型与 reasoning
   配置；
5. 记录 requested 与 effective 配置；宿主无法证明 effective 时记为
   `unknown`。

多个 Researcher、Writer 和 Reviewer 可以使用不同档位。普通工作优先
`default`，资料查证使用 `research`，明确的低风险小任务才能降到
`fast`；只有复杂度、风险或失败证据需要时才升到 `deep`。Reviewer 的
默认档位可独立于其他角色，但不在通用 core 中写死具体模型名称。

## 最小化边界

这不是行为等价重构。删除 lease、permit、并行 claims、预算和复杂恢复
会缩小第一版能力，因此实施前要接受以下限制：

- 同一个 work item 一次只允许一个 Writer；多个 Writer 只能在
  coordinator 已经证明边界互不重叠时并行；
- 不做自动并行 wave、动态 claims 仲裁或自动增加
  Researcher/Writer/Reviewer；
- 多 Writer 的产物必须先形成一个明确的集成候选，Reviewer 只审这个
  精确候选；
- 模型选择只做到规则驱动的档位选择和 requested/effective 记账，
  不做自动成本优化、在线学习或跨宿主模型排名；
- 不提供无人值守的永久 daemon；
- 不承诺崩溃点上外部派工绝对 exactly-once；派工结果未知时停止，不
  猜测、不自动重派；
- 文件格式本身不绑定 macOS、Windows 或某种 shell，但 Windows 支持
  仍必须在 Windows 上实际验证，不能把设计意图当成运行证据；
- 现有 full behavior baseline 处于 blocked，不能把文档分析写成
  已验证结果。
