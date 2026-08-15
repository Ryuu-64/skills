# Conflict Recovery

## 原则

- 优先 `git pull --rebase`，而非 merge
- 拿不准时 `git rebase --abort`
- 不要自动选 `theirs` 或 `ours`

## 适用场景

- 多机器 / 多 Agent 同时写入
- push 被拒后需要重新同步
- rebase 期间出现文件冲突
