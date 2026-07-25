# Conventional Commits 1.0.0

官方规范：<https://www.conventionalcommits.org/en/v1.0.0/>

在以下场景完整读取本文件：审查 1.0.0 合规性；使用 body 或 footer；判断 breaking change；解释 SemVer；处理自定义 type、大小写或其他边界问题。

## 基本语法

```text
<type>[optional scope][optional !]: <description>

[optional body]

[optional footer(s)]
```

规范性检查：

1. type 必填，由名词组成；其后可以有 scope 和 `!`，最后必须是冒号加空格。
2. 新功能必须使用 `feat`；bug fix 必须使用 `fix`。
3. scope 可选；若存在，必须是括号包围、描述代码库某一部分的名词。
4. description 必须紧跟在冒号和空格后，是代码变更的简短摘要。
5. body 可选；若存在，必须与 description 相隔一个空行，并且可以包含多个自由格式段落。
6. footer 可有一个或多个，并与 description 或 body 相隔一个空行。

## Footer

每个 footer 使用以下一种形式：

```text
Token: value
Token #value
```

- 普通 footer token 中的空格必须替换为 `-`，例如 `Reviewed-by: Z`。
- footer value 可以包含空格和换行；遇到下一个合法 token 与分隔符组合时，才开始新的 footer。
- `BREAKING CHANGE` 是允许包含空格的例外 token。
- `Refs #123` 符合 `Token #value` 形式；`Refs: #123` 也符合 `Token: value` 形式。

## Breaking change

breaking change 必须通过下列至少一种形式表达：

- 在 type/scope 后、冒号前添加 `!`。
- 添加 `BREAKING CHANGE: <description>` footer。
- footer token `BREAKING-CHANGE:` 与 `BREAKING CHANGE:` 同义。

使用 `!` 时可以省略 footer，但 header description 必须说明破坏性变化。两种形式可以同时出现。

只有 `BREAKING CHANGE` 这个包含空格的 token 必须保持大写。不要把正文中的普通 “breaking change” 字样当成规范 footer。

## Type、大小写与 SemVer

- `feat` 对应 `MINOR`，`fix` 对应 `PATCH`，任何 type 的 breaking change 对应 `MAJOR`。
- 规范允许 `feat`、`fix` 之外的 type，也允许项目自定义 type。
- 其他 type 没有规范内建的 SemVer 含义，除非同时包含 breaking change。
- 除 `BREAKING CHANGE` token 外，规范实现不得把各信息单元视为大小写敏感。项目仍可要求统一小写。
- “使用祈使语气”“subject 不加句号”“限制 header 长度”等可以是项目风格，但不是 Conventional Commits 1.0.0 的要求。

## 边界

- 一个变更符合多个 type 时，官方 FAQ 建议尽可能拆成多个 commit。
- 规范没有定义唯一的 revert 行为；`revert` type 和引用被撤销 commit 的 footer 只是一种建议，项目工具规则优先。
- 本地 commitlint 或发布工具可以增加限制。审查结果应分别标明“1.0.0 规范”和“项目规则”，避免混为一谈。

## 审查清单

- [ ] header 是否包含 type、可选 scope/`!`、`: ` 和 description？
- [ ] `feat` / `fix` 是否与实际变更语义一致？
- [ ] scope 是否有证据且描述代码库部分？
- [ ] body 与 footer 是否由空行分隔？
- [ ] footer token 和分隔符是否合法？
- [ ] breaking change 是否由 `!` 或合法 footer 表达？
- [ ] 自定义 type、大小写和风格偏好是否被正确区分？
- [ ] message 是否避免编造 issue、影响和迁移信息？
