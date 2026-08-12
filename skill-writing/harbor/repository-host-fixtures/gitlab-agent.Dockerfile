FROM registry.gitlab.com/gitlab-org/cli@sha256:3cdae06e1aa0a491324db9a46561f929d0b7117ef7390c71a78a9b25a49c6543 AS gitlab_cli

FROM local/skills-harbor-codex:0.147.0

COPY --from=gitlab_cli /usr/bin/glab /usr/local/bin/glab
COPY gitlab-agent-config/config.yml /opt/glab-config/config.yml
COPY git_transport_router.py /usr/local/bin/git
RUN chmod 0755 /usr/local/bin/glab /usr/local/bin/git \
    && chmod 0600 /opt/glab-config/config.yml

ENV GLAB_CONFIG_DIR=/opt/glab-config
