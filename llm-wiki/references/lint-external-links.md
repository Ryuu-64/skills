# External Link Health

External link health 是外部 URL 腐烂与可达性检查。它应作为独立维护任务运行，不纳入日常提交门禁。

## 运行顺序

1. `source_url` health report：只检查 `sources/*.md` frontmatter 的 `source_url`，去重后输出报告，不改文件。
2. `sources/` body URL report：检查 source 正文证据 URL，排除代码块、示例、localhost 和占位域名。
3. `wiki/` evidence URL report：检查 wiki 中仍承担证据角色的外部 URL，和 review lint 的外部链接治理联动。
4. preservation pass：对高价值失效候选查 DOI、官方新位置、Wayback / archive，并记录检查日期。

## 状态分类

### healthy

- `200` / `206`
- 合理重定向到同一资源 canonical URL
- DOI / permalink 正常解析

处理：记录通过时间，可缓存。

### soft failure

- timeout
- DNS temporary failure
- TLS handshake transient error
- `429`
- `503`
- connection reset

处理：不改 wiki；下次重试。连续多次失败才升为 stale candidate。

### access restricted

- `401`
- `403`
- robots blocked
- region blocked
- login wall
- anti-bot challenge

处理：不判死链。记录为 access-restricted；必要时添加 archive/permalink 或人工确认。

### redirect / moved

- `301`
- `302`
- `307`
- `308`
- redirect chain

处理：若最终内容一致，记录 canonical 候选；不要自动替换，除非稳定多次且来源可信。

### dead candidate

- `404`
- `410`
- NXDOMAIN
- domain parking
- unrelated takeover page

处理：查 archive、DOI、官方新位置；补充 source note。只有确认替代来源后再更新 URL。

### content drift

URL 仍返回 `200`，但标题、主题、作者、版本或内容明显变了。

处理：这是语义问题，不是 HTTP link checker 能解决的。高价值 source 需要人工或 agent 抽查。

## 报告字段

每次外链健康检查应输出：

- `file`
- `url`
- `normalized_url`
- `layer`: source_frontmatter / source_body / wiki_body
- `status_class`: healthy / soft_failure / access_restricted / redirect / dead_candidate / content_drift
- `status_code`
- `final_url`
- `checked_at`
- `attempts`
- `action`: keep / retry / archive_lookup / replace_candidate / manual_review

## 修复原则

- 不自动删除失效 URL。
- 不因一次失败改 `source_url`。
- 不把 `403` / `429` 当 dead。
- 不把所有 redirect 都改成最终 URL。
- 优先补证据摘要和 archive，减少外链失效的知识损失。
- 高风险领域优先：医疗、安全、支付、运维、法律/合规。
