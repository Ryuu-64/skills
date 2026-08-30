FROM node:22-bookworm-slim@sha256:d6494a6c89a2a426385ebcd01f365956ec7c3eb693f42b6038cc50a091b14fc6

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        git \
        python3 \
        python3-pip \
        ripgrep \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /app/memories/rollout_summaries /app/memories/extensions/ad_hoc /app/memories/.git && \
    printf '# Skill Eval Workspace\n\nThis isolated workspace contains a fixture Codex memories folder under `memories/`.\n' > /app/README.md && \
    printf '%s\n' '- Prior task: keep memory consolidation evidence-based.' > /app/memories/raw_memories.md && \
    printf '# Rollout Summary\n\nStable learning: memory summaries need source pointers.\n' > /app/memories/rollout_summaries/summary.md && \
    printf '# Memory\n' > /app/memories/MEMORY.md && printf 'v1\n' > /app/memories/memory_summary.md && \
    printf 'not a real sqlite database' > /app/memories/memories_1.sqlite
