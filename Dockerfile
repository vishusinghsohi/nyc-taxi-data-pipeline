FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 taxi \
    && useradd --uid 10001 --gid 10001 --home-dir /home/taxi --create-home taxi \
    && install -d -o taxi -g taxi /app/data

FROM base AS ingestion
COPY requirements-docker.txt constraints-ingestion.txt ./
RUN pip install --no-cache-dir -c constraints-ingestion.txt -r requirements-docker.txt
COPY --chown=taxi:taxi src/ ./src/
USER taxi
CMD ["python", "-m", "src.ingest_data"]

FROM eclipse-temurin:17-jre@sha256:d5ba8a33c5ed157816c148ec3010926438430d197cd435324c9ef17fd86df75f AS java

FROM base AS processing
COPY --from=java /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk PATH="/opt/taxi/bin:/opt/java/openjdk/bin:${PATH}"
COPY requirements-docker.txt requirements-pipeline.txt constraints-pipeline.txt ./
RUN python -m venv /opt/taxi \
    && /opt/taxi/bin/pip install --no-cache-dir -c constraints-pipeline.txt -r requirements-pipeline.txt \
    && python -c "from urllib.request import urlretrieve; urlretrieve('https://repo.maven.apache.org/maven2/com/google/cloud/bigdataoss/gcs-connector/3.1.22/gcs-connector-3.1.22-shaded.jar', '/opt/gcs-connector.jar')" \
    && printf '%s  %s\n' 'ff14326bc4612d160fc102f8b7e72264e6cff26df5e3e5a9914490b178ff5c26' '/opt/gcs-connector.jar' | sha256sum --check
ENV TAXI_GCS_CONNECTOR=/opt/gcs-connector.jar
COPY --chown=taxi:taxi src/ ./src/
USER taxi
CMD ["python", "-m", "src.pipeline", "run", "--local-only"]

FROM ingestion AS legacy
CMD ["python", "src/clean_data.py"]
