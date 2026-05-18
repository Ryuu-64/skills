---
name: code-naming
description: "Use when naming, renaming, or reviewing code identifiers such as classes, methods, functions, variables, parameters, fields, interfaces, tests, events, and enum values. Produces intention-revealing names that fit local language and project conventions. Prefer this over architecture or refactoring skills when the main problem is symbol naming rather than module shape or behavior design."
compatibility: "Requires code context for project-convention matching; can work from snippets when full codebase access is unavailable"
metadata:
  version: "1.0.0"
  author: "Ryuu"
  source: "Original by Ryuu; informed by Clean Code naming principles, Code Complete naming guidance, Google style guides, PEP 8, and Microsoft C# identifier guidelines"
  tags: "naming, identifiers, readability, code-quality, refactoring"
---

# Code Naming

给代码标识符命名或改名。目标不是“好听”，而是让新读者从调用点、声明点和邻近上下文中准确理解职责、范围、抽象层级和副作用。

## 最小流程

1. 识别标识符种类：class / interface / method / function / variable / parameter / field / boolean / collection / enum / event / test。
2. 读取邻近代码，优先继承项目已有命名风格、领域词和测试命名模式。
3. 判断语义核心：这个名字要表达对象是什么、动作做什么、返回什么、状态条件是什么，还是事件已经发生了什么。
4. 按语言和项目惯例选择 casing，不把 casing 当成主要问题。
5. 给出 3-7 个候选名；每个候选说明适用语义或取舍。
6. 推荐一个默认名，并说明它比原名或其他候选更准确的原因。
7. 如果命名困难，先指出代码职责可能混杂；不要用更长的名字掩盖不清晰的抽象。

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
- 查询函数：用 `get`, `find`, `load`, `fetch`, `resolve`, `calculate`, `derive`, `parse`, `format` 等区分语义。
- 转换函数：用 `toX`, `fromX`, `asX`, `mapX`, `normalizeX`, `serializeX`, `deserializeX`，按项目惯例选择。
- 验证函数：返回布尔时用 `isValidX` / `canX`；抛错或收集错误时用 `validateX`。
- 工厂函数：用 `create`, `build`, `new`, `make` 中项目已有的一个，不混用近义词。

## 输出格式

命名单个符号时：

```text
推荐：<name>

候选：
- <name>：<适用语义>
- <name>：<适用语义>

理由：<为什么推荐这个名字>
注意：<原名误导点或需要确认的上下文，可省略>
```

批量改名时：

```text
| 原名 | 推荐名 | 理由 |
|------|--------|------|
| ...  | ...    | ...  |
```

## 质量门槛

提交建议前检查：

```text
[ ] 符合当前语言和项目 casing
[ ] 从调用点读起来自然
[ ] 没有模糊缩写
[ ] 没有重复外层上下文
[ ] 没有用宽泛后缀逃避语义判断
[ ] 名字长度与作用域和 API 稳定性匹配
[ ] 如果名字很难取，已指出职责或抽象问题
```

## Related

- `references/validation.md`
