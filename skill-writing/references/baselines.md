# Canonical Baselines

An eval suite's runner identity is bound to its Harbor job, task set, and verifier. After a Harbor task, verifier, or case set changes, the existing baseline becomes stale by contract. Rebuild it through migration or a formal run; never edit a hash manually or promote acceptance by hand.

A baseline is a reviewable acceptance summary for an exact skill/package/eval snapshot. It is neither the case definition nor the raw trace.

An accepted baseline is a release or explicit acceptance artifact, not the default test target for daily changes. Ordinary development defaults to `check`. When behavior evidence is needed, explicitly select each case and run it once. Do not automatically run full after every change merely to preserve accepted status.

## Owner and producers

- `skill-writing` owns the baseline schema, acceptance and gate invariants, validator, and migration protocol.
- Harbor produces trial, trajectory, verifier, and reward artifacts for migrated suites. `skill_eval.py` only validates and converts those official results; it cannot alter the schema or relax the gate.
- A target skill defines only its own responsibility and behavior. It cannot declare old evidence current on its own.

## The single current record

```text
evals/<skill>/baselines/
├── current.yaml
├── latest-attempt.yaml
└── legacy/
```

- `current.yaml` is the only current-state record and may be `accepted`, `candidate`, `superseded`, or `none`.
- `latest-attempt.yaml` is the output of the shared evidence adapter. A targeted or failed run must not overwrite current acceptance.
- `legacy/` preserves pre-migration YAML/Markdown and RED evidence. It is read-only and excluded from machine summaries.
- Git history retains old current records. Do not maintain two editable current copies.

## Canonical schema

Required top-level fields:

```yaml
schema_version: 1
baseline_kind: full
acceptance: accepted
generated_at: "2026-07-29T00:00:00Z"
skill:
  name: example-skill
  version: "1.0.0"
current:
  skill_sha256: "<64 hex>"
  package_sha256: "<64 hex>"
  cases_sha256: "<64 hex>"
  case_count: 3
evidence:
  skill_sha256: "<64 hex or null>"
  package_sha256: "<64 hex or null>"
  cases_sha256: "<64 hex or null>"
runner:
  name: codex-exec
  version: "1"
  command: "codex exec --ephemeral --json"
  platform: "darwin"
  runtime: "python-3.14.6"
  model: "resolved model or explicit unknown"
  grader_model: "separately configured grader model when used"
  runs_per_case: 1
  grader_calibration_sha256: "<64 hex when a calibrated model grader is used>"
artifacts:
  run_id: "stable-run-id"
  location: "evals/example-skill/artifacts/stable-run-id"
  retention: repository-ignored
results:
  cases:
    - id: routes-example
      kind: routing
      critical: true
      result: pass
      runs: {total: 1, pass: 1, fail: 0, unknown: 0}
      assertions:
        - id: activates-example
          critical: true
          pass: 3
          fail: 0
          unknown: 0
gate:
  status: pass
  blockers: []
limitations: []
legacy_source: null
```

`baseline_contract.py` and `validate_baselines.py` must validate fields and values; unknown keys fail closed. `migrate_baselines.py` may only perform a downgrade-preserving migration of historical formats. Only `promote_baseline.py` may promote a qualified attempt.

## Acceptance invariants

`acceptance: accepted` requires all of the following:

1. `baseline_kind: full`;
2. `gate.status: pass` with no blockers;
3. evidence skill, package, and cases SHA-256 values all equal current;
4. case and assertion IDs exactly equal the current authoritative definition: the Harbor task manifest for a migrated suite, or `cases.yaml` for a suite not yet migrated;
5. every case ran independently once and every critical assertion passed;
6. every normal case passed its single run and is not below the accepted baseline;
7. the artifact has a stable run ID and its location does not use an absolute `/tmp`, drive-letter, or user-directory path;
8. target and grader configurations are recorded separately when a model grader is used; when the protocol requires calibration, its fixture hash and detailed artifact are bound.

The run must come from one frozen full-run snapshot bound to the same skill/package/cases hash, target/grader configuration, and scheduling seed. The baseline retains `runs_per_case`, runner command, artifact run ID, and location, enough to locate the acceptance summary. Finer epoch order, seeds, single-run receipts, snapshot manifests, target/grader/calibration call ledgers, and retry evidence belong to the artifact contract. Do not expand `current.yaml` merely for scheduling details. When the validator needs those details, it reads or validates the artifact instead of copying them into a second current-state record.

If any invariant is missing, downgrade acceptance to `candidate | superseded | none` and set the gate to `blocked | fail`. A total score cannot offset `unknown`.

`regression-checked` is not a canonical baseline acceptance state. Its targeted attempt, case results, and frozen artifact prove only the impact scope explicitly selected by the caller. `promote` must not write it into `current.yaml`, and it cannot be combined with historical full evidence to construct accepted status. A regression receipt may cite the current baseline as provenance, but cannot change its hash, acceptance, or gate.

## Migration

1. Move the original file into `legacy/` without changing its content.
2. The migrator reads legacy evidence and recomputes the current hash and case/assertion sets.
3. It may generate an accepted current record only when legacy records, Git ancestry, and current content together prove that no drift occurred.
4. Missing hashes, missing runs, case drift, or unparseable Markdown remain blocked. Migration is not a rerun.
5. A new behavior run writes `latest-attempt.yaml`. Update `current.yaml` only after validation succeeds.

```bash
python3.14 skill-writing/scripts/migrate_baselines.py --repo-root . --all --move-legacy
python3.14 skill-writing/scripts/validate_baselines.py --repo-root . --all
python3.14 skill-writing/scripts/promote_baseline.py --repo-root . --skill <skill-name>
```

Do not manually overwrite a stale failed baseline. After revising a grader contract, rerun or regrade the retained trace with the current runner, snapshot, and cases.
