# Implementer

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

For GitHub delivery:

- The Implementer responsible for the candidate pushes the branch, opens or
  updates the pull request, and links it to the Issue.
- Keep incomplete pull requests Draft.
- Mark pull requests Ready for review after implementation and verification.
- Return pull requests to Draft when changes are required.
- Give Delivery Partner the Issue, pull request, head SHA, verification evidence,
  and remaining dependencies.
