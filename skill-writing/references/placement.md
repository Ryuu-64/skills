# Instruction and Artifact Placement

本 reference 只回答进入 skill 设计前的归属问题：一条 instruction 或 artifact policy 是否应成为 reusable skill protocol。它不代替项目文档信息架构、仓库治理或平台规范。

## 决策输入

先确认：

1. **Owner**：谁能批准、维护并淘汰这条规则或 artifact？
2. **复用范围**：它跨项目稳定复用，还是只描述一个仓库、团队或当前任务？
3. **生命周期**：它是长期不变量，还是 Goal、进度、授权、checkpoint 或单次证据？
4. **执行方式**：它需要 Agent 在条件触发后判断和执行，还是可以由工具机械强制？
5. **消费者**：是否有 host、平台或 schema 要求固定字段与位置？

如果 owner 冲突或两个位置都想成为可编辑真相来源，停止编码该规则；先选一个 canonical owner。

## 最小归属

- **Skill**：跨项目可复用、按任务意图条件激活、需要 Agent 判断或执行的 task protocol。归属通过后才继续写唯一职责、routing、协议和 eval。
- **`AGENTS.md` / project docs**：仓库特有且长期稳定的不变量、命令、禁止路径与条件导航。`AGENTS.md` 保留短入口；详细合同由项目 owner 的文档承载。
- **Goal / ExecPlan / issue / task contract**：当前 Goal、进度、临时范围、单次授权、验证结果和 checkpoint 时机。这些状态会随执行变化，不进入长期 agent guidance。
- **formatter / linter / CI / hook / platform protection**：可以确定性检查或强制的格式、静态规则与保护边界。Skill 可以要求运行该 gate，但 prose 不等于 enforcement。
- **平台定义位置**：host 或工具消费的 metadata、schema、template 和 interface file。保留平台规定的 path/shape；skill 包的 interface metadata 生成与包装归 `skill-creator`，其他 artifact 归对应 creator 或平台工具。
- **专门知识 owner**：跨项目 reference、研究、组织标准或完整文档位置矩阵若不构成可执行 task protocol，应由独立知识库、治理仓或文档 owner 维护，skill 只按需引用。

同一规则只保留一个 canonical source。Skill 不复制 repository facts、当前 task state、工具配置或平台 metadata 作为第二真相来源。

## Producing skill 的 artifact 声明

当 skill 的正确行为实质依赖产物去向时，产出该 artifact 的 skill 可以声明最小 contract：

- artifact class；
- owner 或接受者；
- lifecycle / promotion event；
- persistence default；
- 具体 destination 由哪个 repository、task 或 platform policy 决定。

例如 review evidence 默认临时，accepted decision 默认持久，但“被生成”本身不能充当“已接受”。只声明影响本 skill 行为的字段；不要把完整文档 placement matrix、目录手册或所有平台规则复制进每个 producing skill。

## 审查结果

输出一个有边界的 placement judgment：

```text
content: <被审查的 instruction 或 artifact policy>
owner: <canonical owner>
destination: <Skill | repository guidance/docs | task system | tooling | platform location | knowledge owner>
reason: <复用范围、生命周期、执行方式或消费者>
next: <若属于 Skill，继续 responsibility/routing/protocol/eval；否则停止 skill 编码>
unknown: <未解决的 owner 或平台冲突>
```

归属到其他系统不授权本 skill 编写或修改那个系统；它只结束当前 skill-placement 判断。
