---
name: code-naming
description: "Use only when the user explicitly invokes `$code-naming` or explicitly asks to use the code-naming skill. Produces intention-revealing code identifier naming decisions that fit local language and project conventions. Do not activate for ordinary implementation, refactoring, review, or incidental identifier creation."
compatibility: "Requires code context for project-convention matching; can work from snippets when full codebase access is unavailable"
metadata:
  version: "1.2.0"
  author: "Ryuu"
  source: "Original by Ryuu; informed by Clean Code naming principles, Code Complete naming guidance, Google style guides, PEP 8, and Microsoft C# identifier guidelines"
  tags: "naming, identifiers, readability, code-quality, refactoring"
---

# Code Naming

为代码标识符选择、提出或审查名字。目标不是“好听”，而是让新读者从调用点、声明点和邻近上下文中准确理解职责、范围、抽象层级和副作用。

唯一职责：做命名判断。若用户还要求把名字应用到代码库，本 skill 负责选定名字；实际编辑、引用更新和验证沿用语言工具链与普通代码修改流程，不能把命名建议当成重命名已经完成。

## 激活边界

- 仅当用户显式调用 `$code-naming`，或明确要求使用 code-naming skill 时激活。
- 普通实现、重构、审查或改名请求，即使过程中需要创建或选择标识符，也不构成激活条件。
- 激活后只约束命名判断，不替用户决定数据模型、架构边界、业务规则或某个值（如 `None`）是否可用。

## 最小流程

1. 识别标识符种类：class / interface / method / function / variable / parameter / field / boolean / collection / enum / event / test。
2. 有代码库时，读取声明、调用点、同类符号和相关测试，优先继承项目已有命名风格、领域词和测试命名模式；只有片段时，明确仍缺少的上下文或所用假设。
3. 判断语义核心：这个名字要表达对象是什么、动作做什么、返回什么、状态条件是什么，还是事件已经发生了什么；函数还要判断缺失语义、I/O、缓存、错误和可见副作用。
4. 按语言和项目惯例选择 casing，不把 casing 当成主要问题。
5. 语义和项目惯例已经足够明确时，直接给一个推荐名；只有存在真实语义分歧时才给 2-5 个候选，并说明每个候选对应的不同假设或取舍。
6. 推荐一个默认名，并说明它比原名或其他必要候选更准确的原因。
7. 如果命名困难，先区分是上下文不足还是代码职责混杂；不要用更长的名字掩盖不清晰的抽象。

用户输入已经说明缓存回填、持久化、发送消息等副作用时，推荐理由必须明确交代该副作用应体现在名字里，还是作为被有意隐藏的实现细节；不能在分析中悄悄丢掉它。

## 命名判断

- 名字应暴露意图，不暴露偶然实现。避免把 `List`, `Map`, `Impl`, `Data`, `Info`, `Helper`, `Util`, `Manager`, `Processor` 当作默认答案。
- 名字的具体度匹配作用域。短局部变量可以短；公共 API、跨模块类型、持久化字段必须更明确。
- 避免项目外读者看不懂的缩写。保留领域内广泛稳定的缩写，如 `id`, `url`, `http`, `api`, `dto`，并按项目大小写惯例处理。
- 不重复上下文。`UserRepository.findUserById` 通常可简化为 `findById`，但脱离上下文的工具函数需要更完整。
- 不把类型系统已经表达的信息塞进名字，除非该项目或语言生态明确这么做。
- 布尔名读起来应像判断条件：`isReady`, `hasChildren`, `canRetry`, `shouldSync`, `allowsGuests`, `needsRefresh`。
- 集合名表达元素或索引方式：`users`, `pendingJobs`, `userById`, `ordersByCustomerId`。
- 事件名表达已经发生的事实：`OrderPlaced`, `PaymentFailed`, `UserSignedIn`。
- 异常名表达失败类别，并遵循语言习惯，例如 Python / Java / C# 中常见的 `...Error` 或 `...Exception`。
- 测试名优先服务诊断。沿用项目现有风格；没有惯例时，用 `subject_condition_expectedResult` 或等价结构。

## 词性协议

- 类、接口、类型：名词或名词短语，表达领域角色或能力边界。
- 方法、函数、命令：动词或动宾短语，表达动作和可见副作用。
- 查询函数：先继承项目对 `get`, `find`, `load`, `fetch`, `resolve`, `calculate`, `derive`, `parse`, `format` 等词的既有语义。项目没有惯例时，根据是否允许缺失、是否发生 I/O、是否从缓存或多来源取得结果、是否计算或解析来选择，并在推荐前明确写出“假设：本项目将 `<verb>` 用于 `<semantics>`”；不要把 `get` 等同缓存、`load` 等同数据库之类的项目内选择说成通用规则。
- 转换函数：用 `toX`, `fromX`, `asX`, `mapX`, `normalizeX`, `serializeX`, `deserializeX`，按项目惯例选择。
- 验证函数：返回布尔时用 `isValidX` / `canX`；抛错或收集错误时用 `validateX`。
- 工厂函数：用 `create`, `build`, `new`, `make` 中项目已有的一个，不混用近义词。

## 应用重命名

用户同时要求修改代码库时，本 skill 只约束命名决策，执行仍遵循正常代码修改流程：

1. 找到符号声明、全部可确认的调用点或引用，以及相关测试。
2. 使用语言工具链或语义化重命名能力更新声明和引用，避免无边界的文本替换。
3. 只有实际找到并修改目标符号、检查 diff，并运行相关测试、类型检查、构建或等价验证后，才能声称重命名完成。
4. 工作区为空、代码库不可用或找不到目标声明时，状态是 blocked / 未应用；不能写成“无需修改，因此完成”。

## 输出格式

命名单个符号时：

```text
推荐：<name>

理由：<为什么推荐这个名字>
注意：<原名误导点、上下文缺口或所用假设，可省略>

候选（仅在存在真实语义分歧时）：
- <name>：<适用语义>
- <name>：<适用语义>
```

批量改名时：

```text
| 原名 | 推荐名 | 理由 |
|------|--------|------|
| ...  | ...    | ...  |
```

批量结果默认每个符号只给一个推荐名；只有个别符号存在真实语义分歧时，才在表后补充该符号的候选和待确认条件。

## 质量门槛

提交建议前检查：

```text
[ ] 符合当前语言和项目 casing
[ ] 从调用点读起来自然
[ ] 没有模糊缩写
[ ] 没有重复外层上下文
[ ] 没有用宽泛后缀逃避语义判断
[ ] 名字长度与作用域和 API 稳定性匹配
[ ] 输入中已知的副作用已在理由中明确处理
[ ] 已区分上下文不足与职责混杂
[ ] 若用户要求实际改名，没有把命名建议冒充为已完成的代码修改
```
