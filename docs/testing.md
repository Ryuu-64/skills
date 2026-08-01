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
4. `tests/` 与兼容期内 `evals/` 下的每个 `test_*.py` 都用当前 Python 解释器独立执行。

默认 gate 不调用模型、不运行 prompt、不产生行为验收。它通过只表示确定性层通过；不能写成 skill 已完成 full behavior validation。

加 `--json` 可得到稳定的机器可读 receipt。Receipt 同时列出 standard、legacy 和 missing behavior runner，避免把“没有运行”记成通过。

## 显式 behavior gate

行为测试必须指定一个 skill，并显式承认会调用模型：

```text
<python> skill-writing/scripts/validate_repository.py \
  --repo-root . \
  --behavior <skill-name> \
  --allow-llm \
  --case-id <case-id> \
  --json
```

统一入口只接受实现共同最小参数契约的 runner：`--skill-path`、`--eval-file`、`--runs`、`--timeout`、`--artifact-root`、`--baseline-out` 和 `--json`。专用 runner 仍拥有自己的 fixture、grader 和 host adapter；统一入口不复制这些职责。

缺少 runner 或仍使用旧接口时，behavior 命令 fail closed 并报告 unavailable/legacy。此时按 `skill-writing/references/validation.md` 选择隔离 runner 或先迁移该 skill 的 adapter，不能把案例文件、静态检查或未执行状态当成行为证据。

行为 runner 只写 `latest-attempt.yaml` 和本地 artifact。是否能更新 `current.yaml`，仍由 canonical baseline 契约和独立审查决定。

## 结果含义

- `fast: pass`：当前确定性层通过；行为状态仍单独计算。
- `behavior: pass`：所选 runner 命令成功；还要审查逐 case evidence、critical gate 和 candidate hash。
- `partial`：存在 legacy/missing behavior adapter；不是失败案例，也不是 full validated。
- `fail` / `tool_error`：对应 gate 失败；不得继续声称通过。
