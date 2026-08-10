# Model Selection

`Researcher`, `Implementer`, and `Reviewer` each select a model and reasoning
effort for the assigned task.

Select from the current model catalog and request only a reasoning effort that
the selected model supports. Record the model, reasoning effort, and reasoning
mode that actually took effect. Record an unavailable or unobservable field as
`unknown`; do not claim that a requested configuration took effect.

## Reasoning effort

| Reasoning effort | Choose it when |
| --- | --- |
| `low` | The work is straightforward, latency or throughput matters, and a deterministic check can quickly reject a wrong result. |
| `medium` | Use as the balanced starting point for ordinary delivery, research, implementation, and review. |
| `high` | The work needs deeper reasoning about complex logic, assumptions, ambiguity, interacting constraints, difficult diagnosis, or cross-component integration. |
| `xhigh` | The work is especially demanding and needs more reasoning depth than `high`. |
| `max` | Reserve for the hardest quality-first work, when depth matters more than speed or token usage and the expected result and its acceptance check can be stated in advance. Use the lowest reasoning effort that produces the required result. |

## Reasoning mode

Reasoning mode selects an execution mode supported by the active interface.
Record the reasoning mode that actually took effect. For GPT-5.6 through the
Responses API, set `reasoning.mode: "pro"` to use pro mode. Pro mode applies
more model work before returning a single final answer; reported usage
aggregates the tokens from that work.
