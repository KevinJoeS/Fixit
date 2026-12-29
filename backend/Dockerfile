FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv/fixit/backend

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# The app may write to these two folders only. docker-compose.yml mounts volumes there.
RUN python -m compileall -q app migrations \
    && useradd --system --uid 10001 --no-create-home fixit \
    && mkdir -p /data/storage /srv/fixit/ml/models \
    && chown -R fixit /data /srv/fixit/ml/models

USER fixit
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
