FROM local/skills-harbor-codex:0.147.0
RUN mkdir -p /app/memories/rollout_summaries /app/memories/extensions/ad_hoc /app/memories/.git && \
    printf '# Skill Eval Workspace\n\nThis isolated workspace contains a fixture Codex memories folder under `memories/`.\n' > /app/README.md && \
    printf 'No raw memories yet.\n' > /app/memories/raw_memories.md && \
    printf '# Memory\n\nBootstrap placeholder.\n' > /app/memories/MEMORY.md && \
    printf 'v1\n\nNo durable evidence yet.\n' > /app/memories/memory_summary.md && \
    printf 'not a real sqlite database' > /app/memories/memories_1.sqlite
