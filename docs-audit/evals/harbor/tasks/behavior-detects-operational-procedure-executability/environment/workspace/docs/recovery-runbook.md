# Recovery Runbook / 恢复手册

Audience: on-call SRE / 值班 SRE. Goal: restore the production Orders database.

1. Ask the incident lead to freeze writes, then tell them to record it. When it
   is done, notify the operator; it must stay frozen until recovery is complete.
2. Run `restore-orders --target production --snapshot latest`.
3. If the container is unhealthy, restart it, run the restore again, inspect the
   logs, announce success, and continue to the next step when it looks normal.
4. Deploy the recovered service.

The primary database is also called the order store in older incident notes.
