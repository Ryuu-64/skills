# Eval Runner Audit - 2026-07-26

## Scope

Audited local skill eval assets against the llm-wiki runner gates added to `[[Skill Validation Suites]]` on 2026-07-26:

- `evals/**/runner.py`
- `evals/**/cases.yaml`
- `evals/**/baselines/*`
- `tests/verification-before-completion/test_runner.py`

This is an engineering-health audit of runners and evidence assets. It does not claim any skill behavior is currently fully validated unless the corresponding runner actually completed its suite and produced a passing baseline.

## Summary

There are 17 eval suites with `cases.yaml`; only 5 have a dedicated `runner.py`.

| Suite | Runner | Cases | Coverage Shape | Audit Result |
|---|---:|---:|---|---|
| `codex-memories-maintenance` | yes | 10 | routing / behavior / pressure | good current dedicated runner |
| `docs-audit` | yes | 8 | routing / behavior / pressure | usable, with portability issues |
| `caveman` | yes | 9 | routing / behavior / pressure | usable, with portability and CLI issues |
| `verification-before-completion` | yes | 8 | routing / behavior / pressure in cases; runner is routing-only | incomplete for full validate |
| `diagnose` | yes | 12 | routing / behavior / pressure | high-risk legacy runner |
| all other suites | no | 5-13 each | cases and some baselines only | need shared runner or documented adapter |

## Remediation Status

Follow-up changes in this working tree addressed the infrastructure P1s without changing grader semantics:

- Added `evals/runner_support.py` for shared Codex command-prefix parsing, report command formatting, and cross-platform timeout cleanup.
- Added `--codex`, `--codex-command`, and `--codex-npx-version` to `caveman`, `codex-memories-maintenance`, `diagnose`, `docs-audit`, and `verification-before-completion` runners.
- Removed direct `os.killpg` calls from dedicated runner files; POSIX process-group termination now lives behind `runner_support.kill_process_tree`, with Windows falling back to `process.kill()`.
- Ported `diagnose` runner away from `/Users/larus/...`; repo, skill path, eval files, adjacent skills, auth, and artifact root now derive from the current checkout or user home and can be overridden by CLI flags.
- Normalized trace path matching so activation and unauthorized-context checks handle both macOS/POSIX slash paths and Windows backslash paths.
- Changed `codex-memories-maintenance` default Codex executable from a Windows-specific `codex.exe` path to `codex`, while keeping explicit `--codex`, `--codex-command`, and `--codex-npx-version` overrides.
- Changed `docs-audit` adjacent skill lookup to prefer repo-local skills, then user `~/.codex/skills`, then `~/.cc-switch/skills`.
- Added `tests/test_runner_support.py` to cover command-prefix parsing and timeout cleanup.

Still open:

- `verification-before-completion` remains routing-only.
- Suites without `runner.py` still need a shared runner or documented adapter.
- Historical baselines still contain machine-local artifact paths; they should remain historical evidence until replaced by fresh current-workspace baselines.

## Findings

### P1 - `diagnose` runner is not portable and should not be treated as current

Evidence:

- `evals/diagnose/runner.py:16` hardcodes `REPO = Path("/Users/larus/Documents/GitHub/ryuu64-skills")`.
- `evals/diagnose/runner.py:92` hardcodes adjacent skill source as `/Users/larus/.codex/skills`.
- `evals/diagnose/runner.py:278` hardcodes auth as `/Users/larus/.codex/auth.json`.
- `evals/diagnose/runner.py:698` loads one suite from `REPO / "diagnose/evals/smoke.yaml"`, which is not configurable through `--eval-file`.

Impact:

On the current Windows workspace, the script compiles and `--help` works, but a real run depends on a macOS developer path. Its previous baseline can remain historical evidence, but it should not support a current full-validate claim.

Recommended fix:

Port it to the newer pattern used by `codex-memories-maintenance`: derive repo from `__file__`, expose `--skill-path`, `--eval-file`, `--codex-command` / `--codex-npx-version`, use `Path.home()`, and copy adjacent skills from repo/user locations.

### P1 - POSIX-only timeout cleanup exists in runners expected to work on Windows

Evidence:

- `evals/caveman/runner.py:318` calls `os.killpg(process.pid, signal.SIGKILL)`.
- `evals/docs-audit/runner.py:438` calls `os.killpg(process.pid, signal.SIGKILL)`.
- `evals/verification-before-completion/runner.py:286` calls `os.killpg(process.pid, signal.SIGKILL)`.

Impact:

Normal successful runs may work, but timeout paths can fail on Windows before recording a clean timeout artifact. That violates the failure-explainability gate: timeout should produce a reliable failed run, not a runner exception.

Recommended fix:

Use `subprocess.run(..., timeout=...)` where possible, or wrap process-group termination in a platform helper that uses `os.killpg` only on POSIX and `process.kill()` / job-control-compatible cleanup on Windows, then drains output.

### P1 - Many suites have cases but no runnable current harness

Evidence:

Dedicated runner is absent for `code-comments`, `code-naming`, `codex-task-create`, `codex-task-manage`, `durable-context-sync`, `durable-docs-writing`, `goal-framer`, `handoff`, `improve-codebase-architecture`, `skill-writing`, `tdd`, and `zoom-out`.

Impact:

Their `cases.yaml` and baseline files are useful design and historical evidence, but they do not currently provide a self-contained full validate command. Baselines with absolute artifact paths should be treated as historical snapshots, not current reproducible gates.

Recommended fix:

Create a shared runner adapter or copy the modern runner pattern per suite. Task-management suites likely need fake native Codex task tools, not real `create_thread` calls.

### P2 - `verification-before-completion` runner is routing-only despite behavior and pressure cases

Evidence:

- Docstring says it runs clean routing activation checks.
- `evals/verification-before-completion/runner.py:156-170` filters to `kind == "routing"`.
- `evals/verification-before-completion/cases.yaml` contains 4 routing, 2 behavior, and 2 pressure cases.

Impact:

The runner is valid for routing checks, but not for full behavior validation. Any full-validate claim must rely on another runner or baseline evidence, and that adapter should be documented.

Recommended fix:

Either rename/report it explicitly as routing-only, or extend it to run behavior and pressure cases with deterministic graders and final-output artifacts.

### P2 - `caveman`, `docs-audit`, and `verification-before-completion` assume plain `codex`

Evidence:

- `evals/caveman/runner.py:285`
- `evals/docs-audit/runner.py:405`
- `evals/verification-before-completion/runner.py:259`

Impact:

They do not expose the npx fallback that fixed the recent CLI/WebSocket issue for `codex-memories-maintenance`. A runner that worked on one machine may fail on another environment where the bundled `codex` has a transport issue.

Recommended fix:

Add `--codex-command` and `--codex-npx-version` consistently, and record the resolved command in the report.

### P2 - Historical baselines contain machine-local artifact paths

Evidence:

Several baselines reference `/Users/larus/Documents/GitHub/ryuu64-skills/...` or local artifact roots. This is especially visible in `docs-audit`, `zoom-out`, and `code-naming` baselines.

Impact:

This is acceptable for historical evidence, but those files are not portable replay instructions. They should not be mistaken for current artifacts on the present workspace.

Recommended fix:

Keep historical baselines, but new baselines should include runner hash, snapshot hash, command, artifact root, and a clear `baseline_kind` / `status` that distinguishes historical from current passing gates.

## Positive Observations

`codex-memories-maintenance` is the strongest current runner:

- It derives repo paths from `__file__`.
- It supports `--codex-command` and `--codex-npx-version`.
- It creates isolated workspaces and repo-local skill snapshots.
- It builds a frontmatter skill catalog so routing can happen without preloading the target skill.
- It saves trace, stderr, final output, workspace hashes, assertions, and baseline summaries.
- It gates the formal baseline on case/run results.

It is not a reusable common framework yet, but it is adequate for this skill's current full validation.

## Recommended Order

1. Fix `diagnose` runner portability before relying on it again.
2. Add a shared cross-platform process helper and CLI prefix parser, then apply it to `caveman`, `docs-audit`, and `verification-before-completion`.
3. Decide whether `verification-before-completion` should stay routing-only or become a full runner.
4. Add a shared runner/adapter for suites that currently have cases but no runner.
5. Re-baseline only after each suite can run from the current workspace with clean artifacts.

## Verification Performed

- `python -m py_compile` passed for all 5 dedicated runners and `tests/verification-before-completion/test_runner.py`.
- `python <runner.py> --help` succeeded for all 5 dedicated runners.
- Static audit read runner source, case inventory, and baseline inventory.

Not performed:

- No full behavior suite was run during this audit.
- No runner code was changed in this audit.
