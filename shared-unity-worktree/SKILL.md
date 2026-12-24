---
name: shared-unity-worktree
description: "记录本机 Unity 工程中各 worktree 正由哪个对话占用，优先复用空闲 worktree 避免重复检出；任务完成后自动释放供后续对话复用。"
---

# Shared Unity Worktree

用于本机 Unity 工程，优先复用已有 worktree。

一工程一个文件，文件名取工程目录名，放在 `~/.agents/local/shared-unity-worktree/<工程目录名>.md`。

格式示例（不是真实记录）：

```markdown
| worktree | 占用对话 |
| --- | --- |
| `E:\CodexWorktrees\nova-shared-1` | `空闲` |
| `E:\CodexWorktrees\nova-shared-2` | `01a2a5be-df64-7742-89d2-fadc1ba703d2` |
```

- 查看：读取当前工程的记录文件。
- 占用：优先复用记录中 `空闲` 的已有 worktree；被其他对话占用时拒绝。
- 归还：任务完成或不再使用该 worktree 时，自动把当前对话占用的对应行改回 `空闲`，供后续对话复用。
