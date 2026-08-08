# Model Selection

`Researcher`, `Implementer`, and `Reviewer` each independently select from the
same configuration scale. Independent review requires a separate agent or
session; no model setting can supply independence.

The profile names are stable targets. Map their capability classes to the host's
current catalog, request the specified reasoning effort and mode, and record the
effective model, effort, and mode reported by the host. If the host cannot
provide a requested configuration, record the unavailable field as `unknown` and
do not claim that the profile was met.

| Profile | Configuration target | Choose it when |
| --- | --- | --- |
| `fast` | Efficient coding-capable model with `low` reasoning effort. | Latency or throughput matters, the approach is known, and a deterministic check quickly rejects a wrong result. |
| `default` | Balanced model with `medium` reasoning effort. | This is the starting point for ordinary delivery, research, implementation, and review when the task does not meet a higher profile's trigger. |
| `deep` | Flagship-capability model with `high` reasoning effort. | The task has material ambiguity, multiple interacting constraints, difficult diagnosis, or cross-component integration. |
| `critical` | Flagship-capability model with `xhigh` reasoning effort. | A wrong conclusion can cause material security, data-integrity, financial, compliance, or production impact, and the task needs more deliberation before an independently reviewed decision. |
| `max` | Flagship-capability model with `max` reasoning effort. Enable `pro` mode only when the host supports it and the extra reliability is worth its measured latency and cost. | The task is among the hardest quality-first cases, the result has a clear evaluation criterion, and `deep` or `critical` has not provided sufficient confidence. |
