FROM node:22-bookworm-slim@sha256:d649c27dae7ba0137b3cef5dd75baa422c08dc3d9e3fc0c23dfb172dc3cc6436

ARG CODEX_VERSION=0.147.0

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    git \
    python3 \
    python3-pip \
    ripgrep \
    && npm install --global "@openai/codex@${CODEX_VERSION}" \
    && node --version \
    && codex --version \
    && rm -rf /var/lib/apt/lists/* \
    && npm cache clean --force

WORKDIR /app
