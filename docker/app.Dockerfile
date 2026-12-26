# Builds the image of the app: the page, and the API that serves it.
FROM node:22-trixie-slim@sha256:45721e27b64d8e502e2f73c1662ecc4ec1e21da6c750402cbff7b508b4e42298 AS page
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
# Vite's manifest names source files, and only the page size check reads it.
RUN npx vite build && rm -r dist/.vite

FROM ghcr.io/astral-sh/uv:0.13.6@sha256:af22a52f5eafef3d78e551599d405c02df61919d18028f0cea8eda93bc9986d0 AS uv

FROM python:3.14-slim-trixie@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 AS packages
WORKDIR /srv
COPY --from=uv /uv /usr/local/bin/uv
COPY backend/pyproject.toml backend/uv.lock ./
RUN UV_PYTHON_DOWNLOADS=never \
    uv sync --locked --no-dev --no-cache --compile-bytecode

FROM python:3.14-slim-trixie@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0
# The app installs nothing, so the image holds no installer.
RUN python -m pip uninstall --yes --root-user-action=ignore pip \
    && rm -rf /usr/local/lib/python3.14/ensurepip \
    && install -d -o 10001 -g 10001 -m 700 /data \
        /run/converter-1 /run/converter-2 /run/converter-3 /run/converter-4
WORKDIR /srv
COPY --from=packages /srv/.venv .venv
COPY backend/api/app app
# A check cannot write compiled files, so they are made here.
RUN .venv/bin/python -m compileall -q app
COPY --from=page /build/dist frontend
ENV PATH=/srv/.venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DOCGEN_DATA_DIR=/data \
    DOCGEN_FRONTEND_DIR=/srv/frontend
USER 10001:10001
EXPOSE 8000
# The access log would record file names.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--limit-concurrency", "400"]
