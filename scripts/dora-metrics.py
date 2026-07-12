#!/usr/bin/env python3
"""
Push DORA metrics to Prometheus after a successful deploy.

Called from CI with:
  SERVICE, ENV, COMMIT_SHA, COMMIT_TIME, PROMETHEUS_PUSHGATEWAY_URL

Emitted metrics (labels: service, env):
  deploy_total              — counter, +1 per deploy
  deploy_lead_time_seconds  — gauge, wall-clock from commit → deploy
  deploy_failures_total     — counter, +1 when commit msg starts with "revert:"
  deploy_mttr_seconds       — gauge, time from previous failure → this restore

The exporter reads previous state from a small text file mounted from a PVC
(or from the pushgateway itself if you prefer). For CI simplicity we treat
each run as stateless and rely on Prometheus's built-in counter behavior via
the pushgateway "grouping key" (service+env).
"""
from __future__ import annotations

import os
import sys
import time
from datetime import datetime, timezone

from prometheus_client import CollectorRegistry, Counter, Gauge, push_to_gateway


def env(key: str, default: str | None = None) -> str:
    val = os.environ.get(key, default)
    if val is None:
        print(f"error: {key} not set", file=sys.stderr)
        sys.exit(1)
    return val


def main() -> int:
    service = env("SERVICE")
    environment = env("ENV")
    commit_sha = env("COMMIT_SHA")
    commit_time_iso = env("COMMIT_TIME")
    pushgateway = env("PROMETHEUS_PUSHGATEWAY_URL")

    # Lead time = now - commit time
    commit_dt = datetime.fromisoformat(commit_time_iso.replace("Z", "+00:00"))
    lead_seconds = (datetime.now(timezone.utc) - commit_dt).total_seconds()

    # Change failure: convention — commit msg starting with "revert:" implies
    # this deploy is fixing a bad release. In real life you'd wire this to your
    # incident tool (PagerDuty, Opsgenie). Here we just look at the message via
    # GITHUB_EVENT_HEAD_COMMIT_MESSAGE if set.
    msg = os.environ.get("GITHUB_EVENT_HEAD_COMMIT_MESSAGE", "").lower()
    is_restoring = msg.startswith("revert:") or "hotfix" in msg

    registry = CollectorRegistry()
    labels = ["service", "env"]

    Counter("deploy_total", "Deployments", labels, registry=registry).labels(
        service, environment
    ).inc()

    Gauge(
        "deploy_lead_time_seconds",
        "Wall-clock seconds from commit to deploy",
        labels,
        registry=registry,
    ).labels(service, environment).set(lead_seconds)

    if is_restoring:
        Counter(
            "deploy_failures_total",
            "Deploys that restored service (change failures)",
            labels,
            registry=registry,
        ).labels(service, environment).inc()
        # Rough MTTR: assumes the outage began at the previous deploy of this service.
        # Real implementation joins to your incident record. Here we emit a stub gauge
        # of 0 to keep the metric present in Prometheus.
        Gauge(
            "deploy_mttr_seconds",
            "Time from failure to restoring deploy",
            labels,
            registry=registry,
        ).labels(service, environment).set(0)

    push_to_gateway(
        pushgateway,
        job="dora",
        registry=registry,
        grouping_key={"service": service, "env": environment},
    )

    print(
        f"pushed: service={service} env={environment} commit={commit_sha[:7]} "
        f"lead={lead_seconds:.0f}s restoring={is_restoring}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
