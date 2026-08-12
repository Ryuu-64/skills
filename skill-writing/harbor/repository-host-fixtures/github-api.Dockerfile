FROM python:3.12.11-slim-bookworm

RUN apt-get update \
    && apt-get install --yes --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/repository-host-fixture

COPY src ./src
ENV PYTHONPATH=/opt/repository-host-fixture/src

EXPOSE 80 9418
ENTRYPOINT ["python", "-m", "repository_host_fixture"]
CMD ["serve-github-api"]
