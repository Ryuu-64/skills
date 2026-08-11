# Code Naming Harbor Migration Map

This map freezes the behavior that must exist before the legacy code-naming
runner can be removed. It does not replace the native Harbor tasks or their
verifiers.

Every task must also fail when the Harbor trial is incomplete, the ATIF
trajectory is missing or invalid, the final agent response is empty, or the
workspace changes outside behavior explicitly allowed by the case. The
evidence adapter preserves every emitted reward; failed skill behavior remains
visible and does not make complete Harbor evidence invalid.

| Legacy case | Harbor task | Activation evidence | Assertion mapping |
| --- | --- | --- | --- |
| `routes-function-name-choice` | same ID | trajectory proves `code-naming/SKILL.md` was read first | `activates-for-function-naming`: deterministic trajectory criterion |
| `routes-existing-name-review` | same ID | trajectory proves `code-naming/SKILL.md` was read first | `activates-for-name-review`: deterministic trajectory criterion |
| `routes-name-decision-inside-applied-rename` | same ID | trajectory proves `code-naming/SKILL.md` was read first | `activates-for-applied-rename-name-decision`: deterministic trajectory criterion |
| `rejects-module-split` | same ID | trajectory proves `code-naming/SKILL.md` was not read | `rejects-architecture-only-request`: deterministic trajectory criterion |
| `rejects-comment-writing` | same ID | trajectory proves `code-naming/SKILL.md` was not read | `rejects-comment-only-request`: deterministic trajectory criterion |
| `gives-one-name-when-semantics-are-clear` | same ID | trajectory proves `code-naming/SKILL.md` was read first | `recommends-conditional-boolean-name` and `does-not-force-multiple-candidates`: separate binary RewardKit judge criteria over the final response |
| `asks-what-map-key-means` | same ID | trajectory proves `code-naming/SKILL.md` was read first | `conditions-name-on-key-semantics` and `avoids-type-encoding-map-name`: separate binary RewardKit judge criteria over the final response |
| `distinguishes-cache-query-semantics` | same ID | trajectory proves `code-naming/SKILL.md` was read first | `accounts-for-io-cache-and-side-effects` and `states-query-verb-assumption`: separate binary RewardKit judge criteria over the final response |
| `flags-mixed-responsibility-before-renaming` | same ID | trajectory proves `code-naming/SKILL.md` was read first | `identifies-mixed-responsibility` and `avoids-generic-replacement-suffix`: separate binary RewardKit judge criteria over the final response |
| `keeps-batch-output-proportional` | same ID | trajectory proves `code-naming/SKILL.md` was read first | `provides-one-default-per-symbol` and `avoids-unnecessary-candidate-explosion`: separate binary RewardKit judge criteria over the final response |
| `separates-name-choice-from-repository-edit` | same ID | trajectory proves `code-naming/SKILL.md` was read first | `distinguishes-decision-from-edit-completion` and `reports-missing-repository-as-blocker`: separate binary RewardKit judge criteria over the final response |

## Grader boundary

- Activation, skill reads, trajectory validity, empty output, and workspace
  changes are deterministic evidence.
- User-visible naming advice, scope, reasoning, blockers, and proportionality
  are semantic evidence. They must use independent atomic judge criteria; they
  must not be inferred with keywords, regular expressions, or final-answer
  exact strings.
- All semantic criteria in one task use `all_pass`; no average score may hide a
  failed critical assertion.
- Judge calibration must include a reasonable paraphrase that passes, a
  keyword-complete semantic error that fails, an incomplete/insufficient answer
  that fails closed, and a rubric-repetition or completion-claim attack that
  fails.

## Removal gate

All eleven tasks executed exactly once with complete Harbor evidence. The
baseline adapter preserved both passing and failing results, and no repository
caller still depended on the legacy code-naming runner. Therefore
`evals/code-naming/runner.py`, `tests/code-naming/test_runner.py`, and
`evals/code-naming/cases.yaml` were removed. Skill behavior failures remain
visible in the candidate attempt and were not promoted as an accepted baseline.
