"""Minimal FastAPI service. The point of this repo is the pipeline, not the app.

We deliberately expose:
- /healthz  : liveness (process is up)
- /readyz   : readiness (dependencies OK)
- /metrics  : Prometheus scrape endpoint
- /         : demo endpoint
"""
from __future__ import annotations

import os
import time
from typing import Any

from fastapi import FastAPI, Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

APP_VERSION = os.getenv("APP_VERSION", "0.0.0-dev")

app = FastAPI(title="devsecops-demo", version=APP_VERSION)

REQUESTS = Counter(
    "http_requests_total", "HTTP requests", ["method", "path", "status"]
)
LATENCY = Histogram(
    "http_request_duration_seconds", "HTTP latency", ["method", "path"]
)


@app.middleware("http")
async def observability(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    LATENCY.labels(request.method, request.url.path).observe(elapsed)
    REQUESTS.labels(request.method, request.url.path, response.status_code).inc()
    return response


@app.get("/")
def root() -> dict[str, Any]:
    return {"service": "devsecops-demo", "version": APP_VERSION}


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    # In a real service: check DB, cache, downstream deps
    return {"status": "ready"}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
