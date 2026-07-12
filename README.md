# DevSecOps CI/CD Pipeline

[![CI](https://github.com/<your-username>/devsecops-cicd-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/<your-username>/devsecops-cicd-pipeline/actions/workflows/ci.yml)
[![Security](https://img.shields.io/badge/security-Trivy%20%7C%20Gitleaks%20%7C%20tfsec-critical)](.github/workflows/ci.yml)
[![SBOM](https://img.shields.io/badge/SBOM-Syft-blue)](https://github.com/anchore/syft)
[![Cosign](https://img.shields.io/badge/images-cosign--signed-brightgreen)](https://github.com/sigstore/cosign)

An end-to-end **DevSecOps** GitHub Actions pipeline for a containerized Python service: lint → test → security-scan → SBOM → build → sign → push → deploy to Kubernetes via Helm with a zero-downtime rolling update and automated rollback on failure.

Plus a small **DORA metrics** exporter that pushes deployment frequency, lead time, change failure rate, and MTTR to Prometheus.

## Why this exists

Most GitHub Actions examples I've seen stop at "build a Docker image, push it, done." Real production CI/CD:

- Scans code, dependencies, IaC, secrets, containers — **shift-left**
- Produces an SBOM per build for supply-chain auditability
- Signs images with cosign (keyless, OIDC)
- Deploys with a strategy (rolling / blue-green) and rolls back automatically when the smoke test fails
- Emits metrics so you can prove the pipeline actually is faster and safer

That's what's in here.

## Pipeline stages

```
┌──────────┐  ┌──────────┐  ┌──────────────┐  ┌──────────┐  ┌──────────────┐
│  Lint &  │→ │   Unit   │→ │   Security   │→ │  Build   │→ │  Sign & Push │
│  Format  │  │  Tests   │  │  Scans (x4)  │  │  Image   │  │   (cosign)   │
└──────────┘  └──────────┘  └──────────────┘  └──────────┘  └──────────────┘
                                                                    │
                             ┌──────────────────────────────────────┘
                             ▼
                    ┌────────────────┐  ┌──────────────┐  ┌──────────────────┐
                    │  Deploy (Helm) │→ │  Smoke Test  │→ │  Emit DORA event │
                    │  rolling update│  │  /healthz    │  │  → Prometheus    │
                    └────────────────┘  └──────────────┘  └──────────────────┘
                             │              │ (fail)
                             │              ▼
                             │      ┌──────────────┐
                             └─────▶│   Rollback   │
                                    │  helm rollback│
                                    └──────────────┘
```

## Security gates

| Tool | What it catches | Blocks merge? |
|---|---|---|
| **Ruff / Black** | Style, obvious bugs | Yes |
| **pytest + coverage** | Regressions, ≥ 80% coverage | Yes |
| **Gitleaks** | Committed secrets | Yes |
| **Trivy (fs)** | Vulnerable dependencies (Python, OS) | Yes on `HIGH`/`CRITICAL` |
| **Trivy (image)** | Vulnerable layers in the built image | Yes on `CRITICAL` |
| **tfsec** | Misconfigured Terraform (Helm chart values with hostPath, etc.) | Warning |
| **Syft** | Generates SPDX + CycloneDX SBOM | No — attach to release |
| **Cosign** | Signs image + SBOM with GitHub OIDC | Yes |

Trivy config: [`security/trivy.yaml`](security/trivy.yaml). Gitleaks rules: [`security/.gitleaks.toml`](security/.gitleaks.toml).

## Deployment strategy

- **Default: rolling update**, `maxSurge=1`, `maxUnavailable=0`. New pods must become ready before old pods terminate.
- **Smoke test** hits `/healthz` and `/readyz` through the service after rollout.
- **Auto-rollback** on smoke-test failure: `helm rollback <release> 0` (previous revision).
- **PodDisruptionBudget** ensures at least 2 replicas stay available during voluntary disruptions.

## DORA metrics

`scripts/dora-metrics.py` runs at the end of every successful deploy. It pushes 4 counters to Prometheus (via Pushgateway):

- `deploy_total{service, env}` — deployment frequency
- `deploy_lead_time_seconds{service, env}` — first commit → prod
- `deploy_failures_total{service, env}` — change failure rate numerator
- `deploy_mttr_seconds{service, env}` — for incidents flagged via a `revert:` commit prefix

Grafana dashboard: [`docs/dora-dashboard.json`](docs/dora-dashboard.json) (import into any Grafana with Prometheus).

## Local dev

```bash
# App
cd app
pip install -r requirements.txt -r requirements-dev.txt
pytest -v
uvicorn main:app --reload

# Docker
docker build -t myapp:local ./app
docker run -p 8000:8000 myapp:local

# Helm dry-run
helm template myapp ./helm/myapp --values ./helm/myapp/values.yaml
```

## Setup checklist

1. Fork or clone.
2. Set repo secrets: `KUBE_CONFIG` (base64), `PROMETHEUS_PUSHGATEWAY_URL`.
3. Enable **id-token: write** OIDC permissions (already in the workflows).
4. Push to `main` → pipeline runs → image lands in GHCR, deploy runs.

## Repository layout

```
.
├── app/                 # Python FastAPI service (deliberately small — pipeline is the point)
├── helm/myapp/          # Helm chart with sane defaults, netpols, PDB
├── security/            # Scanner configs
├── scripts/             # DORA exporter + helpers
├── .github/workflows/   # ci.yml, cd.yml, security-scheduled.yml
└── docs/                # Architecture, runbook, DORA dashboard JSON
```

## License

MIT — see [LICENSE](LICENSE).
