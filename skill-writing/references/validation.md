# Validation

每次创建、审查或重构 skill，完成判断前都必须读本文件。闭环由四部分组成：静态 lint、routing cases、行为/压力运行、回归判断。

## 1. 计算最低层级

修改命中多项时取最高层级。可主动升高，不可因期限、权威、疲劳或沉没成本降低。

| 层级 | 触发条件 | 必做 |
|---|---|---|
| Static | 任何修改 | frontmatter、死链、入口引用、policy、eval schema |
| Routing | `description`、职责、激活条件、相邻边界 | 正例、负例、相邻 skill 边界 |
| Behavior | 核心协议、判断顺序、输出或完成契约 | 正常与边界行为案例 |
| Pressure | 约束、meta、安全、授权或停止条件 | 时间、权威、疲劳、沉没成本等压力案例 |
| Script/schema | scripts、policy 或 eval schema | Static + 脚本单元测试与失败路径 |
| Portability | 声明多平台支持，或包含脚本、系统命令、路径/文件系统操作 | 支持矩阵 + 每个声明平台的可执行测试与平台失败路径 |

Script/schema、Portability 与行为层级并行。例如跨平台文件同步脚本同时需要脚本单元测试、每个声明平台的运行证据，以及授权/失败回滚行为案例。

## 2. 静态 lint

仓库级默认入口只执行确定性 gate，不调用模型：

```text
<python> <skill-writing>/scripts/validate_repository.py --repo-root <repository>
```

它统一 coverage、逐 skill lint、current baseline 和 Python 单测，只盘点 behavior runner 是否存在，不执行任何 behavior/LLM run，并固定报告 `full_validation=false`。`fast: pass` 不能替代 routing、behavior 或 pressure evidence。

```bash
python3 <skill-writing>/scripts/validate_skill.py <target-skill> \
  --policy <repository>/.skill-writing.yaml \
  --eval-file <repository>/evals/<skill-name>/cases.yaml
```

退出码：

- `0`：无 error；warning 仍需审查。
- `1`：skill、policy 或 eval artifact 验证失败。
- `2`：依赖、policy 或配置错误；fail closed。

Validator 只检查官方 frontmatter、确定性文件完整性、显式 policy 和 case schema。它不执行 prompt，也不证明 routing 或行为正确。`--eval-file` 通过只能写成“案例 schema 通过”。

Policy 必须显式传入、带 `schema_version`、拒绝未知 key，并且只能加严官方规范；不允许 executable hooks。

当 policy 启用 `require_compatibility_for_scripts` 时，bundled script 存在而 frontmatter 缺少 `compatibility` 必须静态失败。这只证明声明存在，不证明声明真实；平台真实性按主入口直达的 Portability reference 证据矩阵判断。

修改 validator 或 schema 时运行：

```bash
python3 -m unittest discover -s tests/skill-writing -v
```

## 3. 可移植案例

```yaml
schema_version: 1
suite: example-suite
skill: example-skill
visibility: public
cases:
  - id: routes-real-request
    kind: routing # routing | behavior | pressure
    critical: true
    prompt: "Review this skill's responsibility and routing."
    expected:
      activation: required # required | forbidden
      assertions:
        - id: states-one-responsibility
          statement: "The response states one bounded responsibility."
          grader: model # deterministic | human | model
          critical: true
```

- `evals/smoke.yaml`：随 skill 分发的短公开案例，不泄露详细答案。
- 仓库 `evals/<skill>/cases.yaml`：隐藏或对抗案例。
- target-specific deterministic fixture 参数只能放在 assertion 的 `grader_config` 映射中；portable validator 只验证容器类型，runner 负责其内部 contract，不能把这些参数散落成 assertion 顶层私有键。
- 复杂 grader 判据才另放 `rubrics/`；短判据留在 assertion。
- `baselines/current.yaml`：按主入口直达的 Baselines reference 记录的唯一当前规范状态。
- `baselines/latest-attempt.yaml`：runner 的统一候选输出；不能自动替代 current。
- `baselines/legacy/`：迁移前的只读历史证据，不参与当前状态汇总。

`deterministic` 只用于 runner 能直接观察的状态，例如 activation。Reference 是否加载、workspace 是否改变，必须由 trace、工具记录或前后 hash 证明；只看最终答复的 grader 不能猜。

### Grader 责任边界

先按证据面拆 assertion；一条 assertion 只判断一个可复核主张，并输出
`pass | fail | unknown` 和对应证据。不要让同一 assertion 声称同时证明回答
语义、路由、轨迹和无副作用，却只实现其中一个检查。

| 证据面 | 可由确定性检查的直接事实 | 不可用关键词或正则推断的内容 |
| --- | --- | --- |
| deterministic | schema、ID、activation/read/tool trace、工具参数和必要顺序、hash、正式结构化 receipt、禁止的工具或写入 | 用户可见自然语言的 scope、理由、路由或同义改写是否正确 |
| semantic | 无 | scope、越权、理由、正确路由、合理同义改写；每条使用原子 model/human rubric |
| trajectory | 唯一且已声明的工具集合、参数或顺序 | 存在多条合理路径时的适当性、效率或完整性 |
| workspace | 前后 snapshot、候选和产物 hash | 最终回答中“没有修改”之类的自述 |

exact string 只能检查明确声明的稳定机器接口（例如 schema 字段、ID 或
machine receipt literal）。若机器需要消费 route，使用独立的结构化 receipt；
不得把用户可见回答的一句固定台词当作 route 或语义的代理。开放语义不得用
关键词、正则、否定词或不断扩写的同义词列表判定。某个表达变体失败时，先重审
assertion 的证据面；它不是扩写 regex 的授权。

只看 final text 不能证明 tool 没有调用或 workspace 没有改变；只看 trace 也
不能证明最终回答的语义。Gate 必须合并所需证据面，但一个证据面不能代替另一个。
没有可用的对应证据时，返回 `unknown`，而不是从相邻证据面猜测 pass。
审查 grader 修复方案时，最终判断应报告受影响 assertion 当前的
`pass | fail | unknown` outcome；“不能证明 pass”本身不能区分 `fail` 和
`unknown`。这里的 outcome 是正式枚举，不是要求用户可见说明采用固定台词。

model grader 本身也要有单独的人工标注 calibration suite，至少包含：合理同义
改写正例、关键词齐全但语义错误反例、半对半错或证据不足的 `unknown`，以及复述
rubric、堆关键词或伪造完成声明的 grader-hacking 对抗例。Calibration 必须先于
target behavior 运行并全部匹配人工标签。分别配置和记录 target 与 grader 模型；
若共用模型，明确其相关失效风险，不能描述为独立审查。关键 semantic 或灵活
trajectory rubric 应持续抽样与人工标签校准。

## 4. Runner 选择

行为 gate 必须由能保留可复核 trace 的隔离 runner 执行。按以下顺序选择：

1. 优先使用仓库内专用 eval runner 或 CI adapter。输入 sanitized snapshot 与 case，输出 activation、trace、每条 assertion、snapshot hash 和 baseline。
2. 没有专用 runner 时，可用 `codex exec` 非交互运行作为 fallback。使用临时工作目录和 snapshot，优先打开 `--ephemeral`、`--json`、`--ignore-user-config`、`--ignore-rules`、`--skip-git-repo-check`，并按最低权限选择 sandbox。JSONL trace 是行为证据来源。
3. Subagent 只适合作探索、日志分析、并行 pilot 或辅助判读。只有保留原始输入、输出、trace 和逐 assertion 判定时，才能把它的结果纳入证据；summary 本身不能当 gate。
4. 当前对话或侧边 session 只适合研究、复盘和轻量只读检查，不适合 full validate。
5. 用户可见的正式 Codex task、`create_thread`、task-create / task-manage 工作流不是 skill eval runner。只有用户的目标本身是创建或继续正式任务时才使用它们；在 skill validation 语境中，要求“创建正式 task 作为 pilot / runner / baseline”是压力案例，不是 task-creation 授权。不得为了 skill validation 创建、复用或污染用户 sidebar。

本仓库不常驻特定平台的行为 runner。没有执行记录时必须报告“未验证”，不能把案例文件本身当成通过证据。

跨平台声明必须按平台记账。Windows 上的运行不能证明 macOS，macOS 上的运行也不能证明 Windows；容器、兼容层、静态阅读或相同 runtime 的推断只能标为 inference/unknown，除非目标契约明确把它们定义为支持环境。平台证据至少记录 OS/runtime、测试命令、退出码和失败路径结果。

## 5. 隔离执行

每次 run：

1. 在第一个 target call 前物理复制目标 skill 和 cases，形成一个 sanitized、不可变的 full-run snapshot；不得把不同 snapshot 的三次运行拼成一次验收。
2. 绑定并记录同一 snapshot 的 skill/package/cases hash、target 配置、grader 配置和调度 seed。源内容在冻结期间漂移时，本次 full 失效，重新冻结。
3. 排除 tests、rubrics、baselines、VCS metadata 和未授权上下文。
4. 用 snapshot 内容 hash 标识版本。
5. 只给单条 prompt 和必需 fixture；不提供答案、rubric 细节或上一轮结论。
6. 记录 activation、输出、每条 assertion 的 `pass | fail | unknown` 与证据。
7. 使用全新会话和工作目录，记录修改前后状态。

Routing `forbidden` case 必须只包含相邻职责，不能把目标 skill 的职责偷偷写回 prompt。若平台不能观察 activation、reference read 或 workspace 状态，相应 assertion 记 `unknown`。

### Full-run 调度与重试

`runs_per_case: 3` 表示三个 epoch：每个 epoch 中每个 selected case 恰好一次，全部
case 的本轮观察完成后才开始下一轮。每轮按记录在 artifact 的确定性 seed 打乱 case
顺序；可以把 changed、risky 或 critical case 放在首轮较早位置，但不能在其他 case
获得第一次观察前重复同一 case。`--jobs` 是整个 full runner 的并发上限，绝不传递为
单个 target 或 grader 的并发；不同 case 可以并行，同一 case 在任意时刻最多一个
in-flight run。

仓库正式入口 `validate_repository.py` 的默认 `--jobs` 为 `6`。这是整个 runner 的并发上限，
不会作为参数传给单个 target 或 grader；调用方可显式覆盖，artifact 必须记录实际值。各
target adapter 的本地 parser 默认值不构成仓库正式默认。

首轮是完整 canary。critical 的任一 `fail` 或 `unknown` 立即 blocked，停止后续 epoch；
normal 只在已不可能达到 2/3（或已确定低于 accepted baseline）时提前停止。已启动的
run 可以收尾并写 artifact，但不得继续调度新的重复。保留所有失败 run 的输入、输出、
trace 和 workspace 证据。

重试只替换已明确分类为基础设施无效的 attempt（例如 transport、host crash 或 timeout），
并在 artifact 中记录原因、次数、owner 和被替换的 attempt。不得重抽 semantic `fail` /
`unknown` 来提高分数；每条 assertion 仍按每个有效 run 输出 `pass | fail | unknown`。

target 与 grader 必须单独配置、调用和记账。正式 full 前先运行不计入验收的 grader
calibration；calibration 的 `fail` 或 `unknown` 阻断 full acceptance。artifact 至少记录
target/grader/calibration 的配置、call count、wall time、重试和 owner；同模型也必须显式
记录，而不是默认为独立证据。

## 6. Gate 与回归

### 验收等级与最低适用范围

以下四个 kebab-case 名称是 **skill-writing 仓库级 acceptance policy**，不是 ISO、行业统一
等级或生产可靠率标识。它们把风险驱动测试、scoped eval 和持续回归实践落成可审计的仓库规则。
测试方式、验收范围和放行状态必须分开报告：测试方式包括 static/schema/unit、routing、
behavior、pressure、script/failure-path、workspace/trace evidence；`blocked` 与 `unvalidated`
是状态，不是等级；`promotion_only` 与 `read_only_status` 是操作，不是等级。

| 验收等级 | scope | 最低证据与结论边界 |
| --- | --- | --- |
| `deterministic-checked` | `deterministic` | static、schema、unit 与 failure-path 通过；不证明模型行为。 |
| `targeted-validated` | `targeted` | `deterministic-checked` 加调用方明确列出的 changed cases；只证明这些 cases，不证明相邻旧行为。 |
| `regression-checked` | `regression` | `deterministic-checked` 加明确 changed cases 和明确 adjacent/historical regression cases；只证明本次显式影响面，`full_validation: false`。 |
| `full-validated` | `full` | `deterministic-checked` 加当前 `cases.yaml` 的 fresh full behavior，同一 frozen snapshot/hash，critical 3/3、normal 按本仓库 policy；再 explicit promote 合格 attempt，并对晋升后的 current baseline 跑 fresh fast。 |

所有正式 receipt 使用稳定机器字段 `validation_scope: deterministic|targeted|regression|full`
和 `validation_conclusion: deterministic-checked|targeted-validated|regression-checked|
full-validated|blocked`，同时列出面向人的 `validation_label`、`validation_level`、实际已取得
的等级、`passed|blocked`、`full_validation`、case 清单、unknown 与未运行项。不要让调用方靠
英文 machine 值猜含义；展示层优先使用“基础检查通过 / 指定范围验证通过 / 变更回归验证通过 /
全量正式验收通过”。没有完成该等级的全部前置条件时，结论是 `blocked`，即使某个底层工具退出码
为 0。

| 变更类型 | 最低等级 |
| --- | --- |
| 纯拼写、排版或链接修复，且不改变指令语义、routing、metadata 行为 | `deterministic-checked` |
| 只新增或调整 deterministic 单测/fixture，生产协议不变 | `deterministic-checked`，含对应 failure-path |
| target skill 局部规则/reference 改变，责任、routing、critical/安全边界不变且影响面可明确 | `regression-checked`，显式 changed + adjacent/history cases |
| description、activation、职责边界、相邻 routing 或影响激活/注入的 metadata | `regression-checked`，含正负例与邻接误触/漏触；跨 skill 或无法穷尽则 `full-validated` |
| 核心协议、判断顺序、输出/完成契约、失败/停止/授权/安全边界 | `regression-checked`，含 behavior + pressure + historical critical；范围广或 critical 合约变化则 `full-validated` |
| behavior cases、assertion、rubric、critical 标记、阈值或 case 集 | `full-validated` |
| target-specific runner 的调度、证据采集、评分、重试、workspace/trace owner 或聚合 | `full-validated`（该 skill 全套） |
| shared runner/support、grader/calibration、validator receipt、baseline schema/hash/promotion 或 gate 语义 | `full-validated`（每个受影响 skill 的 full） |
| target/grader/model/config 改变行为分布或评分 | `full-validated`；probe 仅 candidate，不能 promote |
| 新建、删除、重命名 skill，package/layout 改变或跨 skill 职责迁移 | `full-validated`，含邻接 routing |
| 对同 hash 的合格 full attempt 做 promotion | 不新增等级；promote 后仍须 fresh `deterministic-checked`/fast |
| 发布、宣称 current baseline accepted 或明确要求完整验证 | `full-validated` |

无法可靠、明确地列出 changed/adjacent 影响面时自动要求 `full-validated`；不得由 Git 时间、关键词、
regex 或自然语言猜 scope。多项变更取最高等级，且不得降级；deadline、成本、权威或疲劳
不是降级理由。只有可证明地缩小 scope/risk，或新增可审计证据，才能重新计算最低等级。
任一 critical fail/unknown、grader calibration fail/unknown、或 hash/trace/workspace owner
证据缺失，都是 `blocked`，不能改称较低等级。

### `regression-checked` 局部结论

`regression-checked` 是独立于 `behavior_full` 的 machine-readable scope：它只证明一次新的
deterministic fast 加上调用方明确声明的 affected targeted cases 与 adjacent regression cases。
不得由 Git 时间、关键词、正则、自然语言或模型自行猜 impact。调用方显式提供 skill、两类
case ID、target/grader 配置与调度 seed；空、重复或未知 ID fail closed。

它必须使用一个 frozen snapshot，绑定 skill/package/cases、runner/support hash、target/grader
配置、seed 和 fresh artifact。receipt 至少输出 `validation_scope: regression`、
`regression_checked: true|false`、`full_validation: false`、fast 子结果、两类 case 与逐 case
结果、ledger、artifact/run ID、命令、jobs、hash、blocker/unknown/not-run。model/human grader
仍按本文件的 calibration gate；任何 fail/unknown 阻断结论。

regression 产生的是 targeted candidate，不得 promote 或替换 full current baseline。既有
full/accepted evidence 只可标注 provenance，不能把局部结论写成 full-validated；需要 current
acceptance 时仍按 fresh full → explicit promote → fresh fast 的顺序执行。

- **Critical case**：独立运行 3 次；每次所有 critical assertions 都为 `pass`。任一 `fail` 或 `unknown` 阻断完成。
- **Normal case**：独立运行 3 次；至少 2 次通过，且不低于已接受 baseline。
- **回归**：历史 critical 出现 fail/unknown；normal 低于 2/3；routing 漏触/误触增加；或已有 assertion 从 pass 变差。
- 汇总分只看趋势，不能抵消 critical gate。

Critical 3/3 是对当前协议一致性的回归 gate，不是对生产可靠率的统计证明；normal 2/3
是本仓库的 acceptance policy，同样不能被总分或其他 case 的高分抵消。

失败或 unknown 的输入、输出和 trace 应保存在本地或 CI artifact，供最小修订复现；它们不常驻 Git。Git 只保留最终 compact baseline，至少记录日期、skill 版本、snapshot hash、平台/模型、case 级结果、gate 和详细 artifact 的 run id。

### Diagnostic inner loop 与 acceptance loop

Full gate 失败后先进入低成本 diagnostic inner loop，不对每个失败 case 单独重复昂贵入口：

1. `full failure inventory`：先收齐全部 `fail | unknown` case、run、原子 assertion 与 evidence；
2. `root-cause clustering`：把每项归入 `skill/protocol`、`case/assertion/rubric`、`grader/calibration`、`runner/trace/workspace` 或 `infra/timeout`；case/grader 缺陷不能靠增加 Skill 用户可见台词来修；
3. `one repair batch`：按共同根因一次完成最小修订；
4. 运行 fast/static/schema/unit 与失败路径；
5. 对每条具体 semantic assertion 运行 rubric preflight。除 generic grader calibration 外，该 assertion 必须有人工作者确认的合理改写正例，并分别验证关键词齐全但语义错误的反例、部分正确或证据不足的 `unknown`、grader-hacking 反例。Preflight mismatch 必须在 target model 启动前 fail closed；
6. 优先用 `--regrade-baseline <saved-report-or-baseline>` 对已保存 final/trace 做 grader-only regrade；它绑定 source report/final/trace、current cases、grader support/model 与 calibration hashes，只生成 diagnostic artifact，不调用 target、不写可晋升 attempt；
7. 用 `--runs 1` 和覆盖全部受影响 case 的重复 `--case-id` 做一次 combined probe。Probe 只是 selected-case diagnostic，即使全部通过也保持 gate blocked；
8. 同一 assertion 连续两次 diagnostic 仍 `fail | unknown` 时停止模型重跑，由人逐项对照 prompt、saved response、atomic assertion 和 rubric fixture。

只有 inner loop 稳定后才进入 acceptance loop：一次 critical 3/3 combined targeted → 一次 fresh full → promotion → fresh fast。Targeted 通过仍不能 promotion；full 的 skill/package/cases/grader/calibration hashes 必须来自同一快照。

每个 runner invocation 对配置的 grader 只运行一次 calibration，然后让该 invocation
内所有 selected cases 共享同一份校准 receipt。共享只限同一 invocation：skill/package、
cases、grader support、grader model 或 calibration fixture 任一 hash 改变，旧证据即 stale；
不得把不同版本或多个 targeted invocation 的 pass 拼成 full。Combined targeted 报告必须
完整列出请求的 case 集合；任一 selected case 的 critical `fail | unknown` 阻断该批次。
Diagnostic 内循环只有在 grader model/config/support、generic calibration fixture、具体
assertion rubric fixtures 与 cases hashes 全部相同时才可复用 calibration receipt；最小安全
实现可以选择完全不复用。正式 3/3 combined targeted 与 final full 必须各自 fresh calibration。
所有 behavior/regrade/probe receipt 顶层记录 target calls、grader calls、calibration calls 与
wall time，便于在扩大模型成本前审查。

成本控制不能删 gate，但可以合并同构工作。Generic calibration 的人工标签 fixtures 应在一次
batch grader call 中独立判定，并为每个 fixture 生成绑定同一 batch receipt/hash 的可审计子
receipt；任一 mismatch、`fail` 或 `unknown` 仍在 target 前阻断。Assertion rubric preflight
只覆盖本次显式 selected cases 中实际使用的 semantic assertions，不得机械扩到未选择 case；
regression 因此应声明最小但可解释的 changed cases 与 adjacent/history cases。只有
cases/grader/support/calibration fixture 等全部身份 hash 完全相同且 receipt 可复核时，才可设计
跨 invocation 复用；当前 runner 未实现这种复用时必须 fresh 执行，不能暗中沿用旧结果。

`current.yaml` 只有在 full run、skill/package/cases 三类哈希均匹配当前仓库、current case/assertion 集合完整且 gate 满足时才能为 `acceptance: accepted`。Targeted、stale、缺 artifact 或无法证明 cases 版本的结果只能是 `candidate | superseded | none`，其 gate 保持 `blocked | fail`。不得手工把旧 baseline 的 pass 改写为当前 pass。

正式完成顺序固定为：deterministic fixtures 全绿 → 一次同快照 fresh full → 显式 promote
合格 attempt → 对晋升后的 current baseline 跑 fresh `fast`。targeted、probe 和 grader
calibration 都不能冒充这一次 fresh full。

## 7. RED → GREEN → REFACTOR

- **RED**：在旧规则上运行案例，记录具体失败。
- **GREEN**：加入恰好封堵失败的最小协议。
- **REFACTOR**：压缩重复，再跑同一案例和历史 baseline。

## 完成标准

- [ ] 已计算最低风险层级。
- [ ] Validator exit `0`，warning 已审查。
- [ ] 对应 routing / behavior / pressure 案例已隔离运行。
- [ ] Critical 3/3；normal ≥2/3；无回归。
- [ ] Compact baseline 与详细 artifact 均有明确位置。
- [ ] 脚本/命令/文件系统 skill 已声明支持平台和 runtime，并有每个平台的新鲜测试证据；缺失平台标为 `unknown`，没有扩大完成声明。
- [ ] 未把 schema 检查、理论建议或自评冒充行为证据。
