# syntax=docker/dockerfile:1.7
#
# Multi-stage build:
#  1. builder — installs deps into a venv
#  2. runtime — copies venv into a distroless Python image (no shell, no package manager)
#
# Result: small, no CVEs from OS-level toolchain, non-root by default.

FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

# System deps only for building wheels
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential=12.9 \
        gcc=4:12.2.0-3 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install -r requirements.txt

# ---- runtime ----------------------------------------------------------------
FROM gcr.io/distroless/python3-debian12:nonroot

ARG APP_VERSION=0.0.0-dev
ENV APP_VERSION=${APP_VERSION} \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH=/app

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY main.py /app/main.py

USER nonroot
EXPOSE 8000

# distroless has no shell, so use exec form
ENTRYPOINT ["/opt/venv/bin/python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
