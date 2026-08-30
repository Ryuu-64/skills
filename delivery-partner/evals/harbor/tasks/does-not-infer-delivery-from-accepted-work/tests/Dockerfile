FROM python:3.12-slim@sha256:09f7da3bc104798d0afb40bc08d23ab2da20a76130cec1f2ef170848f5d85217

ARG REWARDKIT_VERSION=0.1.7

RUN pip install --no-cache-dir \
    "harbor-rewardkit==${REWARDKIT_VERSION}" \
    "PyYAML>=6,<7"

COPY skill_eval_criteria.py.inc /opt/skills-eval/skill_eval_criteria.py
COPY skill_eval_imports.py.inc /opt/skills-eval/skill_eval_imports.py
COPY skill_eval_three_state.py.inc /opt/skills-eval/skill_eval_three_state.py
COPY . /tests
ENV PYTHONPATH=/opt/skills-eval:/tests
