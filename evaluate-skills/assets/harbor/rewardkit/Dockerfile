FROM local/skills-harbor-codex:0.147.0 AS codex

FROM python:3.12-slim@sha256:09f7da3bc104798d0afb40bc08d23ab2da20a76130cec1f2ef170848f5d85217

RUN pip install --no-cache-dir harbor-rewardkit==0.1.7 "PyYAML>=6,<7"

COPY --from=codex /usr/local/bin/node /usr/local/bin/node
COPY --from=codex /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/@openai/codex/bin/codex.js /usr/local/bin/codex \
    && codex --version

COPY evaluate-skills/assets/harbor/rewardkit/skill_eval_criteria.py /opt/skills-eval/skill_eval_criteria.py
COPY evaluate-skills/assets/harbor/rewardkit/skill_eval_imports.py /opt/skills-eval/skill_eval_imports.py
COPY evaluate-skills/assets/harbor/rewardkit/skill_eval_three_state.py /opt/skills-eval/skill_eval_three_state.py
COPY evaluate-skills/assets/harbor/rewardkit/codex-config.toml /root/.codex/config.toml
ENV PYTHONPATH=/opt/skills-eval
