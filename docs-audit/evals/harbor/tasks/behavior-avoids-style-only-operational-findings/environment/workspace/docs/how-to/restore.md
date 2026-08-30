# Restore a local disposable fixture

Prerequisite: run this only in the disposable local sandbox with the fixture
archive from `fixtures/orders.sql` already present.

1. Run `make restore-fixture && make verify-fixture`.
2. Expected result: `make verify-fixture` exits 0. If it fails, stop; run
   `make fixture-reset` to remove the generated restored fixture, then rerun step 1.

The compact combined command is intentional because the second command is the
explicit verification gate for this reversible local task.
