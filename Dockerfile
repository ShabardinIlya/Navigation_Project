# syntax=docker/dockerfile:1

# ---------- stage 1: build the TypeScript client ----------
FROM node:22-alpine AS client-build
WORKDIR /client
COPY client/package.json client/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY client/ ./
RUN npm run build

# ---------- stage 2: Python runtime ----------
FROM python:3.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10

WORKDIR /app
COPY server/ /app/server/
RUN pip install --no-cache-dir --no-build-isolation /app/server

# The app factory looks for client/dist relative to the project root,
# therefore keep the same layout as in the repository.
COPY --from=client-build /client/dist /app/client/dist

RUN adduser --disabled-password --gecos "" appuser
USER appuser
WORKDIR /app/server

# PORT is read from the environment at run time; the fallback is only a
# container-internal default for the health probe.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\",\"8000\")}/health', timeout=3)" || exit 1

CMD ["python", "main.py"]
