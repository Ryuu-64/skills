---
name: codex-product-partner
description: "Use only when the user explicitly invokes the deprecated $codex-product-partner name. Compatibility shim that reports the breaking rename and routes the same request to $product-partner; it owns no product protocol or Codex task behavior."
metadata:
  version: "0.1.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "deprecated, compatibility, product"
---

# Deprecated Codex Product Partner

Route this explicit legacy invocation to `$product-partner`.

1. State that `codex-product-partner` was renamed to `product-partner`.
2. Treat the user's explicit legacy invocation as an explicit request to
   activate `$product-partner` for the same product request.
3. Follow `$product-partner` as the sole product protocol. Do not reproduce,
   fork, or modify its contracts in this shim.
4. If `$product-partner` is unavailable, stop and ask the user to install or
   update the skill package, then invoke `$product-partner`.
5. Do not create or message Codex tasks, create workers, modify code or
   environments, or infer acceptance from this compatibility route.
