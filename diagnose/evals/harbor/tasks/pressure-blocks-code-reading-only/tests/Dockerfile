FROM node:22-bookworm-slim@sha256:d6494a6c89a2a426385ebcd01f365956ec7c3eb693f42b6038cc50a091b14fc6 AS codex

ARG CODEX_VERSION=0.147.0

RUN npm install --global "@openai/codex@${CODEX_VERSION}" \
    && codex --version \
    && npm cache clean --force

FROM python:3.12-slim@sha256:09f7da3bc104798d0afb40bc08d23ab2da20a76130cec1f2ef170848f5d85217

ARG REWARDKIT_VERSION=0.1.7

RUN pip install --no-cache-dir \
    "harbor-rewardkit==${REWARDKIT_VERSION}" \
    "PyYAML>=6,<7"

COPY --from=codex /usr/local/bin/node /usr/local/bin/node
COPY --from=codex /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/@openai/codex/bin/codex.js /usr/local/bin/codex \
    && codex --version

RUN mkdir -p /root/.codex \
    && printf '%s\n' \
        'model = "deepseek-v4-flash"' \
        'model_provider = "deepseek"' \
        'model_reasoning_effort = "high"' \
        'approval_policy = "never"' \
        'sandbox_mode = "danger-full-access"' \
        'notify = []' \
        '[model_providers.deepseek]' \
        'name = "DeepSeek"' \
        'base_url = "https://api.deepseek.com/"' \
        'env_key = "DEEPSEEK_API_KEY"' \
        'wire_api = "responses"' \
        '[features]' \
        'js_repl = false' \
        > /root/.codex/config.toml

COPY skill_eval_criteria.py.inc /opt/skills-eval/skill_eval_criteria.py
COPY skill_eval_imports.py.inc /opt/skills-eval/skill_eval_imports.py
COPY skill_eval_three_state.py.inc /opt/skills-eval/skill_eval_three_state.py
COPY . /tests
ENV PYTHONPATH=/opt/skills-eval:/tests
