# Code Naming Harbor Eval

Run from the repository root with Harbor 0.21.0. The Codex agent can use an
existing Codex login by setting `CODEX_FORCE_AUTH_JSON=1`. Semantic verifiers
use the API key stored in the local DeepSeek Codex profile; do not commit it or
put it in a command argument.

Build the pinned local images once:

```powershell
docker build -t local/skills-harbor-codex:0.147.0 `
  -f skill-writing/harbor/codex-agent/Dockerfile .
docker build -t local/skills-harbor-rewardkit:0.1.7 `
  -f skill-writing/harbor/rewardkit/Dockerfile .
```

Then load the DeepSeek key into the process environment and use the repository
entry point. It starts Harbor and records the result as repository evidence:

```powershell
$env:PYTHONUTF8 = "1"
$env:CODEX_FORCE_AUTH_JSON = "1"
C:\Workspace\runtimes\python-3.14.6\python.exe `
  skill-writing/scripts/skill_eval.py run `
  --repo-root . `
  --skill code-naming `
  --allow-llm `
  --full
```

The job runs every selected code-naming task once. Codex receives
`code-naming`, `improve-codebase-architecture`, and `source-code-comments` together so
the routing cases do not reveal the expected role. Separate verifiers use
`harbor-rewardkit==0.1.7` for deterministic ATIF checks. Semantic criteria use
RewardKit's Codex agent judge with `deepseek-v4-flash`; the verifier image
contains the pinned Codex runtime so a trial does not reinstall it. Codex runs
without its nested filesystem sandbox because Harbor already isolates it in a
separate verifier container. Do not run this verifier image as privileged or
mount the Docker socket or host credentials into it. Every task aggregates its
atomic dimensions with `all_pass`.

After the run, `skill_eval.py` reports Harbor evidence and skill behavior as
separate fields. A failed skill assertion remains a valid candidate attempt but
cannot be accepted as a passing baseline.
