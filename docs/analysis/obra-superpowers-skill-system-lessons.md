# obra/superpowers Skill 体系对本仓库的启发

- **状态：** analysis / reference（暂不实施）
- **记录日期：** 2026-07-31
- **上游仓库：** [obra/superpowers](https://github.com/obra/superpowers)
- **上游分析基线：** [`44c9b2d6e889982ac18c27d05a19fefe335194e1`](https://github.com/obra/superpowers/commit/44c9b2d6e889982ac18c27d05a19fefe335194e1)（`main`，`v6.2.0-1-g44c9b2d`）
- **本仓库对照基线：** `a7cd10541531cc2d5afa696930b6a4bc403327dd`

## 结论

`obra/superpowers` 最值得本仓库学习的，不是新增或复制它的 14 个
skill，而是把已有能力串成一条容易进入、接力、恢复和收口的默认交付
路径。

本仓库已经吸收了 Superpowers 的一部分核心原则，并在职责边界、证据
分级、精确候选身份、权限隔离和 fail-closed 方面形成了更严格的协议。
未来若继续改良，优先方向应是：

1. 提供清晰的默认 workflow routing；
2. 继续压薄总编排入口，强化渐进式披露；
3. 标准化不可变的任务与审查交接包；
4. 明确修复与复审循环的断路器和裁决记录；
5. 增加跨 skill 接力、恢复和失效行为测试。

这些方向当前只是分析结论和未来设计输入，不是已批准计划，不修改现有
skill 的职责、协议、代码、测试或安装面。

## 范围与证据边界

本次分析逐个检查了上游基线中的 14 个 `SKILL.md`，并检查了相关 reviewer
prompt、调试参考、计划级状态脚本、Codex plugin manifest、README 和
v6.2.0 release notes。

本次结论能够支持：

- 上游 skill 的静态职责和协议分析；
- 上游整体 workflow 与本仓库现有 skill 的职责对照；
- 对未来 routing、文档结构、交接产物和行为验证方向的建议。

本次结论不能支持：

- 上游所有平台或插件运行已经通过；
- 上游方法在本仓库环境中的实际效果；
- 任何建议已经成为本仓库的 accepted design；
- 当前进行中的 Product/Delivery 工作因此扩展范围；
- 已获得修改、提交、安装、发布或迁移 skill 的授权。

本次没有运行上游完整跨平台测试套件。上游基线相对 `v6.2.0` 标签只多
一个 README 文档提交，因此本文按 v6.2.0 的 skill 行为进行对照，但不把
静态源码存在扩大成运行验证通过。

## 上游体系的核心结构

Superpowers 不是一组互不相关的提示词，而是一条强约束的软件交付链：

```text
检查适用 skill
  -> 需求澄清与设计
  -> 实施计划
  -> 隔离工作区
  -> TDD 实现
  -> 逐任务审查与修复
  -> 整体审查
  -> 新鲜验证
  -> 合并、PR 或保留分支
```

它的 14 个 skill 可以按职责归为五组：

| 组别 | 上游 skill | 主要职责 |
| --- | --- | --- |
| 总入口 | `using-superpowers` | 对话开始时检查并加载适用 skill |
| 设计与计划 | `brainstorming`、`writing-plans` | 澄清需求、确认设计、生成可执行计划 |
| 隔离与执行 | `using-git-worktrees`、`executing-plans`、`subagent-driven-development`、`dispatching-parallel-agents` | 建立隔离环境，串行或并行执行计划 |
| 工程质量 | `test-driven-development`、`systematic-debugging`、`requesting-code-review`、`receiving-code-review`、`verification-before-completion` | 测试先行、根因分析、审查和完成证据 |
| 收尾与元能力 | `finishing-a-development-branch`、`writing-skills` | 集成分支以及用行为测试设计 skill |

## 本仓库已经具备的对应能力

本仓库不是从零开始。多个核心思想已经存在，部分协议比上游更严格。

| 上游能力 | 本仓库对应能力 | 当前判断 |
| --- | --- | --- |
| Skill 路由与编写 | [`skill-writing`](../../skill-writing/SKILL.md) | 已吸收 routing、渐进式披露、压力案例和 skill 行为验证，并增加风险分层、逐 assertion 状态、快照哈希、语言和 portability 门禁 |
| TDD | [`tdd`](../../tdd/SKILL.md) | 已有公共接口驱动的 red-green-refactor；触发边界比上游更窄，避免普通实现请求被强制扩大成 TDD |
| 系统化调试 | [`diagnose`](../../diagnose/SKILL.md) | 已增加竞争假设、定向探针、证据等级和“诊断不等于修复授权”边界 |
| 完成前验证 | [`verification-before-completion`](../../verification-before-completion/SKILL.md) | 已直接吸收“先证据，再断言”的核心协议 |
| 固定 Writer/Reviewer 闭环 | [`codex-task-write-review-loop`](../../codex-task-write-review-loop/SKILL.md) | 已要求 Reviewer 只读、审查绑定精确 SHA、新 SHA 使旧批准失效，并限制修复轮数 |
| 通用交付编排 | [`delivery-partner`](../../delivery-partner/SKILL.md) | 已覆盖 work、attempt、claim、lease、effect、预算、Writer 所有权、恢复、审查和完成门禁 |
| 产品与交付边界 | [`product-partner`](../../product-partner/SKILL.md)、[`goal-framer`](../../goal-framer/SKILL.md) | 已把产品事实、一次性目标合约和实际交付拆成不同职责 |
| Skill 安装面治理 | [`skill-lifecycle-sync`](../../skill-lifecycle-sync/SKILL.md) | 已支持 source/installed drift、dry-run、例外保留、归档、指纹和跨平台边界 |

因此，未来不应为了名称对齐而新增 `brainstorming`、`writing-plans`、
`systematic-debugging` 等同名本地 skill。应先判断现有 skill 的职责是否
已经覆盖，再决定补 routing、补 reference、补 adapter，还是直接复用上游
plugin。

## 值得吸收的设计启发

### 1. 给工具箱增加默认交付路线

Superpowers 的优势是用户不需要先研究 skill 清单，再自己发明组合顺序。
本仓库当前 README 更接近能力目录，职责边界清楚，但没有一条面向普通
使用者的默认交付路线。

未来可以在不新增万能 skill 的前提下，为 README 或独立 workflow
reference 增加最小 routing：

```text
长期产品方向和版本化需求
  -> product-partner

一次性目标需要收敛
  -> goal-framer

方案需要挑战和取舍
  -> grill

根因未知
  -> diagnose

根因与行为已明确，并要求测试先行
  -> tdd

已接受目标需要持续交付
  -> delivery-partner

一个现有 Writer + 一个现有 Reviewer 的固定闭环
  -> codex-task-write-review-loop

准备声明完成
  -> verification-before-completion
```

这张路线只做进入条件和相邻边界，不复制各 skill 的执行细则。

### 2. 总编排入口保持薄，细则按需加载

Superpowers 通过一个较薄的总入口选择流程，再把 TDD、调试、审查、工作
区和收尾规则交给各自 skill。

本仓库的 `delivery-partner` 协议更强，但主文件仍同时承载 entry
contract、状态后端、lease、permit、topology、model policy、Writer
ownership、review gate、continuation 和 recovery。未来可以继续按
reader task 下沉细节：

- 主文件保留状态机、关键门禁、停止条件和 reference 路由；
- host transport 保持在 adapter；
- SQLite 命令和 schema 保持在 state reference；
- review package、恢复协议和能力探测分别由自己的 reference 负责；
- 不在主入口重复下游协议已经拥有的规则。

目标是降低首次加载成本，不是削弱 fail-closed 门禁。

### 3. 使用不可变文件交接降低上下文成本

Superpowers 的 `subagent-driven-development` 会把 task brief、Writer
报告、diff review package 和进度记录放到 plan-scoped 临时工作区。这样
可以减少长计划、完整 diff 和历史总结反复进入 coordinator 上下文。

本仓库未来可以标准化一个不可变交接包，至少包含：

```text
goal / scope identity
requirement and baseline identity
base SHA
target SHA or artifact digest
allowed paths and write/resource claims
commit list and diff/stat
执行过的验证命令、结果和时间
Writer 报告
Review decision and open findings
artifact hashes and resolvable locations
```

交接包必须绑定精确候选身份。候选改变后，旧包和旧 review decision 都
失效。

文件交接只能是可验证产物，不能成为第二个执行状态源。Delivery 的
authoritative backend 或宿主原生任务状态继续拥有 work、attempt、
handle、effect、lease 和 completion 状态。

### 4. 为修复与复审循环设置显式断路器

Superpowers 将每次“修复 + scoped re-review”视为一轮，并在达到上限后
要求 coordinator 对每个未解决 finding 作出显式裁决：

- Reviewer 判断错误或结论可争议；
- 问题真实但可以延期；
- 问题真实且影响下游，必须停止并报告 blocked。

本仓库已经有 worker、retry、review、cycle 和 wall-time budget，也有
无新证据停止条件。未来可进一步统一每轮记录的形状：

```text
round identity
candidate before and after
findings addressed
findings still open
new breakage
tests rerun
budget consumed
continue / defer / blocked ruling
```

不建议直接照搬上游的五轮上限。本仓库应继续按 scope、risk、预算和
证据变化决定较小的默认上限。应吸收的是“循环必须有断路器和裁决记录”，
不是具体轮数。

### 5. 从单个 skill 验证扩展到跨 skill 接力验证

本仓库已经有较强的单 skill 静态与行为验证协议。下一阶段最有信息量的
案例，是验证多个 skill 之间的边界是否在真实链路中保持：

- `diagnose` 定位根因后，未经修复授权不得直接修改业务代码；
- `diagnose` 交给 `tdd` 时，根因、行为和测试接缝必须明确；
- `tdd` 完成实现后，完成声明必须重新经过
  `verification-before-completion`；
- candidate SHA 改变后，旧 Reviewer 批准必须失效；
- 上下文压缩或 coordinator 替换后，不得重复派发已完成或可能已发生的
  side effect；
- Writer 不可恢复时，coordinator 不得因为方便而自动接管；
- review、retry 或 cycle budget 耗尽后必须停止，不能无限重试；
- dirty worktree、baseline drift、scope drift 或 critical unknown 必须
  fail closed；
- macOS、静态或单 host 证据不能冒充 Windows、多 host 或生产行为。

这些案例应保留 activation、chronological trace、逐 assertion 状态、
snapshot/package hash 和 workspace unchanged 等证据。

### 6. 优先复用上游通用能力，不主动维护 fork

工作区隔离、通用 branch finishing 等能力如果能通过已安装的
Superpowers plugin 稳定复用，优先把它视为外部依赖，而不是复制到本
仓库长期维护。

只有在以下情况出现时，才重新评估本地包装或改编：

- 上游职责与本仓库的权限或 exact-SHA 门禁冲突；
- 上游无法表达本仓库的 scope、candidate、review 或 evidence identity；
- 上游升级破坏既有 routing 或行为；
- 需要本仓库支持但上游未声明或未验证的平台；
- 重复出现且无法通过 adapter 或 reference 解决的真实失败案例。

## 不建议照搬的规则

### 全局“1% 可能就必须加载”

`using-superpowers` 要求只要存在很小可能就加载 skill。这有利于强制
纪律，但会增加误触、上下文和流程成本。本仓库继续以真实正例、近似
负例和相邻职责案例验证 routing 更合适。

### 所有创作都必须先写并提交设计

对高歧义、多组件或高风险工作，设计确认门很有价值；对小范围、机械、
可逆且需求明确的修改，强制完整 brainstorming、spec commit 和二次用户
审阅可能大于风险收益。

应按 ambiguity、scope、reversibility 和 consequence 选择设计门，不把
单一重流程变成所有任务的默认。

### 所有实现自动进入 TDD

本仓库 `tdd` 当前只在用户明确要求测试先行，或需要在编码前设计行为
覆盖时激活；根因未知时先交给 `diagnose`。这一边界应保留。

TDD 可以是高价值实现协议，但 skill routing 不应把普通验证、诊断、
配置编辑、生成文件或未经授权的候选设计自动扩大成实现工作。

### 固定五轮修复上限

上游数字来自它自己的流程与 eval。它不能直接证明五轮适合本仓库的成本、
风险和宿主模型。本仓库继续使用显式有限预算、较低安全默认和无新证据
停止条件。

### 用工作区文件替代权威协调状态

plan-scoped 文件适合保存 brief、report 和 review package，但不能替代
Codex 原生 task identity、Delivery backend、外部 effect receipt、Git
candidate identity 或 CI evidence。

## 与当前工作的关系

当前进行中的
[Product/Delivery 轻量有界执行与预算治理计划](../plan/product-delivery-bounded-execution-budget-governance.md)
继续拥有其既定范围、实施批次和验证矩阵。

本文：

- 不修改该计划；
- 不把本文建议加入 P1–P4；
- 不改变 `product-partner` 或 `delivery-partner` 当前职责；
- 不授权新 skill、新脚本、新 adapter 或新测试；
- 不要求在当前其他工作完成前启动改良。

如果未来明确恢复本文方向，应先：

1. 刷新本仓库、已安装 Superpowers plugin 和上游仓库的精确版本；
2. 用 `skill-writing` 重新判断 owner、routing、protocol 和最低验证层级；
3. 检查是否已经有新的真实失败证据，避免凭旧分析重复建设；
4. 把每项改良拆成独立 proposal，并单独取得实施授权；
5. 保留当前 Product/Delivery 计划和其他在途工作的 scope，不静默合并。

## 当前处置

**Disposition：DEFERRED / NO IMPLEMENTATION AUTHORITY**

本文作为未来设计输入保留。除非用户以后明确恢复并授权某个具体方向，
否则不创建任务、不修改 skill、不运行改良实施、不提交候选，也不把本文
建议描述成 roadmap commitment。
