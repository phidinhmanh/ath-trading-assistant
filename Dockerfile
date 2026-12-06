# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app \
    TMPDIR=/locks

WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

RUN groupadd --gid 10001 ath \
    && useradd --uid 10001 --gid ath --no-create-home ath \
    && mkdir -p /data /locks \
    && chown ath:ath /data /locks

# Copy only runtime code; credentials and local databases never enter the image.
COPY bot.py portfolio_margin.py ./
COPY ath/ ./ath/
COPY config/monitor-demo.json ./config/monitor-demo.json
COPY config/monitor-demo-research.json ./config/monitor-demo-research.json
COPY LICENSE NOTICE ./

USER 10001:10001
WORKDIR /data
STOPSIGNAL SIGINT
ENTRYPOINT ["python", "/app/bot.py"]
