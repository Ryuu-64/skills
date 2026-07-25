---
name: conventional-commits
description: "Use when the requested outcome is a git commit message: creating one from a diff, reviewing or rewriting a proposed message, or amending a commit message. Applies Conventional Commits 1.0.0 and repository-specific extensions, and separates unrelated changes instead of hiding them in one message. Do not use for general Git operations, conflict resolution, branch management, or diff summaries that do not require a commit message."
metadata:
  version: "1.1.0"
  author: "Ryuu"
  source: "Original by Ryuu; based on https://www.conventionalcommits.org/en/v1.0.0/"
  tags: "git, commit, conventional-commits, release-notes, changelog"
---

# Conventional Commits

根据实际变更创建或审查符合 Conventional Commits 1.0.0 的 commit message。本 skill 只负责提交信息的语义和格式；stage、commit、amend、push、冲突处理与分支操作仍由对应 Git 工作流及用户授权决定。

## 核心协议

1. **确定任务模式**：区分创建、审查、改写或 amend message。只有用户要求执行 Git 操作时才执行；不要从“帮我写 message”推导出 stage 或 commit 授权。
2. **收集变更证据**：在仓库中读取 `git status --short`、相关 staged diff，并在必要时查看 unstaged diff。只提供 message 时，只审查该文本及用户给出的变更说明。
3. **读取本地约定**：检查适用的仓库指令、贡献指南、commitlint 配置和近期提交。本地规则可以扩展 type 或增加风格限制；不要把本地偏好冒充成 1.0.0 规范。
4. **判断原子意图**：为一个 commit 选择一个主要意图。若变更彼此无关，优先建议拆分，不用宽泛 subject 掩盖多个意图。
5. **选择 type 与 scope**：新增功能使用 `feat`，修复 bug 使用 `fix`；其他 type 可以由项目约定或变更性质决定。scope 可选，必须描述代码库中的一个部分。
6. **构造 header**：严格使用 `<type>[optional scope][optional !]: <description>`。冒号后必须有一个空格，description 紧随其后。
7. **按需补充 body/footer**：body 说明重要背景、原因或影响；footer 记录 breaking change、issue 或其他 trailer。出现 breaking change、复杂 footer、SemVer 或合规争议时，完整读取 [Specification](references/specification.md)。
8. **核对证据与规范**：确认 type、scope、breaking change、issue 和正文都能由 diff、用户说明或仓库约定支持，再给出或使用最终 message。

## Type 选择

- `feat`：为应用或库增加新功能，对应 SemVer `MINOR`。
- `fix`：修复 bug，对应 SemVer `PATCH`。
- breaking change：可出现在任何 type，对应 SemVer `MAJOR`。
- `docs`、`test`、`refactor`、`perf`、`style`、`build`、`ci`、`chore` 等是常见扩展，但不是规范强制的封闭列表；除非包含 breaking change，否则规范不赋予它们默认 SemVer 含义。
- 项目允许自定义 type。优先采用明确的本地约定，不要因为 type 不在常见列表中就判定不合规。

谨慎使用 `chore`：存在更准确且符合项目约定的 type 时，使用更准确的 type。

## Scope 与 description

- scope 是描述代码库某一部分的名词，例如 `parser`、`api` 或 `auth`；没有证据时省略，不猜测。
- description 是变更的简短摘要，必须位于 `: ` 之后。
- 默认采用项目现有风格；没有项目约定时，可使用小写 type/scope、祈使语气和无句号 subject 作为一致性偏好。
- 大小写、祈使语气和末尾句号不是 Conventional Commits 1.0.0 的合规要求。审查时必须把规范错误与风格建议分开。

## Breaking change

用以下任一种方式表达：

```text
feat(config)!: require explicit profile names
```

```text
feat(config): require explicit profile names

BREAKING CHANGE: unnamed profiles are no longer loaded.
```

- `!` 必须紧邻 `:` 之前；使用 `!` 时，description 必须说明破坏性变化。
- footer 必须使用大写 `BREAKING CHANGE:`；`BREAKING-CHANGE:` 是规范认可的同义 token。
- `!` 与 breaking footer 可以同时使用，但只满足其一即可。

## 输出

- **创建/建议**：优先给出一个最终 message 代码块；type、scope 或拆分判断不明显时，再用一句话说明依据。
- **审查**：先判定“合规 / 不合规 / 证据不足”，指出具体规范或本地风格问题，再给最小改写。
- **多个 commit**：逐个给出 message，并明确每个 message 对应的文件或变更意图。
- **执行 commit/amend**：执行前使用最终 message，并遵守现有 Git 授权和 staging 范围；本 skill 不扩大操作权限。

## 停止条件

- 无法从证据判断准确 type、scope 或 breaking change 时，先请求缺失信息或省略可选字段。
- 不要编造 issue 编号、scope、breaking change、迁移说明或 diff 中不存在的行为。
- 没有 staged changes 不等于可以自动 stage 所有文件；按用户授权和 Git 工作流处理。
- 用户明确要求非 Conventional Commits 格式时，遵循用户要求，但不要把结果称为 1.0.0 合规。
