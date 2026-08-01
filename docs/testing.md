# Repository Test Contract

本仓库只有一个统一入口：

```text
<python> skill-writing/scripts/validate_repository.py --repo-root .
```

`<python>` 表示宿主已经选定的 Python 3 解释器。入口随后始终复用同一个解释器，在 Windows、macOS 和 Linux 上都不依赖固定 shell、`make`、PowerShell 或批处理文件。

## 默认 fast gate

默认命令只运行确定性检查：

1. 每个根 skill 都必须有 `evals/<skill>/cases.yaml` 和 `evals/<skill>/baselines/current.yaml`。
2. 每个 skill 都经过 `validate_skill.py` 的 frontmatter、policy、文件完整性和案例 schema 检查。
3. 所有 current baseline 都经过 `validate_baselines.py` 的 schema、哈希和 gate 不变量检查。
4. `tests/` 下的每个 `test_*.py`，以及兼容期内直接位于 `evals/<skill>/test_*.py` 的确定性测试，都用当前 Python 解释器独立执行。`evals/<skill>/artifacts/` 中的历史快照和第三方测试永不进入发现范围。

默认 gate 不调用模型、不运行 prompt、不产生行为验收。它通过只表示确定性层通过；不能写成 skill 已完成 full behavior validation。

加 `--json` 可得到稳定的机器可读 receipt。Receipt 同时列出 present 和 missing behavior runner，并固定输出 `validation_scope: deterministic`、`full_validation: false`，避免把“没有运行”记成通过。每个测试文件还有独立的进程级超时，可用 `--unit-timeout <seconds>` 调整。

## Behavior gate

统一入口不执行 behavior/LLM runner。需要行为证据时，按目标 skill 的专用 runner 和 `skill-writing/references/validation.md` 单独运行：

```text
<python> evals/<skill-name>/runner.py --help
```

专用 runner 拥有自己的 fixture、grader、host adapter、artifact 和 candidate baseline 契约。缺少 runner 时，按 Validation reference 选择隔离 runner；不能把案例文件、静态检查或未执行状态当成行为证据。

统一入口不替专用 runner 保证写入边界。合格的行为运行应把候选写入 `latest-attempt.yaml` 和本地 artifact；任何未经 promotion 协议直接修改 `current.yaml` 的运行都无效。是否能更新 current，仍由 canonical baseline 契约和独立审查决定。

## 结果含义

- `fast: pass`：当前确定性层通过；行为状态仍单独计算。
- `behavior.status: not_run`：统一入口没有运行任何行为或模型测试。
- `behavior.missing`：没有仓库内专用 runner；不是失败案例，也不是 full validated。
- `fail` / `timeout` / `tool_error`：对应 gate 失败；不得继续声称通过。
