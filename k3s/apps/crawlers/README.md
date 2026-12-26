# crawlers

Shared infrastructure for web scraping jobs: Garage (S3-compatible object storage) for raw files and PostgreSQL for structured data, JSON and vectors. Everything runs in the `crawlers` namespace.

## How it works

This folder only holds what the jobs share. The Jobs and CronJobs themselves are kept outside this repository, written and applied by hand. They run in the `crawlers` namespace and use Garage and Postgres for storage.

Every pod in the namespace gets, without declaring anything:

- access to Garage (3900), Postgres (5432), the AI model API of the [`ai`](../ai/) project (8080) and public internet addresses on any port, with the local network, the node and the Kubernetes API blocked (see [`network-policies/`](network-policies/));
- no incoming connections from other pods;
- no Kubernetes API token;
- the `ghcr-pull` Secret to pull private images from GHCR;
- default resources when it sets none (see [Resource budget](#resource-budget)).

## Creating a job

Load the `crawler-env` ConfigMap and the `crawler-credentials` Secret with `envFrom`. This example is only a reference, not a template:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: my-job
  namespace: crawlers
spec:
  schedule: "20 */6 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: main
              image: ghcr.io/<user>/my-job:0.1.0
              envFrom:
                - configMapRef:
                    name: crawler-env
                - secretRef:
                    name: crawler-credentials
```

The only technical requirements:

- **Path-style S3 addressing.** There is no per-bucket DNS name inside the cluster, so S3 clients must use path-style requests. With boto3: `Config(s3={"addressing_style": "path"})`.
- **Region `garage`.** Already set by `AWS_REGION` and `AWS_DEFAULT_REGION` in `crawler-env`. Any other region makes request signatures fail.
- **Non-root user (recommended).** Declare a numeric `USER` in the image, so the job can run with `runAsNonRoot: true` and Kubernetes can check it.

The `crawler` Postgres user is a superuser and the database starts empty, so each job creates its own tables. The default S3 key can create buckets once the manual step in [`garage/README.md`](garage/README.md#permissions-for-the-jobs) is done.

## Files

| Path | Description |
|------|-------------|
| `kustomization.yaml` | Entry point. Sets the `crawlers` namespace and common labels, includes the shared [`namespace-baseline`](../../components/namespace-baseline/) Component (default limits, default-deny and DNS rules, no API token in pods, Pod Security warnings), pins every image tag under `images` and lists the components to apply. |
| `namespace.yaml` | The `crawlers` namespace. |
| `configmap.yaml` | `crawler-env`: the Garage and Postgres addresses, region, database and user, under the variable names S3 and Postgres libraries read on their own, plus `SIE_BASE_URL`, the address of the AI model API (see [`ai`](../ai/README.md#calling-the-api)). Jobs load it with `envFrom`. |
| `serviceaccount-patch.yaml` | Adds the `ghcr-pull` image pull Secret to the namespace's `default` ServiceAccount, which the baseline already creates without an API token. Every pod in the namespace can then pull private images from GHCR without declaring it. |
| `secrets.example.yaml` | Template for the Secrets, with placeholders only. Not applied by Kustomize. |
| [`garage/`](garage/) | S3-compatible object storage. |
| [`postgres/`](postgres/) | PostgreSQL database, with pgvector. |
| [`network-policies/`](network-policies/) | Network rules that open the traffic the jobs need. |
| [`tests/`](tests/) | End-to-end smoke test Jobs. Not applied by Kustomize. |

## Rollout

Components are rolled out one at a time, checking each one before the next. `kustomization.yaml` only lists what has been rolled out so far. Each step adds its folder to `resources` and its image to `images`:

| Step | Added to `resources` | Added to `images` |
|------|----------------------|-------------------|
| 1 | `namespace.yaml` and `configmap.yaml`, with `serviceaccount-patch.yaml` under `patches` (the `namespace-baseline` Component is already in `components`) | |
| 2 | `garage` | `dxflrs/garage`, tag `v2.6.0` |
| 3 | `postgres`, then [enable pgvector](postgres/README.md#enabling-pgvector) | `pgvector/pgvector`, tag `1.0.0-pg18-trixie` |
| 4 | `network-policies` | |
| 5 | Run the smoke tests in [`tests/`](tests/) (not added to `resources`) | |

From step 1 on, the baseline's `default-deny-all` and `allow-dns` are in place, so pods in the namespace can only reach DNS. Garage and Postgres start and pass their health probes, and port-forward works, but no pod can connect to them until step 4 adds the project's own rules.

Always apply from this folder, never from a component folder on its own: image tags only exist here, so a component applied alone would run untagged images.

## Resource budget

The goal is the least RAM, CPU and disk possible, without Garage or Postgres being killed for lack of memory. No container has a CPU limit: a container at its CPU limit only gets slower, so a cap gains nothing.

| Container | CPU request | Memory request | Memory limit | Why |
|-----------|-------------|----------------|--------------|-----|
| Garage | 50m | 128Mi | 1Gi | `block_ram_buffer_max` is 64MiB and the metadata cache is the Linux page cache, which the kernel frees on its own. The limit sits well above the expected use. See [`garage/README.md`](garage/README.md). |
| Postgres | 50m | 256Mi | 1536Mi | `shared_buffers` is 128MB and `max_connections` is 50. The rest of its cache is the page cache. The limit only guards against leaks. See [`postgres/README.md`](postgres/README.md). |
| Defaults from the baseline LimitRange | 50m | 128Mi | 1Gi | For containers that set nothing, such as jobs. They also get an `ephemeral-storage` request of 64Mi and limit of 2Gi, so a job that keeps writing temporary files is evicted instead of filling the disk. See [`namespace-baseline`](../../components/namespace-baseline/README.md#default-resources). |

The LimitRange fills in each value a container leaves unset, so Garage and Postgres also get the `ephemeral-storage` defaults. Both keep their data on PVCs, which do not count toward that limit, and Postgres's `/dev/shm` is in memory, so they stay far below it.

## Secrets

| Secret | Keys | Used by |
|--------|------|---------|
| `garage-secrets` | `GARAGE_RPC_SECRET`, `GARAGE_ADMIN_TOKEN` | Garage |
| `crawler-credentials` | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `PGPASSWORD` | Jobs, with `envFrom`. Garage reads the two `AWS_*` keys as its default access key and Postgres reads `PGPASSWORD` as the `crawler` user's password, so each value lives in one place only. |
| `ghcr-pull` | `.dockerconfigjson` | Every pod in the namespace, through the `default` ServiceAccount, to pull private images from GHCR. Created with `kubectl create secret docker-registry` (see [Image pull Secret](#image-pull-secret)), so it is not in `secrets.example.yaml`. Until it exists, public images still work. |

The keys of `crawler-credentials` use the standard names that S3 and Postgres libraries read from the environment, so jobs need no extra configuration.

Generating the values:

| Key | Command | Format |
|-----|---------|--------|
| `GARAGE_RPC_SECRET` | `openssl rand -hex 32` | Must be 32 bytes, hex-encoded. |
| `GARAGE_ADMIN_TOKEN`, `AWS_SECRET_ACCESS_KEY` | `openssl rand -hex 32` | |
| `AWS_ACCESS_KEY_ID` | `echo "GK$(openssl rand -hex 16)"` | Must start with `GK`. |
| `PGPASSWORD` | `openssl rand -hex 24` | |

To create `garage-secrets` and `crawler-credentials`:

1. Paste `secrets.example.yaml` into your cluster UI or editor.
2. Replace every `REPLACE_*` value.
3. Apply it. Never save the filled-in version to disk or commit it.

`secrets.example.yaml` is not listed in `kustomization.yaml` on purpose: `kubectl apply -k` would overwrite the real Secrets with the placeholders.

### Migrating from the old Secrets

Earlier versions kept the S3 key in `garage-secrets` (`GARAGE_DEFAULT_ACCESS_KEY`, `GARAGE_DEFAULT_SECRET_KEY`) and the database password in `postgres-secrets` (`POSTGRES_PASSWORD`). If Garage or Postgres has already been started with those values, they are stored in Garage's metadata and in the database, and changing them in a Secret does not change them there.

1. Create `crawler-credentials` with the same values: `AWS_ACCESS_KEY_ID` = `GARAGE_DEFAULT_ACCESS_KEY`, `AWS_SECRET_ACCESS_KEY` = `GARAGE_DEFAULT_SECRET_KEY`, `PGPASSWORD` = `POSTGRES_PASSWORD`. With different values, the jobs' S3 key and database password no longer match.
2. Apply the project and check that Garage, Postgres and the smoke tests work.
3. Delete `postgres-secrets` and the two `GARAGE_DEFAULT_*` keys from `garage-secrets` in your cluster UI.

If neither has been started yet, just create the new Secrets from `secrets.example.yaml`.

### Image pull Secret

Create a GitHub personal access token with only the `read:packages` permission and an expiration date. Then create the Secret, replacing `<github-user>`:

```bash
read -rs GHCR_TOKEN && kubectl create secret docker-registry ghcr-pull \
  -n crawlers --docker-server=ghcr.io \
  --docker-username=<github-user> --docker-password="$GHCR_TOKEN"; unset GHCR_TOKEN
```

`read -rs` reads the token without showing it and without saving it to the shell history. While `kubectl` runs, the token is briefly visible in the machine's process list.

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
- **Shared credentials.** All jobs use the same S3 key and the `crawler` Postgres user, which is a superuser.
- **Outbound IP.** Heavy scraping can get the cluster's public IP blocked by websites.
- **Garage admin over plain HTTP.** Only reach it through port-forward, never expose it.
