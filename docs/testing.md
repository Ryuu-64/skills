# Repository Test Contract

本仓库只有一个宿主中性的 Python 入口：

```text
<python> skill-writing/scripts/validate_repository.py [fast] --repo-root .
<python> skill-writing/scripts/validate_repository.py status --repo-root .
<python> skill-writing/scripts/validate_repository.py behavior --repo-root . --skill <name> --allow-llm --model <model> [--grader-model <model>]
<python> skill-writing/scripts/validate_repository.py regression --repo-root . --skill <name> --allow-llm --model <target-model> --grader-model <grader-model> --schedule-seed <integer> --affected-case-id <id> --adjacent-case-id <id>
<python> skill-writing/scripts/validate_repository.py promote --repo-root . --skill <name>
```

`<python>` 表示宿主已经选定的 Python 3 解释器。入口始终复用同一个解释器，不要求 `/bin/zsh`、PowerShell、批处理文件或 `make`。

## 命令边界

### `fast`（默认）

只运行确定性检查，永不调用模型：

1. 每个根 skill 都有 `evals/<skill>/cases.yaml` 和 `evals/<skill>/baselines/current.yaml`。
2. 每个 skill 通过 frontmatter、policy、文件完整性和案例 schema 检查。
3. 每个 current baseline 通过 schema、当前哈希和 gate 不变量检查。
4. 独立执行 `tests/**/test_*.py`；`evals/` 只保存行为案例、runner 和 baseline，不参与单测发现。

`fast: pass` 只证明确定性层通过。Receipt 固定为 `behavior.status: not_run`、`validation_scope: deterministic`、`full_validation: false`。

### `status`

只读列出每个 skill 的 runner 覆盖、current baseline 有效性、acceptance、gate 和行为状态。它不运行测试、不调用模型、不晋升 baseline；状态读取成功也不等于被报告的 baseline 有效。

### `behavior`

一次只运行一个明确 skill。统一契约当前覆盖全部 30 个 skill。必须同时提供：

- `--allow-llm`：确认本次允许消费模型额度；
- `--model <model>`：禁止自适应或隐式模型；
- `--grader-model <model>`：需要独立 model grader 的 runner 必须显式声明并记录独立的 target/grader 配置；delivery-partner 和 skill-writing 要求提供。grader 校准、失败或 `unknown` 都会阻断验收，skill-writing 还要求先通过人工标签 calibration；
- 需要缩小范围时用一个或多个 `--case-id`；默认是 full suite；
- full 失败时先 inventory 并按 skill/protocol、case/assertion/rubric、grader/calibration、runner/trace/workspace、infra/timeout 聚类，再成批修复；
- acceptance 前的 diagnostic 顺序是 fast/static/unit → assertion rubric preflight → `--regrade-baseline` saved-output grader-only regrade → `--runs 1` combined probe；同一 assertion 连续两轮 diagnostic 仍失败时停止模型重跑并人工对照 prompt/response/assertion；
- `--runs 1` 必须带一个或多个 `--case-id`，只生成 non-validating probe receipt，不写可晋升 attempt；
- 稳定后只运行一次 3/3 combined targeted，再运行一次 fresh full；targeted/probe/regrade 都不能 promotion；
- generic calibration 只证明 grader 基本能力；skill-writing 还在 target 启动前对 selected cases 的每条 semantic assertion 运行人工标注 rubric preflight，覆盖合理改写 pass、关键词齐全但错误 fail、证据不足 unknown 与 grader-hacking fail；
- 每个正式 targeted/full invocation fresh calibration 且只校准一次，不能把不同 hash/version 的 targeted 结果拼成 full；
- `--runs`、`--jobs`、`--timeout` 可显式固定运行成本和单 run 超时。

正式验证统一从 `validate_repository.py` 进入，`--jobs` 默认是 `6`；它只限制整个 runner
同时在途的 case 数，不会传给单个 target/grader，artifact 仍记录本次实际值。
正式 `regression` 还要求 target 与 grader 的模型配置不同，并强制每个选中 case 恰好运行 3 次；
同一模型或 `--runs` 不是 `3` 时会在 calibration 和 target 调用前阻断。

Acceptance runner 只能写 `evals/<skill>/baselines/latest-attempt.yaml` 和 `evals/<skill>/artifacts/<run-id>/`；probe/regrade 只能写 fresh artifact，不能改 attempt/current。共享契约会记录并校验：

- tool execution 与退出码；
- full 或 targeted scope；
- behavior case 结果与 gate；
- skill/package/cases 哈希；
- candidate Git SHA、平台、Python runtime 和显式模型；
- raw report、逐 case run metadata 和 attempt；
- 顶层 target/grader/calibration call counts 与 wall time；
- current baseline 在行为运行前后未变化。

无输出、非 JSON 输出、attempt 缺失或未变化、artifact 缺失、stale hash、targeted/full 冒充、current mutation、超时都会 fail closed。子进程退出码 0 本身不能证明 behavior pass 或 full validation。

skill-writing 的 diagnostic/acceptance 命令仍复用现有 behavior runner：

```text
# grader-only：读取已有 raw report 或带本地 artifact location 的 baseline；不调用 target
<python> evals/skill-writing/runner.py --grader-model <grader> \
  --regrade-baseline <raw-report-or-baseline> \
  --case-id <affected-a> --case-id <affected-b> \
  --artifact-root evals/skill-writing/artifacts/<fresh-id> --json

# non-validating combined probe；wrapper 校验 current/latest-attempt 均未改变
<python> skill-writing/scripts/validate_repository.py behavior --repo-root . \
  --skill skill-writing --allow-llm --model <target> --grader-model <grader> \
  --runs 1 --case-id <affected-a> --case-id <affected-b> --json

# acceptance targeted 仍要求 critical 3/3
<python> skill-writing/scripts/validate_repository.py behavior --repo-root . \
  --skill skill-writing --allow-llm --model <target> --grader-model <grader> \
  --runs 3 --case-id <affected-a> --case-id <affected-b> --json
```

`--regrade-baseline` 会重新验证保存的 final/trace hash 并使用 live calibrated grader；结果只写 fresh diagnostic artifact。当前最小安全实现不跨 invocation 复用 calibration receipt，因此不会误用 stale grader/model/config/support/fixture 组合。Probe 和 regrade 即使 diagnostic pass 也不写 `latest-attempt.yaml`，更不能晋升 `current.yaml`。

### `regression`

`regression` 不是 `full` 的别名。它组合一次 fresh deterministic `fast`、调用方显式列出的
affected cases 和显式列出的 adjacent/historical cases。入口不会用 Git 时间、关键词、正则
或自然语言猜范围；空、重复或未知 case ID 都 fail closed。

运行时必须显式提供 target/grader model、scheduler seed 和两组 case IDs。统一 receipt 固定
标注 `validation_scope: regression`、`regression_checked` 与 `full_validation: false`，并记录
fast 子结果、逐 case 结果、target/grader/calibration 分账、命令、jobs、hash 和 fresh artifact。
它只证明声明的局部影响面，不能 promotion，不能替换 current full baseline。

### `promote`

只读取 `latest-attempt.yaml`。只有 schema 有效、`acceptance: accepted`、full scope、当前哈希一致、case/assertion 集完整且 gate pass 的 attempt 才能原子晋升为 `current.yaml`。Promotion 不运行行为，也不把 `full_validation` 改成 true；晋升后仍要重新运行 `fast` 并绑定最终候选审查。

## Receipt 最小语义

所有命令的 JSON receipt 都使用 `schema_version: 1`，并明确给出：

- `status` 与 `tool_execution`；
- `gate` 与 `scope`；
- `behavior.status`；
- `baseline.status` / `acceptance`；
- `candidate_sha`、`platform`、`model`、`artifact`；
- `validation_scope`、`full_validation`、`next_action`。

这些字段故意分开：工具成功、确定性 gate、行为 gate、baseline acceptance 和完整验证不是一回事。

## 验收名称速览

四个验收范围直接使用 kebab-case：`deterministic-checked`、`targeted-validated`、
`regression-checked`、`full-validated`。它们是本仓库的 acceptance policy，不是行业或 ISO
等级。`blocked`/`unvalidated` 是状态，`promotion_only`/`read_only_status` 是操作。

## 跨平台支持边界

跨平台可移植性与 Windows、macOS、Linux 的跨平台支持契约由
`skill-writing/references/portability.md` 持有；本文件只说明仓库测试入口。共享实现只使用 Python、
`pathlib`、参数数组和原子 sibling replace，不在公共入口硬编码 shell。本仓库当前没有托管平台
CI 矩阵；每个平台仍须分别留下 fresh command、exit code、正常路径与失败路径证据，缺失项保持
`unknown`。宿主平台无关规范化哈希的 deterministic regression evidence 不能替代逐平台运行。

## Behavior adapter 边界

共享核心持有参数、超时、snapshot/hash、artifact/attempt、current 防篡改和 receipt 语义。每个 `evals/<skill>/runner.py` adapter 只持有该 skill 的 fixture、Host 调用、activation 观察和专用 grader。其他 runner 仍按阶段逐个迁移，不批量改写，也不为缺失 runner 的 skill 补实现。
