# Model Selection

Delivery Partner selects a model and reasoning effort for each Researcher,
Implementer, and Reviewer assignment.

## Reasoning effort

| Reasoning effort | Choose it when |
| --- | --- |
| `low` | The work is straightforward, latency or throughput matters, and a deterministic check can quickly reject a wrong result. |
| `medium` | Use as the balanced starting point for ordinary delivery, research, implementation, and review. |
| `high` | The work needs deeper reasoning about complex logic, assumptions, ambiguity, interacting constraints, difficult diagnosis, or cross-component integration. |
| `xhigh` | The work is especially demanding and needs more reasoning depth than `high`. |
| `max` | Reserve for the hardest quality-first work, when depth matters more than speed or token usage and the expected result and its acceptance check can be stated in advance. Use the lowest reasoning effort that produces the required result. |
