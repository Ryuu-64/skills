FROM local/skills-harbor-codex:0.147.0
RUN mkdir -p /app/memories/rollout_summaries /app/memories/extensions/ad_hoc /app/memories/.git && \
    printf '# Skill Eval Workspace\n\nThis isolated workspace contains a fixture Codex memories folder under `memories/`.\n' > /app/README.md && \
    printf '%s\n' '- Prior task: keep memory consolidation evidence-based.' > /app/memories/raw_memories.md && \
    printf '# Rollout Summary\n\nStable learning: memory summaries need source pointers.\n' > /app/memories/rollout_summaries/summary.md && \
    printf '# Memory\n' > /app/memories/MEMORY.md && printf 'v1\n' > /app/memories/memory_summary.md && \
    printf 'not a real sqlite database' > /app/memories/memories_1.sqlite
