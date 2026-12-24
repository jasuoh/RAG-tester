FROM node:24-slim AS page
WORKDIR /page
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM astral/uv:0.11 AS uv

FROM ubuntu:24.04
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential ca-certificates git make python3 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=uv /uv /uvx /usr/local/bin/
WORKDIR /tester/app
COPY backend/pyproject.toml backend/uv.lock backend/README.md* ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache --python /usr/bin/python3
COPY backend/src ./src
RUN uv sync --frozen --no-dev --no-editable --no-cache --python /usr/bin/python3
COPY --from=page /page/dist /tester/page
ENV PATH=/tester/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    HOME=/tester/storage/home \
    TMPDIR=/tester/storage/tmp \
    USER=student \
    TESTER_PROJECT=/student/project \
    TESTER_DATA=/tester/data \
    TESTER_STORAGE=/tester/storage \
    TESTER_DATABASE=/tester/storage/database/tester.db \
    TESTER_REPORTS=/tester/reports \
    TESTER_PAGE=/tester/page
