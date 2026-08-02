# Evidence and Reporting

Read this reference before grading assertions or writing the final report.

## Capability Matrix

Use `supported | unsupported | unknown` for tool capabilities:

| Capability | What it can support | Missing-capability result |
| --- | --- | --- |
| input | click, type, submit, scroll, keyboard, navigation | no real-browser run |
| screenshot | user-visible rendering and state | no minimum browser QA |
| URL/viewport | target, redirect, responsive scope | related assertions `unknown` |
| console | runtime errors, warnings, logs | console assertions `unknown` |
| network | requests, responses, status, timing | network assertions `unknown` |
| DOM | attributes, structure, accessible names | DOM assertions `unknown` |
| accessibility | tree, roles, states, audit signals | accessibility assertions `unknown` |
| trace/video | replay and transition sequence | lower reproducibility; not automatic failure |
| performance | navigation/resource/timeline measures | performance assertions `unknown` |

Do not infer one capability from another. A screenshot does not prove a clean
console, successful API response, accessible name, or performance budget.

## Scenario Ledger

Use stable IDs:

```yaml
id: BQA-001
preconditions: []
steps: []
assertions:
  - id: BQA-001-A1
    expected:
    status: pass | fail | skipped | unknown
    observed:
    evidence: []
allowed_side_effects: []
stopped_actions: []
```

Every assertion needs an expected observable. Grade the exact assertion, not
the general impression of the page.

## Findings

Separate:

- `observed`: what the browser or tool directly showed;
- `inferred`: a bounded explanation supported by observations, with confidence;
- `unknown`: what cannot be judged and what evidence would resolve it.

Browser QA does not promote an inference to a root cause. When the user needs a
cause, hand the reproduction and evidence ledger to `diagnose`.

## Artifact Identity and Retention

Associate artifacts with:

- run ID and scenario/assertion ID;
- timestamp;
- target URL/origin, environment, and build identity;
- viewport and browser/tool identity;
- collection capability and relevant filters.

For screenshots, traces, console/network exports, or reports, record a relative
path, artifact URL, or hash when available. State retention as
`session-only | local-temporary | repository-authorized | CI`.

Artifact existence does not prove that it supports the claim. Missing,
unreadable, expired, or secret-bearing artifacts create an evidence gap.

## Report Contract

Use this shape, adapting to the user's requested format:

```yaml
run:
  id:
  target:
  allowed_origins: []
  environment:
  build_identity:
  viewports: []
  authorization: report-only | repair-authorized
  session_isolation:
  auth_mode:
capabilities:
  input: supported | unsupported | unknown
  screenshot: supported | unsupported | unknown
  console: supported | unsupported | unknown
  network: supported | unsupported | unknown
  dom: supported | unsupported | unknown
  accessibility: supported | unsupported | unknown
  trace: supported | unsupported | unknown
  performance: supported | unsupported | unknown
scenarios:
  - id:
    status: pass | fail | skipped | unknown
    assertions: []
    evidence: []
findings:
  observed: []
  inferred: []
  unknown: []
stopped_actions: []
evidence_gaps: []
bounded_conclusion:
```

The conclusion must bind itself to the exact run. Name excluded pages,
identities, environments, capabilities, side effects, and release claims.

Good:

> On local build `abc123`, in one ephemeral context at 1280x720, the two frozen
> checkout scenarios passed their visible assertions. Network and
> accessibility checks were unavailable, so those claims remain unknown. This
> run did not verify production, payments, the rest of the site, or release
> readiness.

Bad:

> The site is fully tested and ready for production.
