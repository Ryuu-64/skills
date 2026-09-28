---
name: mvp-scope
description: "Define the smallest end-to-end first release for a chosen product or feature."
metadata:
  version: "0.1.0"
  source: "Original by Ryuu"
  tags: "product, mvp, scope, prioritization"
---

# MVP Scope

## Scope Decisions

By default, the first release should support only one complete path from start to outcome. At each step, implement only the minimum needed to make that path work.

Keep anything that cannot be omitted for safety or permissions.

The following are not sufficient reasons on their own to include something in the first release:

- the current system already has it;
- other products or approaches have it;
- it may be useful later.

If missing information would produce a fundamentally different first release, ask only one question that would change the scope. Do not guess or produce a complete proposal first.

Under `Exclude`, list each item that:

- could reasonably be understood as part of the first release but is not included.

Write each item separately and clearly. Do not omit items or combine them under “other items.” Explain how the first release handles an excluded item only when excluding it would make the complete path appear not to work; do not decide for the user.

## Default Output

Return only:

```text
Include:
- <what the first release includes>

Exclude:
- <one explicitly excluded item>

Complete when:
- <an observable result produced by this path>
```

Add context only when it would change one of the scope decisions above.
