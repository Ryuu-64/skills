# Validation

## 共享 eval runner

### 资产所有权

- `skill-writing` 持有共享 eval engine、adapter/check registry、schema、隔离与取证机制，以及这些框架组件的单元测试和契约测试。
- 具体 skill 默认只在 `evals/<skill>/cases.yaml` 及其同目录数据文件中维护 cases、rubric / calibration、fixtures、相邻 skill、tool / sandbox policy 和 forbidden behavior；不得复制共享 runner 或框架测试。
- 具体 skill 自带的生产 `scripts/`、parser 或转换器仍由该 skill 持有并保留自己的单元测试；行为 eval 不能替代产品代码测试。
- 新证据机制优先实现为受控的共享 adapter/check 并在 `tests/skill-writing/` 测试一次。只有共享机制无法表达且经过评审的特殊运行环境，才允许保留 skill 专用 runner；不得用任意 executable hook 把 `cases.yaml` 变成隐式脚本语言。

主 `SKILL.md` 只保留上述默认所有权、例外门禁和本 reference 的加载条件；schema 字段、执行 profile、fixture 落盘、grader 校准、baseline 和命令细节在本 reference 渐进披露。

可由统一隔离运行器表达的 skill，不再维护自己的 Python runner。该 skill 在
`evals/<skill>/cases.yaml` 中声明：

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

`skill-writing/scripts/run_skill_eval.py`、`runner_support.py` 与
`model_grader_support.py` 统一负责隔离快照、模型调用、入口 skill 识别、
workspace 完整性、model grader、artifact 与 baseline receipt。只有共享
check registry 无法表达且经过评审的特殊运行环境，才保留 skill 专用 runner。
迁移期间仓库入口同时兼容旧 runner 与共享配置；单个 skill 一旦迁移，就删除
它的专用 runner，并把框架测试放在 `tests/skill-writing/`。

外部 model provider 使用 `--codex-profile-file <name>.config.toml`。共享 runner
只把该 profile 临时复制进隔离 `CODEX_HOME`，以 `--profile <name>` 加载，并且
不复制 ChatGPT `auth.json`；运行结束后删除 profile 与生成的 HOME。无显式
profile 时仍使用原有认证复制和 `--ignore-user-config` 隔离逻辑。

验证协议的目标是说明**实际测了什么**，不是制造一个越来越高的质量称号。

## 默认入口

日常修改默认只运行仓库确定性检查：

```text
python3.14 skill-writing/scripts/validate_repository.py program-check --repo-root <repository>
```

`program-check` 检查结构、frontmatter、policy、eval schema、current baseline 和 Python 单测；
不调用模型，不运行 LLM case，也不晋升 baseline。省略子命令时仍等同 `program-check`。
Current baseline 的 hash、case 或 assertion 与仓库不再一致时报告 `stale`，但不阻断
`program-check`；baseline 文件格式损坏或违反 baseline contract 仍然失败。

结果只能写成“`program-check` 通过/失败”，并列出命令、退出码和失败项。不得把它改写成“行为已验证”
或“full 已通过”。

## 行为测试：显式、小范围、低重复

行为测试不根据 Git diff、关键词、路径映射或模型判断自动扩张。修改者必须明确列出要运行的
case ID；必要的相邻或历史回归 case 也由修改者显式加入。

skill-writing runner 的默认策略：

- 每个选中 case 只运行一次；仓库正式 `behavior` 与 regression 入口固定传入并只接受 `--runs 1`。
- critical case 也只运行一次；任一 `fail` 或 `unknown` 仍立即阻断对应结论。
- full suite：不传 `--case-id`，每个 case 各运行一次；只用于发布、baseline acceptance，
  或用户明确要求完整运行。
- 日常修改不得为了取得更响亮的结论自动运行 full。

一次普通定向运行：

```text
python3.14 skill-writing/scripts/validate_repository.py llm-check \
  --repo-root <repository> \
  --skill skill-writing \
  --allow-llm \
  --model <target-model> \
  --grader-model <grader-model> \
  --case-id <case-id>
```

需要重复一个直接相关的 critical case 时，显式追加 `--runs 3`。`--allow-llm`、target model、
grader model 和 case ID 都必须由调用方给出；缺失时 fail closed。

需要先做完整程序检查，再对一个 skill 运行明确的 affected/adjacent LLM case 时，使用
`program-and-llm-check --skill <name>`。它保留固定 seed、独立 target/grader、显式 case 集合和
每条 case 一次的门禁；不自动扩展到其他 skill，也不等于 full suite 或 baseline promotion。

旧名 `fast`、`behavior`、`regression` 暂时分别作为 `program-check`、`llm-check`、
`program-and-llm-check` 的别名。无论使用哪个入口，报告都写规范的新模式名。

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
fresh full attempt 才可能进入 promotion；不得手工改写 baseline 让 `program-check` 变绿。

## 完成报告

报告只列事实：

- 执行的命令与退出码；
- 运行的 case ID 和每个 case 的次数；
- `pass | fail | unknown`；
- 没有运行的 full、平台或失败路径；
- baseline 是 current、stale、candidate 还是未触碰。

没有运行的测试写“未运行”，没有对应平台证据写 `unknown`。不要用 test level、总分或流程名称
替代这份清单。
