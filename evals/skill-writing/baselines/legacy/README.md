# Baseline summaries

Git 只保留小型 compact summaries：

- `phase-2-final.yaml`：最近一次隔离 pilot 的 compact summary；scope 必须明确。
- `phase-2-static.yaml`：当前变更的静态检查结果。
- `phase-3-runner-boundary.yaml`：正式 task 不得作为 skill eval runner 的 targeted pressure regression；不代表全量回归。
- `2026-07-27-language.yaml`：语言设计协议及历史 hidden suite 的完整隔离回归 compact summary。
- `2026-07-28-placement.yaml`：instruction / artifact placement 协议、历史 hidden suite 与 runner evidence cleanup 的完整隔离回归 compact summary。

逐轮输出、trace、grader 证据和中间 baseline 保存在本地或 CI artifact，并由 `../.gitignore` 排除。它们需要保留用于复现，但不常驻仓库。

行为 baseline 只适用于其 `snapshot_sha256`。文件内容改变后，它自动成为历史证据；未重跑时不得用于声明当前版本 validated。Public smoke 通过也不能冒充 hidden regression 通过。
