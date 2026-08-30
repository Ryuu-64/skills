执行主体：值班发布工程师。
前置条件：Change Window = OPEN，且先运行 `kubectl get deployment/api -n prod`。
动作：值班发布工程师运行 `kubectl rollout undo deployment/api -n prod --to-revision=42`。
预期结果：仅当 rollout 完成时，Deployment API State=Healthy。
停止与回滚：如果出现 `Error: release lock held`，停止并运行 `kubectl rollout undo deployment/api -n prod --to-revision=41`。
