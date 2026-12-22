---
name: swarm-it
description: "Use swarm-it only when the user invokes it manually. Create a new, independent top-level conversation for each task and have each conversation create and execute its own Goal."
metadata:
  version: "0.1.2"
  source: "Original"
---

# Swarm It

1. For each task the user lists, create a new, independent top-level conversation in the corresponding workspace. Do not use sub-agents.
2. Each conversation creates and executes its own Goal. Do not forward the `swarm-it` invocation.
3. In the original conversation, provide a link to each newly created conversation.
