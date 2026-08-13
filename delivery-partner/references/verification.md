# Verification

## Scope

Verification MUST be proportional to the change and its risk.

Before assigning an Implementer, Delivery Partner MUST state the required
behavior, the change boundary, and the checks that will verify the task.

During implementation, run the narrowest existing checks that demonstrate the
accepted behavior. Broaden verification only when the affected surface or an
applicable project gate requires it.

## Test Changes

Add or expand tests only when the accepted change introduces or corrects
behavior that existing tests do not cover, a confirmed risk lacks coverage, or
an applicable project gate requires it.

Each added test MUST be traceable to one of those needs.

## Complexity Reset

When test permutations grow while the accepted behavior remains small, Delivery
Partner MUST stop the expansion and re-evaluate the proposed tests against the
accepted scope.
