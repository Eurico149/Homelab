# jobs

One CronJob per crawler. Everything the crawlers have in common lives in one patch, so each crawler's file only holds its name, schedule, name label and image.

## Files

| File | Description |
|------|-------------|
| `kustomization.yaml` | Lists the ConfigMap and the crawlers, adds the `app.kubernetes.io/component: crawler` label to their metadata and applies `crawler-defaults-patch.yaml` to every CronJob in the folder. |
| `configmap.yaml` | `crawler-env`: the shared environment variables that are not secret (S3 endpoint, bucket and region, Postgres host, port, database and user). |
| `crawler-defaults-patch.yaml` | Strategic merge patch with the settings every crawler shares (listed below). Its `metadata.name` is ignored: the patch is applied to every CronJob through `target`. |
| `example-crawler.yaml` | Template for a crawler. Copy it for each new one. |

`crawler-env` is a plain ConfigMap, not a `configMapGenerator` one, so its name has no hash suffix. Every run starts a new pod that reads the current values, and the smoke tests in [`../tests/`](../tests/), which do not go through Kustomize, can reference it by name.

## Shared settings

Set by `crawler-defaults-patch.yaml` on every CronJob:

- **Schedule policy.** Schedules use the `America/Recife` time zone (`timeZone`). Never two runs at once (`concurrencyPolicy: Forbid`). A run that cannot start within 5 minutes of its time is skipped (`startingDeadlineSeconds`).
- **Limits per run.** A failed run is retried up to 2 times (`backoffLimit`) and a stuck run is killed after 1 hour (`activeDeadlineSeconds`). The last 3 successful and 3 failed Jobs are kept.
- **Network access.** The pod is labeled `app.kubernetes.io/component: crawler`, which is what the NetworkPolicies use to let it reach Garage, Postgres and the internet. Without it, the pod can only reach DNS.
- **Environment.** The shared variables come from `crawler-env`, the S3 and Postgres credentials from `garage-secrets` and `postgres-secrets`, and `CRAWLER_NAME` from the pod's `app.kubernetes.io/name` label.
- **Resources.** Requests 100m CPU / 128Mi, limits 1 CPU / 512Mi.
- **Hardening.** Runs as UID/GID 1000, non-root, with all capabilities dropped and the default seccomp profile.
- **Private image.** Pulled from GHCR with the `ghcr-pull` Secret.

The patch merges into the container named `crawler`. A crawler whose container has another name would end up with a second, broken container.

## Adding a crawler

1. Copy `example-crawler.yaml` to `<crawler>.yaml`.
2. Change `metadata.name`, both `app.kubernetes.io/name` labels (CronJob and pod template), the `schedule` and the `image`. The name label becomes `CRAWLER_NAME`, so keep it equal to the CronJob name. Keep the container name `crawler`.
3. Add the image and its version tag to `images` in [`../kustomization.yaml`](../kustomization.yaml).
4. List the file under `resources` in `kustomization.yaml`.
5. Keep `suspend: true` for the first rollout. Start one run by hand (create a Job from the CronJob, which works even while suspended), check the logs, the object in the `raw` bucket and the row in `pages`, then set `suspend: false` in the repo and apply.

Extra variables for one crawler can go in its own file, under the container's `env`. The list is merged by `name`, so the patch keeps them.

## Changing a shared setting for one crawler

The patch overwrites the fields it sets. If a crawler's own file sets one of them, such as `activeDeadlineSeconds` or `resources`, the default silently replaces it. To change one of these fields for a single crawler:

1. Create `<crawler>-patch.yaml` with only that field:

   ```yaml
   apiVersion: batch/v1
   kind: CronJob
   metadata:
     name: <crawler>
   spec:
     jobTemplate:
       spec:
         activeDeadlineSeconds: 7200
   ```

2. List it under `patches` after `crawler-defaults-patch.yaml`. Patches are applied in order, so the last one wins:

   ```yaml
   patches:
     - path: crawler-defaults-patch.yaml
       target:
         kind: CronJob
     - path: <crawler>-patch.yaml
       target:
         kind: CronJob
         name: <crawler>
   ```

## Image pull Secret

Create a GitHub personal access token with only the `read:packages` permission and an expiration date. Then create the Secret, replacing `<github-user>`:

```bash
read -rs GHCR_TOKEN && kubectl create secret docker-registry ghcr-pull \
  -n crawlers --docker-server=ghcr.io \
  --docker-username=<github-user> --docker-password="$GHCR_TOKEN"; unset GHCR_TOKEN
```

`read -rs` reads the token without showing it and without saving it to the shell history. While `kubectl` runs, the token is briefly visible in the machine's process list.

## Crawler contract

Every crawler is a container image that follows these rules.

### Environment variables

| Variable | Value | Use |
|----------|-------|-----|
| `CRAWLER_NAME` | the pod's `app.kubernetes.io/name` label (the CronJob name) | Object key prefix and value of the `crawler` column. |
| `S3_BUCKET` | `raw` | Garage bucket. |
| `AWS_ENDPOINT_URL` | `http://garage:3900` | S3 endpoint. |
| `AWS_REGION`, `AWS_DEFAULT_REGION` | `garage` | Must be `garage`, otherwise request signatures fail. |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | from `garage-secrets` | S3 credentials. |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` | `postgres`, `5432`, `crawler`, `crawler`, from `postgres-secrets` | Standard libpq variables, read by `psycopg` with no extra configuration. |

### S3

- Pass the endpoint explicitly and use path-style addressing. With boto3: `boto3.client("s3", endpoint_url=os.environ["AWS_ENDPOINT_URL"], config=Config(s3={"addressing_style": "path"}))`.
- Object key format: `<CRAWLER_NAME>/<YYYY>/<MM>/<DD>/<md5(url)>.html.gz`, with the HTML gzip-compressed and `ContentType` set.

### Postgres

One row per crawler and URL in the `pages` table, written with an upsert:

```sql
INSERT INTO pages (crawler, url, object_key, status_code, data)
VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (crawler, url_hash) DO UPDATE
SET object_key = EXCLUDED.object_key,
    status_code = EXCLUDED.status_code,
    data = EXCLUDED.data,
    fetched_at = now();
```

- `data` (JSONB) holds the extracted fields.
- A crawler that needs its own table creates it through a migration, not by editing `init.sql`.

### Behavior

- Respect `robots.txt`, send a User-Agent that identifies the bot and rate-limit per domain (at least 1 second between requests to the same domain).
- Only connect to ports 80 and 443, the only ones the NetworkPolicy allows.
- Log to stdout/stderr.
- Exit with a non-zero code on failure, so the Job ends as `Failed`.
- Be idempotent: running again must not duplicate data.
- Finish before `activeDeadlineSeconds` (1 hour by default).
- Run as a non-root user with UID 1000, and publish the image with a version tag (never `latest`).
