FROM ghcr.io/github/github-mcp-server@sha256:881b53d6f75f69bdbc1b5b10fc2f1361717c19054143b3a8529fb5c32061a50e AS github_mcp

FROM local/skills-harbor-codex:0.147.0

COPY --from=github_mcp /server/github-mcp-server /usr/local/bin/github-mcp-server
COPY git_transport_router.py /usr/local/bin/git
RUN chmod 0755 /usr/local/bin/git
