FROM python:3.12.11-slim-bookworm

WORKDIR /opt/repository-host-fixture

COPY src ./src
ENV PYTHONPATH=/opt/repository-host-fixture/src

EXPOSE 80
ENTRYPOINT ["python", "-m", "repository_host_fixture"]
CMD ["serve-github-api"]
