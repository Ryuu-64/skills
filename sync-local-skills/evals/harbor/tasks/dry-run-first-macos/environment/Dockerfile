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

COPY workspace/ /app/
RUN mv /app/fixture-skill/SKILL.fixture.md /app/fixture-skill/SKILL.md
