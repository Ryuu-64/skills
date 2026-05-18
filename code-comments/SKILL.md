---
name: code-comments
description: "Use when writing, rewriting, reviewing, or removing source-code comments, including inline comments, block comments, doc comments, TODO notes, and review suggestions about comment quality. Produces comments that explain intent, invariants, constraints, tradeoffs, or surprising behavior. Prefer this over documentation or naming skills when the main problem is comment content inside code rather than external docs or identifier names."
compatibility: "Requires code context; can work from snippets when full codebase access is unavailable"
metadata:
  version: "1.0.0"
  author: "Ryuu"
  source: "Original by Ryuu; informed by Code Complete, Clean Code, Google style guides, Javadoc/docstring conventions, and practical code review guidance"
  tags: "comments, documentation, readability, code-quality, review"
---

# Code Comments

写、改、审查源码内注释。目标是补足代码无法直接表达的意图、约束和风险，而不是把代码逐行翻译成自然语言。

## 最小流程

1. 先读注释旁边的代码、调用点和测试，判断读者真正缺少什么上下文。
2. 决定是否应该写注释。若更好的命名、拆函数或类型表达能解决问题，优先指出代码表达问题。
3. 选择注释类型：inline / block / doc comment / TODO / warning / generated-code note。
4. 写注释时说明原因、约束、非显然行为、边界条件、外部依赖或历史取舍。
5. 删除或改写过时、重复、解释显然代码、和实现不一致的注释。
6. 如果修改代码行为，同步更新受影响注释；不要留下“看似权威但已经错了”的说明。

## 应该写的注释

- 解释为什么这样做，而不是只说代码正在做什么。
- 记录不变量、前置条件、后置条件、并发假设、生命周期约束和安全边界。
- 解释反直觉实现：性能、兼容性、协议、数据迁移、外部系统缺陷、历史约束。
- 标明调用者必须知道但类型系统无法表达的契约。
- 对公共 API、框架入口、复杂算法、格式解析、状态机、锁和资源管理写可维护说明。
- 对 TODO 写清楚触发条件、阻塞原因或退出标准；能关联 issue 时按项目习惯关联。

## 不该写成注释的内容

- 不复述显然代码，例如 `i++` 旁边写“increment i”。
- 不用注释替代坏名字。先考虑 `code-naming` 或局部重构。
- 不写与代码同步成本很高但价值很低的流程叙述。
- 不保留过时注释。发现注释和代码冲突时，默认代码更接近事实，注释需要验证后更新。
- 不把外部文档搬进源码；源码里只放稳定契约和必要入口，细节留给项目文档。

## 注释类型协议

- Inline comment：只用于局部、紧邻代码的非显然原因或风险。
- Block comment：用于复杂分支、算法步骤、状态转换或一组语句共同依赖的约束。
- Doc comment：说明公共符号的职责、参数契约、返回语义、异常、边界和示例；不要复制签名。
- TODO：说明未完成事项和何时处理。格式跟随项目惯例，如 `TODO(owner): reason` 或 `TODO(#123): reason`。
- Warning comment：用 `NOTE`, `WARNING`, `IMPORTANT` 等项目已有标记；没有惯例时少用，且只用于真实维护风险。

## 写作风格

- 短句、现在时、主动语态。
- 注释贴近被解释的代码；远距离注释容易腐烂。
- 用项目领域词，不引入只在注释里出现的新术语。
- 公共 API 注释面向调用者；内部注释面向维护者。
- 注释应该能经受一次实现重排。若注释依赖每一行代码的当前形状，通常太脆。

## 输出格式

写单条注释时：

```text
建议注释：
<comment>

放置位置：<file / symbol / code region>
理由：<该注释补足的上下文>
```

审查现有注释时：

```text
| 位置 | 判断 | 建议 |
|------|------|------|
| ...  | keep / rewrite / delete / move | ... |
```

## 质量门槛

提交建议前检查：

```text
[ ] 注释解释了代码本身不容易表达的信息
[ ] 没有复述显然实现
[ ] 没有替代本应改进的命名或结构
[ ] 与当前代码和测试一致
[ ] 放置位置接近被解释代码
[ ] 对公共 API 的注释面向调用者
[ ] TODO / WARNING 有明确原因或退出条件
```

## Related

- `references/validation.md`
