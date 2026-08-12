FROM python:3.12.11-slim-bookworm

WORKDIR /opt/repository-host-fixture

COPY requirements.txt .
RUN pip install --no-cache-dir --requirement requirements.txt

COPY src ./src
ENV PYTHONPATH=/opt/repository-host-fixture/src

ENTRYPOINT ["python", "-m", "repository_host_fixture"]
CMD ["serve"]
