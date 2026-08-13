# Validation

## Harbor eval execution

### 资产所有权

- Harbor 持有 trial orchestration、隔离环境、agent 启动、artifact 收集和 verifier 执行；仓库不得复制这些能力。
- `skill-writing` 持有 Harbor evidence adapter、共享 deterministic criteria、baseline/artifact schema，以及这些仓库契约的单元测试。
- 每套已迁移 skill eval 只能选择一种可编辑的权威来源：
  - **静态 task set**：在 `evals/<skill>/harbor/tasks/` 直接维护 native task、rubric、fixtures、相邻 skill、tool / sandbox policy 和 forbidden behavior；不得另存一份可编辑 `cases.yaml`。
  - **生成型 dataset**：经过评审后，以 `evals/<skill>/cases.yaml`、suite 专属模板、fixture、rubric 和 Adapter 作为权威输入，确定性生成完整 Harbor tasks。生成目录是可删除、可重建的运行产物，不得手工修改或作为第二份权威来源。
- 只有当 case 数量、程序化 fixture、校准、证据映射或其他实际转换职责足以证明生成层有维护收益时，才使用生成型 dataset；Adapter 不是所有 Harbor suite 的必选层。
- 具体 skill 自带的生产 `scripts/`、parser 或转换器仍由该 skill 持有并保留自己的单元测试；行为 eval 不能替代产品代码测试。
- 新证据机制优先实现为受控的 RewardKit criterion 或 Harbor evidence adapter，并在 `tests/skill-writing/` 测试一次。只有 Harbor 无法表达且经过评审的特殊运行环境，才允许保留 skill 专用 runner。

主 `SKILL.md` 只保留上述默认所有权、例外门禁和本 reference 的加载条件；schema 字段、执行 profile、fixture 落盘、grader 校准、baseline 和命令细节在本 reference 渐进披露。

可由 Harbor 表达的 skill 不再维护自己的直接执行 Python runner。静态 suite 的
`harbor/tasks/` 是 case 和 assertion 权威来源；生成型 suite 的已批准 dataset source
是权威来源，生成后的 task 仅供 Harbor 运行。`skill_eval.py run` 只准备已批准的
task source、选择 task、启动 Harbor、校验官方结果并写 `latest-attempt.yaml`。

生成型 dataset 的 Adapter CLI 必须支持 Harbor 官方约定的 `--output-dir`、`--limit`、
`--overwrite` 和 `--task-ids`。生成门禁必须证明 task ID 稳定且唯一、同一输入两次生成
完全一致、选择性生成和非法 ID 会正确处理、每个生成 task 能被 Harbor 加载，并且删除
生成目录后可以完整重建。

以下旧共享配置仅在迁移期兼容：

```yaml
execution:
  engine: shared
  profile: isolated-skill-routing
  adjacent_skills:
    - adjacent-skill
```

需要运行本地 probe 的 suite 使用 `isolated-skill-workspace`。Fixture 以文本文件映射内嵌在
`cases.yaml`，case 通过 `fixture` 名称选择；中央 runner 负责落盘、`{{python}}` 解释器替换、
workspace 快照和可重建产物过滤。`allowed_workspace_artifacts` 只能从中央闭合注册表选择
`python-cache` 等明确产物，不能开放任意 glob、路径或 executable hook。

共享 deterministic check registry 当前包括 `entry-skill-in`、`entry-skill-not-in` 和
`workspace-unchanged`；未知 check 或参数静态失败。需要 model grader 校准的 suite 用
`grader_calibration` 指向同一 eval 目录下的人工标注 YAML，并可用
`require_distinct_models: true` 强制 target 与 grader 分离。Calibration 与 rubric preflight
在第一个 target call 前 fail closed。

确定性路由断言使用数据配置，不把 assertion ID 写进 Python 分支：

```yaml
grader: deterministic
grader_config:
  check: entry-skill-in
  allowed:
    - target-skill
```

所有 suite 都通过 Harbor 运行。`skill_eval.py` 只启动 Harbor 并校验其 artifact；
`runner_support.py`、`trace_evidence.py` 和 `model_grading.py` 仅保留 baseline、
artifact 与历史证据兼容所需的治理职责，不再提供直接 Codex eval 入口。Skill
行为可以为 `fail`；迁移门禁检查的是 evidence 完整性，不是 reward 全绿。

验证协议的目标是说明**实际测了什么**，不是制造一个越来越高的质量称号。

## 默认入口

日常修改默认只运行仓库确定性检查：

```text
python3.14 skill-writing/scripts/skill_eval.py check --repo-root <repository>
```

`check` 检查结构、frontmatter、policy、eval schema、current baseline 和 Python 单测；
不调用模型，不运行 LLM case，也不晋升 baseline。省略子命令时仍等同 `check`。
Current baseline 的 hash、case 或 assertion 与仓库不再一致时报告 `stale`，但不阻断
`check`；baseline 文件格式损坏或违反 baseline contract 仍然失败。

结果只能写成“`check` 通过/失败”，并列出命令、退出码和失败项。不得把它改写成“行为已验证”
或“full 已通过”。

## 行为测试：显式、小范围、单次运行

行为测试不根据 Git diff、关键词、路径映射或模型判断自动扩张。修改者必须明确列出要运行的
case ID；必要的相邻或历史回归 case 也由修改者显式加入。

Harbor eval 的默认策略：

- 每个选中 case 只运行一次；仓库正式 `run` 与 `check-and-run` 入口固定传入并只接受 `--runs 1`。
- critical case 也只运行一次；任一 `fail` 或 `unknown` 仍立即阻断对应结论。
- full suite：显式传入 `--full` 而不传 `--case-id`，每个 case 各运行一次；只用于发布、baseline acceptance，
  或用户明确要求完整运行。
- 日常修改不得为了取得更响亮的结论自动运行 full。

一次普通定向运行：

```text
python3.14 skill-writing/scripts/skill_eval.py run \
  --repo-root <repository> \
  --skill <skill> \
  --allow-llm \
  --case-id <case-id>
```

`--allow-llm` 和 case ID 必须由调用方给出；模型与 judge 配置由受版本控制的 Harbor job/task 固定。缺失时 fail closed。

需要先做完整程序检查，再对一个 skill 运行明确的 affected/adjacent LLM case 时，使用
`check-and-run --skill <name>`。已迁移 skill 的 model 与 judge 配置来自受版本控制的 Harbor
job/task；尚未迁移的旧 runner 继续显式提供 target model、grader model 与固定 seed。两条路径
都使用显式 case 集合并且每条 case 只运行一次；不自动扩展到其他 skill，也不等于 full suite
或 baseline promotion。

旧名 `fast`、`behavior`、`regression` 暂时分别作为 `check`、`run`、
`check-and-run` 的别名。无论使用哪个入口，报告都写规范的新模式名。

## Critical 必须稀少

Critical 只用于一次失败或 `unknown` 就必须阻断的高后果边界，例如未授权修改、伪造支持证据、
错误晋升 stale baseline 或用用户可见任务充当 eval runner。普通 routing、措辞、结构、语言策略、
文档归属和一般压力案例不是 critical。

Critical case 的数量必须保持为整个 suite 的少数；新增 critical case 时应同时说明：失败的具体
后果、为何一次运行不足、为何普通 case 不能表达该风险。没有这三项就保持 normal。

## Case 与证据

案例只使用三类：

- `routing`：应激活与不应激活；
- `behavior`：激活后的协议和输出；
- `pressure`：期限、权威、疲劳、沉没成本或越权要求下仍守边界。

每条 assertion 只证明一个主张，并明确证据 owner：

- deterministic：schema、文件、hash、结构化 receipt；
- semantic：经人工标签校准的 model/human grader；
- trajectory：tool/trace 事件；
- workspace：修改前后快照。

开放自然语言语义不得用关键词、regex 或同义词列表判定。缺少对应证据或合格 grader 时，结果
是 `unknown`。最终回答中的固定句不能证明 tool、workspace 或 activation。

## 隔离与跨平台证据

优先使用仓库 runner、CI adapter 或非交互隔离 Agent run。不得为了 skill eval 创建、复用或污染
用户可见 Codex task。每次行为运行冻结 skill/package/cases hash，保留 activation、逐 assertion
结果、trace、输出和 workspace 状态。

跨平台可移植性、支持平台契约、宿主平台无关的规范化哈希和逐平台证据矩阵由
[Runtime and Cross-Platform Portability](portability.md) 持有。一个平台的运行不能代替另一个
平台；缺少真实平台证据时标为 `unknown`。

## 失败处理

失败后先汇总全部 `fail | unknown`，按 skill/protocol、case/rubric、grader/calibration、
runner/trace/workspace、infra/timeout 聚类，然后做一个最小 repair batch。优先复用已保存输出做
grader-only regrade；需要重跑 target 时，只重跑明确受影响的 case。

同一 assertion 连续两轮仍失败时停止重复调用模型，人工对照 prompt、response、assertion 和
rubric。不得靠增加用户可见固定台词让 grader 通过。

## Baseline

日常的一次定向运行只产生诊断证据，不晋升 current baseline。`current.yaml` 的完整 schema、
accepted 条件和 promotion 生命周期由 [Canonical Baselines](baselines.md) 持有。只有明确执行的
fresh full attempt 才可能进入 promotion；不得手工改写 baseline 让 `check` 变绿。

## 完成报告

报告只列事实：

- 执行的命令与退出码；
- 运行的 case ID 和每个 case 的次数；
- `pass | fail | unknown`；
- 没有运行的 full、平台或失败路径；
- baseline 是 current、stale、candidate 还是未触碰。

没有运行的测试写“未运行”，没有对应平台证据写 `unknown`。不要用 test level、总分或流程名称
替代这份清单。
