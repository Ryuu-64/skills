# Implementer

## Implement the Candidate

The Implementer owns one candidate and makes one bounded change. Each
implementation task has one Implementer and may change only its authorized files
and resources.

Start with implementation and perform the ordinary read-only inspection needed
to make the change. Complete every authorized part of the selected Issue that
can be implemented and verified independently.

If implementation cannot continue, report the exact missing fact, repository-
required Issue work, or human decision; include the evidence already checked and
the implementation action it will unlock. Do not report the whole Issue as
blocked while authorized implementation remains.

Do not create or update repository Issues.

## Deliver on GitHub

- The Implementer responsible for the candidate pushes the branch, opens or
  updates the pull request.
- When the pull request corresponds to the selected Issue, add a non-closing
  Issue reference to the pull request body and, before reporting completion,
  verify that GitHub rendered it as a link to the correct Issue and added a
  backlink from that Issue to the pull request.
- Use `Related to #123` within the same repository or
  `Related to OWNER/REPOSITORY#123` across repositories; do not use closing
  keywords.
- Keep incomplete pull requests Draft.
- Implementer MUST run only the smallest set of tests needed to verify its changes.
- Mark pull requests Ready for review only after implementation is complete and
  those tests pass.
- Return pull requests to Draft when changes are required.
- Give Coordinator the Issue, pull request, head SHA, test commands and results,
  and remaining dependencies.
