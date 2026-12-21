# jobs

One CronJob per crawler. `example-crawler.yaml` is the template: copy it for each crawler and change the name, schedule and image. Add each crawler image and its version tag to `images` in [`../kustomization.yaml`](../kustomization.yaml).

## example-crawler.yaml

- **Schedule.** Runs every 6 hours (`0 */6 * * *`, in the configured `timeZone`). Never two runs at once (`concurrencyPolicy: Forbid`). A run that cannot start within 5 minutes of its time is skipped (`startingDeadlineSeconds`).
- **Limits per run.** A failed run is retried up to 2 times (`backoffLimit`) and a stuck run is killed after 1 hour (`activeDeadlineSeconds`). The last 3 successful and 3 failed Jobs are kept.
- **Starts suspended** (`suspend: true`). Start one run by hand (create a Job from the CronJob, which works even while suspended), check the logs, the object in the `raw` bucket and the row in `pages`, then set `suspend: false` in the repo and apply.
- **Network access.** The pod is labeled `app.kubernetes.io/component: crawler`, which is what the NetworkPolicies use to let it reach Garage, Postgres and the internet.
- **Hardening.** Runs as UID/GID 1000, non-root, with all capabilities dropped and the default seccomp profile.
- **Private image.** Pulled from GHCR with the `ghcr-pull` Secret.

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
| `CRAWLER_NAME` | CronJob name | Object key prefix and value of the `crawler` column. |
| `S3_BUCKET` | `raw` | Garage bucket. |
| `AWS_ENDPOINT_URL` | `http://garage:3900` | S3 endpoint. |
| `AWS_REGION`, `AWS_DEFAULT_REGION` | `garage` | Must be `garage`, otherwise request signatures fail. |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | from `garage-secrets` | S3 credentials. |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` | `postgres`, `5432`, `crawler`, `crawler`, from `postgres-secrets` | Standard libpq variables, read by `psycopg` with no extra configuration. |

### S3

- Pass the endpoint explicitly and use path-style addressing. With boto3: `boto3.client("s3", endpoint_url=os.environ["AWS_ENDPOINT_URL"], config=Config(s3={"addressing_style": "path"}))`.
- Object key format: `<CRAWLER_NAME>/<YYYY>/<MM>/<DD>/<md5(url)>.html.gz`, with the HTML gzip-compressed and `ContentType` set.

### Postgres

One row per URL in the `pages` table, written with an upsert:

```sql
INSERT INTO pages (crawler, url, object_key, status_code, data)
VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (url_hash) DO UPDATE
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
- Finish before `activeDeadlineSeconds` (1 hour in the template).
- Run as a non-root user with UID 1000, and publish the image with a version tag (never `latest`).
