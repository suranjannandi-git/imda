# Infrastructure (Kustomize)

`base/` holds the backend and frontend Deployments and Services, the `alembic upgrade head` migration Job,
the Ingress (`/api` is forwarded unchanged), the ConfigMap and NetworkPolicies. `overlays/staging` and
`overlays/production` pin image tags and replicas and set `ENVIRONMENT` to `staging` / `production`, which
turns docs off and enables the fail-closed startup checks.

```bash
kubectl kustomize infra/overlays/staging
kubectl apply -k infra/overlays/production   # run the migration Job first on each release
```

Secrets are never in this repository. The Deployments and the Job read `portal-secrets` through `secretKeyRef`
(keys: `database-url`, `supplier-lifecycle-credential`, `mdg-credential`, `itsm-credential`,
`official-sources-credential`, `notification-credential`). Create that Secret from the platform chosen below.
Hostnames, registry and `*.example.invalid` URLs are placeholders. The migration Job name is fixed, so delete the previous Job (or let `ttlSecondsAfterFinished` expire) before re-applying.

## Open decisions (not supplied by the source documents)

| Decision | Notes |
|---|---|
| Cloud provider | Not named; manifests are cloud-neutral. |
| Region / data residency | Not stated. |
| Managed PostgreSQL | Required with encrypted backups and point-in-time recovery; product and sizing open. NetworkPolicy assumes the database is outside the cluster on 5432. |
| Secrets platform | External secrets operator, vault or cloud secret store; must create `portal-secrets`. |
| Public edge | HTTPS/TLS, WAF and rate limits sit in front of the Ingress; product open. |
| Ingress controller | Policies assume a namespace named `ingress-nginx`. |
| Sizing | Replicas and resource requests are starting values, not capacity-tested. |
| Telemetry backend | `OTEL_EXPORTER_OTLP_ENDPOINT` is unset until a collector is chosen. |
