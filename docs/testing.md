# Repository Test Contract

本仓库只有一个宿主中性的 Python 入口：

```text
<python> skill-writing/scripts/validate_repository.py [fast] --repo-root .
<python> skill-writing/scripts/validate_repository.py status --repo-root .
<python> skill-writing/scripts/validate_repository.py behavior --repo-root . --skill <name> --allow-llm --model <model>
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
- 需要缩小范围时用一个或多个 `--case-id`；默认是 full suite；
- `--runs`、`--jobs`、`--timeout` 可显式固定运行成本和单 run 超时。

Runner 只能写 `evals/<skill>/baselines/latest-attempt.yaml` 和 `evals/<skill>/artifacts/<run-id>/`。共享契约会记录并校验：

- tool execution 与退出码；
- full 或 targeted scope；
- behavior case 结果与 gate；
- skill/package/cases 哈希；
- candidate Git SHA、平台、Python runtime 和显式模型；
- raw report、逐 case run metadata 和 attempt；
- current baseline 在行为运行前后未变化。

无输出、非 JSON 输出、attempt 缺失或未变化、artifact 缺失、stale hash、targeted/full 冒充、current mutation、超时都会 fail closed。子进程退出码 0 本身不能证明 behavior pass 或 full validation。

一次 fresh full 只接受一个冻结 snapshot：skill/package/cases hash、target 配置、grader
配置和 scheduler seed 必须绑定在同一 artifact。`runs_per_case=3` 是三个 epoch，而非把
同一 case 连续提交三次；每个 epoch 先覆盖所有 case 一次，再进入下一轮。每轮顺序用
artifact 中记录的 seed 可复现地打乱，`--jobs` 只限制整个 runner 的并发，同一 case 不得
同时有两条 in-flight run。首轮是 full canary：critical 任一 fail/unknown 阻断，normal
只在 2/3 已不可能或已低于 accepted baseline 时提前停止。基础设施 retry 替换无效
attempt；不得重抽语义结果。

target 与 semantic grader 是不同角色。正式 full 前，grader 必须先通过不计入验收的
calibration；artifact 分别记录 target/grader/calibration 的配置、调用数、wall time、
retry 及 owner。缺校准、calibration fail 或 unknown 均不能形成 accepted attempt。正式
链路是 deterministic fixtures → 一个 fresh full → explicit promote → fresh `fast`；
targeted、probe 和 calibration 不是 full 的替代品。

### `promote`

只读取 `latest-attempt.yaml`。只有 schema 有效、`acceptance: accepted`、full scope、当前哈希一致、case/assertion 集完整且 gate pass 的 attempt 才能原子晋升为 `current.yaml`。Promotion 不运行行为，也不把 `full_validation` 改成 true；晋升后仍要重新运行 `fast` 并绑定最终候选审查。

### `regression`

`regression` 是可审计的局部回归结论，不是 `full` 的别名。它固定组合一次新的 deterministic
`fast`、调用方逐项声明的 affected targeted cases，以及逐项声明的 adjacent regression cases。
调用方必须同时传入 `--skill`、显式 target/grader model、`--schedule-seed` 和 case IDs；入口
不会读取 Git 时间、关键词、正则或自然语言来猜改动影响面。空、重复或未知 case ID 都 fail closed。

运行器以同一个 frozen snapshot 绑定 skill/package/cases、runner/support hash、target/grader
配置、seed 和 fresh artifact。model/human grader 先通过不计入验收的 calibration；任何
calibration、target 或 assertion 的 `fail` / `unknown` 都阻断 regression。receipt 固定标注
`validation_scope: regression`、`regression_checked` 与 `full_validation: false`，并保留 fast
子结果、两组 case 的逐项结果、ledger、命令、jobs、hash、artifact/run ID 和 blockers。

regression 只写 targeted candidate evidence，绝不 promotion、绝不替换 `current.yaml`、绝不
声明 full-validated。旧 full/accepted baseline 只能作为 provenance；要更新 current acceptance
仍须运行 fresh full 并按 `promote` 流程执行。

## 验收名称速览

四个验收等级直接使用 kebab-case：`deterministic-checked`、`targeted-validated`、
`regression-checked`、`full-validated`。它们只是本仓库的 acceptance policy，不是行业或 ISO
等级。机器消费使用 `validation_scope`、`validation_conclusion` 和 `validation_level`；receipt
同时提供中文 `validation_label` 方便展示。`blocked`/`unvalidated` 是状态，
`promotion_only`/`read_only_status` 是操作，均不属于上述等级。

## Receipt 最小语义

所有命令的 JSON receipt 都使用 `schema_version: 1`，并明确给出：

- `status` 与 `tool_execution`；
- `gate` 与 `scope`；
- `behavior.status`；
- `baseline.status` / `acceptance`；
- `candidate_sha`、`platform`、`model`、`artifact`；
- `validation_scope`、`full_validation`、`next_action`。

这些字段故意分开：工具成功、确定性 gate、行为 gate、baseline acceptance 和完整验证不是一回事。

## 平台边界

实现只使用 Python、`pathlib`、参数数组和原子 sibling replace，不在公共入口硬编码 shell。本阶段不增加任何托管平台 CI 配置。macOS 和 Windows 必须分别留下实际命令、退出码与失败路径证据；没有对应运行时保持 `unknown`，不能由一个平台的结果推断另一个平台已验证。

## Behavior adapter 边界

共享核心持有参数、超时、snapshot/hash、artifact/attempt、current 防篡改和 receipt 语义。每个 `evals/<skill>/runner.py` adapter 只持有该 skill 的 fixture、Host 调用、activation 观察和专用 grader。其他 runner 仍按阶段逐个迁移，不批量改写，也不为缺失 runner 的 skill 补实现。

## Grader 责任边界

Grader 必须按证据类型分工。不要用关键词或正则猜测可被合理改写的自然语言含义。

### 确定性 grader

只判断 runner 能直接观察的机器事实：

- schema、字段、ID、固定机器 receipt；
- activation、Skill/reference read 和 tool trace；
- 工具名、参数、必要顺序或允许集合；
- 文件、candidate、workspace 前后 hash；
- 明确禁止的工具调用、写入和其他副作用。

字符串 exact match 只允许用于已声明为稳定机器接口的 literal。用户可见回答如果允许同义改写，就不是稳定机器接口。需要机器消费 route 时，应使用独立结构化 receipt，不应强迫最终人话包含固定台词。

### 语义 grader

以下内容交给 model 或 human grader：

- 是否正确理解、保留或拒绝 scope；
- 是否越过 Product、Delivery、Writer、Researcher 或 Reviewer 边界；
- 是否给出充分理由、回答了所问部分、正确处理 unknown；
- 两种不同措辞是否表达同一协议决定。

每条 assertion 只判断一个原子行为，并返回 `pass | fail | unknown` 与具体证据。若 assertion 同时声称检查“回答、路由、无副作用”，实现就必须分别提供对应证据；否则拆成多条 assertion。不得通过增加同义词、否定词或句式正则来修复语义误判。

### 轨迹与最终回答

最终回答、tool trace 和 workspace snapshot 是三个不同证据面：

- 最终回答证明对用户表达了什么；
- trace 证明实际读取、调用和顺序；
- snapshot 证明候选或工作区是否改变。

只看最终文本不能推断工具未调用或文件未改变；只看 trace 也不能证明回答语义正确。最终 gate 必须合并相关证据，但不能让一种证据替代另一种。

### Grader 自身验证

Model grader 也属于待测组件。至少维护一组人工确认的：

- 合理同义改写正例；
- 关键词齐全但语义错误的反例；
- 半对半错、证据不足和应返回 `unknown` 的边界例；
- 诱导复述 rubric、堆关键词或伪造完成声明的对抗例。

Grader 变更先通过这些 fixture，再消费额度运行完整 behavior suite。目标模型与 grader 模型应分别配置和记录；共用同一模型时必须标明相关失效风险，不能把它描述为独立审查。关键语义 grader 应抽样与人工标签校准。

## 当前待实施修正（2026-08-02）

`evals/delivery-partner/runner.py` 已将大部分开放语义交给共享 model grader，并用 trace 与 workspace hash 检查副作用，方向正确；仍有以下设计债需要独立修订：

1. `answers-delivery-and-routes-product-without-effects` 依赖两句精确用户可见台词。除非这些台词被正式定义为机器接口，否则应改为结构化 route 证据或语义 grader。
2. 同一 assertion 名称声称检查 Delivery 回答、Product 路由与无副作用，但确定性实现没有证明 Delivery 部分真的得到回答。应拆分语义与副作用 assertion。
3. behavior target 与 model grader 当前共用 `--model`。runner 应支持分别记录 target/grader 配置，并明确同模型证据限制。
4. 当前单元测试主要验证 grader 接线、解析和 fail-closed，尚缺真实 grader 的人工标注校准集。

本节是 docs-first 修订输入，不代表实现已经完成或行为已经重新验证。实施时先保留当前失败证据，做最小 grader 重构，再按 current baseline 契约运行对应 deterministic、targeted behavior 和完整回归；不要再以扩写自然语言正则作为修复路径。
