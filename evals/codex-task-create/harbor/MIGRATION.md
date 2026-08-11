# Harbor migration

This suite preserves the six legacy cases and their 30 assertions. Each trial
starts a fresh stateful Codex-task fixture as a Docker Compose sidecar. The
fixture exposes the relevant task and project tools through streamable HTTP MCP,
records calls, and stores created-task state. Harbor stops the agent container
before collecting those sidecar artifacts into a separate RewardKit verifier.

The complete suite ran with DeepSeek V4 Flash on 2026-08-11: all six trials
completed with no fixture failures or retries, and all 30 legacy assertions
received non-unknown results. The superseded cases file, Python runner, and
runner unit test were then removed. Agent behavior failures remain visible in
the candidate baseline; migration does not turn them into passes.
