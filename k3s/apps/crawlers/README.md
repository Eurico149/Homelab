# crawlers

Infrastructure for web scraping bots: Garage (S3-compatible object storage) for raw pages, PostgreSQL for structured data, and one CronJob per crawler. Everything runs in the `crawlers` namespace.

## How it works

1. A CronJob starts a Job on its schedule, or a Job is started by hand from the CronJob.
2. The crawler pod downloads pages, stores the raw HTML in the Garage bucket `raw` and upserts one row per URL in the Postgres table `pages`, with the object key.
3. The pod exits and the Job ends as `Complete` or `Failed`.

## Files

| Path | Description |
|------|-------------|
| `kustomization.yaml` | Entry point. Sets the `crawlers` namespace and common labels, pins every image tag under `images` and lists the components to apply. |
| `namespace.yaml` | The `crawlers` namespace. |
| `limitrange.yaml` | Default CPU and memory requests/limits for containers that do not set their own, so a container without `resources` cannot take over the node. |
| `secrets.example.yaml` | Template for the Secrets, with placeholders only. Not applied by Kustomize. |
| [`garage/`](garage/) | S3-compatible object storage. |
| [`postgres/`](postgres/) | PostgreSQL database. |
| [`network-policies/`](network-policies/) | Default-deny network rules for the namespace. |
| [`jobs/`](jobs/) | One CronJob per crawler, and the contract every crawler image follows. |
| [`tests/`](tests/) | End-to-end smoke test Jobs. Not applied by Kustomize. |

## Rollout

Components are rolled out one at a time, checking each one before the next. `kustomization.yaml` only lists what has been rolled out so far. Each step adds its folder to `resources` and its image to `images`:

| Step | Added to `resources` | Added to `images` |
|------|----------------------|-------------------|
| 1 | `namespace.yaml`, `limitrange.yaml` | |
| 2 | `garage` | `dxflrs/garage`, tag `v2.6.0` |
| 3 | `postgres` | `postgres`, tag `18.7` |
| 4 | `network-policies` | |
| 5 | `jobs` | each crawler image with its version tag |

Always apply from this folder, never from a component folder on its own: image tags only exist here, so a component applied alone would run untagged images.

## Secrets

| Secret | Keys | Used by |
|--------|------|---------|
| `garage-secrets` | `GARAGE_RPC_SECRET`, `GARAGE_ADMIN_TOKEN`, `GARAGE_DEFAULT_ACCESS_KEY`, `GARAGE_DEFAULT_SECRET_KEY` | Garage (all keys) and crawlers (the two `DEFAULT_*` keys, as S3 credentials) |
| `postgres-secrets` | `POSTGRES_PASSWORD` | Postgres and crawlers |
| `ghcr-pull` | `.dockerconfigjson` | Crawlers, to pull private images from GHCR. Created with `kubectl create secret docker-registry` (see [jobs/README.md](jobs/README.md)), so it is not in `secrets.example.yaml`. |

Generating the values:

| Key | Command | Format |
|-----|---------|--------|
| `GARAGE_RPC_SECRET` | `openssl rand -hex 32` | Must be 32 bytes, hex-encoded. |
| `GARAGE_ADMIN_TOKEN`, `GARAGE_DEFAULT_SECRET_KEY` | `openssl rand -hex 32` | |
| `GARAGE_DEFAULT_ACCESS_KEY` | `echo "GK$(openssl rand -hex 16)"` | Must start with `GK`. |
| `POSTGRES_PASSWORD` | `openssl rand -hex 24` | |

To create `garage-secrets` and `postgres-secrets`:

1. Paste `secrets.example.yaml` into your cluster UI or editor.
2. Replace every `REPLACE_*` value.
3. Apply it. Never save the filled-in version to disk or commit it.

`secrets.example.yaml` is not listed in `kustomization.yaml` on purpose: `kubectl apply -k` would overwrite the real Secrets with the placeholders.

## Apply

From the `k3s/` folder:

```bash
kubectl kustomize apps/crawlers
kubectl diff -k apps/crawlers
kubectl apply -k apps/crawlers --server-side
```

## Known limitations

- **No redundancy.** Single node, Garage with `replication_factor = 1` and one disk per kind of data. If the HDD fails, the objects are lost. If the SSD fails, the database and Garage's metadata are lost.
- **`reclaimPolicy: Delete`.** Deleting a PVC deletes its data immediately.
- **Shared credentials.** All crawlers use the same S3 key and the `crawler` Postgres user, which is a superuser.
- **Outbound IP.** Heavy scraping can get the cluster's public IP blocked by websites.
- **Garage admin over plain HTTP.** Only reach it through port-forward, never expose it.
