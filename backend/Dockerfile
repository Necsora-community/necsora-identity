FROM node:22-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim AS build
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend ./backend
WORKDIR /app/backend
RUN pip install --no-cache-dir --prefix=/install ".[otel]"

FROM python:3.12-slim
RUN useradd --create-home --uid 10001 app
COPY --from=build /install /usr/local
COPY LICENSE NOTICE /licenses/
COPY --from=frontend /app/frontend/dist /app/frontend
USER app
ARG GIT_COMMIT=unknown
ENV PORT=8080 \
    NECSORA_IDENTITY_FRONTEND_DIR=/app/frontend \
    GIT_COMMIT=${GIT_COMMIT} \
    PYTHONUNBUFFERED=1
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/health')"
CMD ["sh", "-c", "exec uvicorn necsora_identity.main:build_app --factory --host 0.0.0.0 --port ${PORT}"]
