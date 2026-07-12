# Runbook

## Deploy failed — image built, rollout stuck

```bash
kubectl -n apps rollout status deploy/myapp --timeout=2m
kubectl -n apps describe pod -l app.kubernetes.io/name=myapp
kubectl -n apps logs -l app.kubernetes.io/name=myapp --tail=200
```

Common causes:
- `readyz` failing → new image can't reach a downstream. Check secrets / configmap diff.
- ImagePullBackOff → signature verification failed. Cosign verify locally with the same identity.
- PDB blocking eviction → an old ReplicaSet is stuck; delete the offending pod manually.

The `--atomic` flag on `helm upgrade` means Helm has already rolled back if the deploy failed. Verify with:
```bash
helm history myapp -n apps
```

## Rollback manually

```bash
helm rollback myapp -n apps <revision>
```

## An image was flagged by the nightly Trivy scan

1. GitHub issue is opened automatically with SARIF details.
2. Bump the affected dep in `app/requirements.txt`.
3. If it's a base-image CVE, base image is `gcr.io/distroless/python3-debian12:nonroot` — refresh by rebuilding (`docker build --pull`).
4. Merge → new signed image ships → old image is deprecated in GHCR after 30d retention.

## DORA numbers look off

The exporter is stateless. If deploy_total isn't incrementing, check:
- `PROMETHEUS_PUSHGATEWAY_URL` secret is set
- Pushgateway is reachable from GitHub Actions runners (public URL or self-hosted runner in-cluster)
- Grouping key matches Grafana dashboard filters (`service`, `env`)
