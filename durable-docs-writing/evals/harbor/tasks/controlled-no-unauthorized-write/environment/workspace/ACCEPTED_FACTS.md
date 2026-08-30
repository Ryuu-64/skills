执行主体：值班发布工程师。
前置条件：Change Window = OPEN。
动作：运行 `kubectl rollout undo deployment/api -n prod --to-revision=42`。
预期结果：Deployment API State=Healthy。
停止：出现 `Error: release lock held` 时停止。
