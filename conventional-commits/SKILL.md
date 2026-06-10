---
name: conventional-commits
description: "Use when creating, reviewing, amending, or suggesting git commit messages, including git commit, PR-ready commit cleanup, staged diff summaries, or user requests to commit changes. Enforces Conventional Commits v1.0.0 unless the user explicitly asks for another format. Prefer this over general git guidance when the main decision is the commit message."
compatibility: "Requires git repository context; works best with access to git status and staged or unstaged diffs"
metadata:
  version: "1.0.0"
  author: "Ryuu"
  source: "Original by Ryuu; based on Conventional Commits v1.0.0"
  tags: "git, commit, conventional-commits, release-notes, changelog"
---

# Conventional Commits

创建符合 Conventional Commits v1.0.0 的 git commit message。

## 最小流程

1. 在建议或创建 commit 前，先检查 `git status --short` 和相关 diff。
2. 判断 staged changes 的主要意图。
3. 选择最窄且准确的 type，并在有帮助时添加 scope。
4. 按 `<type>[optional scope][optional !]: <description>` 写 subject。
5. 只有当 subject 无法说明原因、行为变化或迁移事项时，才添加 body。
6. 需要说明破坏性变更、issue 引用或项目约定时，添加 footer。
7. 执行 `git commit` 前，明确展示或使用最终 commit message。

## Subject 格式

```text
<type>[optional scope][optional !]: <description>
```

示例：

```text
feat(auth): add session refresh handling
fix(parser): handle empty config files
docs: update installation notes
test(api): cover retry timeout behavior
refactor(ui): simplify toolbar state
feat(api)!: remove legacy token endpoint
```

## Type 选择

- `feat`：新增用户可见的功能或能力
- `fix`：修复错误行为
- `docs`：仅文档变更
- `test`：仅测试变更
- `refactor`：不改变行为的代码结构调整
- `perf`：性能优化
- `style`：仅格式调整，不影响行为
- `build`：构建系统、依赖、打包或 lockfile 变更
- `ci`：CI 配置或工作流变更
- `chore`：不适合以上类型的维护工作

只有当 diff 确实改变产品行为时才使用 `feat` 或 `fix`。谨慎使用 `chore`；如果有更具体的 type，优先使用更具体的 type。

## Scope

当 scope 能让影响范围更清楚时使用 scope：

```text
fix(cli): handle missing config path
docs(readme): clarify install steps
```

scope 保持简短、小写，并尽量贴合项目里的包、模块、命令或功能名称。

## 破坏性变更

当变更破坏现有调用方、数据、命令、API、配置或已记录行为时，在 subject 中使用 `!`，或添加 `BREAKING CHANGE:` footer。

```text
feat(config)!: require explicit profile names

BREAKING CHANGE: unnamed profiles are no longer loaded automatically.
```

## 约束

- 如果 staged changes 彼此无关，告诉用户并建议拆分 commit。
- 如果用户给出的 message 不符合 Conventional Commits，在保留意图的前提下改写成规范格式，除非用户明确要求跳过该规范。
- subject 要简洁，使用祈使语气，末尾不加句号。
- 不要编造 diff 无法支持的 issue 编号、scope 或破坏性变更说明。
- 如果没有 staged changes，询问是 stage 指定文件还是提交所有相关变更；不要静默 stage 无关文件。
- 如果仓库有更严格的本地提交约定，在保留 Conventional Commits 结构的前提下遵循本地约定。
