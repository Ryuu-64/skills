# Delivery Partner behavior gates

The two runners keep the full `3/3` behavior standard, but do not require every
local change to start all 174 model runs.

## Gate selection

- No selector means `--gate full`.
- `--gate targeted --component NAME` selects that component plus the
  suite's sentinel cases.
- `--gate targeted --changed-path PATH` resolves the path through
  `impact-map.yaml`.
- Existing `--case-id ID` calls remain exact and targeted for backward
  compatibility.
- A core entrypoint, eval contract, runner, or unmapped path cannot be claimed
  as targeted evidence. An explicitly targeted call stops; an implicit
  changed-path call expands to full.

Examples:

```sh
PYTHONPATH=evals/delivery-partner \
python3 evals/delivery-partner/runner.py \
  --gate targeted \
  --component continuation

PYTHONPATH=evals/delivery-partner \
python3 evals/delivery-partner/work_queue_runner.py \
  --gate targeted \
  --changed-path delivery-partner/scripts/work_queue.py
```

## Staging and resume

Each selected case runs once as a canary. If any critical canary fails, the
runner writes a failed, incomplete report and does not schedule runs 2 and 3.
Passing canaries then receive the remaining repetitions.

Use an explicit artifact root to resume interrupted work:

```sh
PYTHONPATH=evals/delivery-partner \
python3 evals/delivery-partner/runner.py \
  --gate targeted \
  --component continuation \
  --artifact-root /absolute/path/to/artifacts \
  --resume
```

A run is reused only when its fingerprint and retained trace hash match. The
fingerprint binds the case, run number, eval and impact manifests, runner and
fixture code, installed skill snapshot, Codex command, and timeout. Changed or
incomplete evidence is rerun.

Progress is emitted to stderr, including stage, completed/planned runs,
non-passing runs, and reused runs. JSON baseline output remains isolated on
stdout. A targeted gate writes `targeted-baseline.yaml` under its artifact
root by default, so it cannot replace the repository's latest full baseline.
Pass `--baseline-out` only when a different candidate-report location is
intentional.
