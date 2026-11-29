# The API image for Render (plan 10.1, task A1.4). Built from the repository root, because
# Render has no named build contexts (backend/Dockerfile takes seed/ and eval/replay/ from
# docker-compose's additional_contexts). Same layout as backend/Dockerfile: the code at /app,
# the seed at /seed and the recordings at /eval/replay, so app.config.REPO_ROOT (/) finds them.
FROM python:3.12-slim
WORKDIR /app
COPY backend/pyproject.toml ./
COPY backend/app ./app
COPY backend/alembic.ini ./
COPY backend/migrations ./migrations
RUN pip install --no-cache-dir . && useradd --system --no-create-home lamp
COPY seed /seed
COPY eval/replay /eval/replay
USER lamp
ENV PORT=8000
EXPOSE 8000
# Migrations first (plan 10.3: "the start command runs the migrations"), then one worker
# (512 MB, 0.1 CPU). Forwarded headers are read by the app itself (PROXY_HOPS), so uvicorn
# doesn't rewrite them.
CMD ["sh", "-c", "alembic upgrade heads && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
