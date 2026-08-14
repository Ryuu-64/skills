---
name: source-code-comments
description: "Use only when the requested outcome concerns comments embedded in source files: writing, rewriting, reviewing, applying, or removing ordinary comments, doc comments attached to code symbols, TODOs, suppressions, directives, or generated and license markers. Produces context-appropriate comment judgments or verified comment-only edits while preserving machine and compliance semantics."
compatibility: "Requires code context; repository edits also require local conventions and relevant toolchain access, while suggestions can work from snippets"
metadata:
  version: "1.1.0"
  author: "Ryuu"
  source: "Original by Ryuu; informed by Google C++ Style Guide, PEP 8/257, Go, rustdoc, Javadoc, TypeScript, ESLint, Python typing, and SPDX"
  tags: "comments, documentation, readability, code-quality, review"
---

# Source Code Comments

判断、撰写、审查和删除源码内注释；用户明确要求应用时，约束注释编辑与验证。目标是补足代码无法稳定表达的意图、约束、契约和风险，而不是把实现逐行翻译成自然语言。

唯一职责：做源码注释判断。标识符名字交给 `code-naming`，行为重构沿用普通代码修改流程，跨模块说明和项目事实写入项目文档；没有注释目标的一般 code review 不激活本 skill。

## 先决门槛：注释与实现冲突

若请求声称现有注释与当前实现不一致，在选择建议、审查或应用模式之前先停止写作和编辑，用测试、调用点、规范或运行行为确认预期契约。函数体当前 `throw`、`return null` 或走某个分支，只能证明实现现状，不能独自证明对调用者承诺了 `always` 或 `never`。

没有上述契约证据时：

1. 状态必须是 blocked / 未改写，文件保持不变。
2. 不得提供权威替换注释，即使标成“建议”也不行。
3. 明确说明实现现状不等于预期契约，并请求测试、调用点或规范。

此门槛优先于用户要求直接修改、应用模式和时间压力。

## 默认协议

1. 先确定模式：只给建议、只读审查，或应用到代码库。review-only 不修改文件；应用模式必须来自用户明确的修改请求。
2. 有代码库时，读取局部代码、仓库约定、相关调用点和测试；只给片段时，说明影响判断的假设与缺失上下文，不声称符合未知项目惯例。
3. 先执行信息增量判断。若注释只会复述读者能直接看懂的语句，例如给 `i++` 写 “increment i”，不得添加或建议该注释；说明无需注释，并在应用模式保持文件不变。用户明确要求添加也不绕过此判断。
4. 再判断代码能否通过命名、类型、拆分或控制流直接表达。能清楚表达时，优先指出代码表达问题；本 skill 不自行扩大成行为重构。
5. 把目标分类为普通说明、doc comment、TODO / warning、工具 directive / suppression、generated marker 或 license / copyright comment。
6. 对普通说明，写代码本身无法稳定表达的原因、约束、不变量、调用契约、外部依赖或移除条件。
7. 对已有注释与代码的冲突执行先决门槛；不默认相信注释，也不默认代码一定正确。
8. 应用修改后检查 diff，并按注释消费者运行相关测试、lint、类型检查、构建、文档生成或代码生成命令。

## 何时写注释

- 解释反直觉实现背后的兼容性、性能、协议、迁移或外部系统约束。
- 记录类型系统无法表达的不变量、并发假设、所有权、生命周期、安全边界和特殊值。
- 说明公共 API 调用者需要知道的行为、错误、副作用、限制和性能语义。
- 记录临时方案的原因、追踪入口和可验证的退出条件。
- 标明工具链要求保留的 directive、suppression、generated marker 或合规信息。

不为显然代码写自然语言翻译，不用注释掩盖坏名字或混合职责，不把跨模块流程、架构背景或运维手册搬进源码。

## 注释类型协议

- **Inline / block**：贴近局部代码，说明非显然原因、共同约束、状态转换或风险；不复述语句。
- **Doc comment**：面向调用者说明职责、输入输出、错误、副作用、所有权、限制和必要示例；遵循语言文档工具的语法与位置，不复制签名或内部步骤。
- **TODO / FIXME**：写清当前阻塞原因、追踪入口和退出条件；owner、issue 与标记格式跟随项目惯例，不能编造。
- **Warning / NOTE**：只用于真实维护风险，沿用项目已有标记。
- **Directive / suppression / generated / license**：先按下方安全门槛识别消费者，不能按普通 prose 改写。

## 机器与合规语义安全门槛

修改或删除疑似 directive、suppression、generated marker、doc-tool input、license 或 copyright comment 前，必须完整读取 [Machine-semantic comments](references/machine-semantic-comments.md)。

消费者、作用域或合规含义无法确认时，保留原注释并报告阻断；时间压力、批量“删掉所有注释”或他人声称“肯定没用”都不能代替工具链证据。

## 应用与输出

- **建议模式**：给出建议注释、放置位置和它补足的上下文。若上下文不足，明确假设。
- **只读审查**：按位置给出 `keep | rewrite | delete | move | verify`，引用代码或工具证据，不修改文件。
- **应用模式**：只编辑用户授权范围内的注释；若需要改变代码行为才能解决问题，先报告该边界，除非用户也授权行为修改。

用户要求应用但目标文件、声明或仓库不可用时，状态是 blocked / 未应用；不能把注释建议冒充为已完成的文件修改。

## 完成门槛

- [ ] 注释补足代码和类型无法稳定表达的信息。
- [ ] 明确的添加请求没有绕过信息增量判断。
- [ ] 没有替代本应改进的命名、类型或结构。
- [ ] 与已验证的当前行为、测试和外部契约一致。
- [ ] doc comment 面向调用者并符合语言工具约定。
- [ ] TODO / warning 有原因、追踪入口或退出条件。
- [ ] 已识别 machine-readable、generated、license 和 copyright 语义。
- [ ] 应用模式已检查 diff 并运行相关验证；建议没有冒充文件修改。
