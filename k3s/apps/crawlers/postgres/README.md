# postgres

PostgreSQL 18 for structured crawler data. Each crawled URL is one row in the `pages` table, with the extracted fields in a JSONB column.

## Files

| File | Description |
|------|-------------|
| `kustomization.yaml` | Lists the files, generates the ConfigMap and sets the `app.kubernetes.io/name: postgres` and `app.kubernetes.io/component: database` labels on every resource, selector and pod template. |
| `init.sql` | Creates the `pages` table and its indexes. Turned into the `postgres-init` ConfigMap and mounted in `/docker-entrypoint-initdb.d`. |
| `pvc.yaml` | `postgres-data`: 10Gi on `local-path` (SSD). |
| `deployment.yaml` | The PostgreSQL server. |
| `service.yaml` | `postgres` Service on port 5432. |

## How it is set up

- **Database and user.** On first start the image creates the `crawler` database and the `crawler` user, with the password from `postgres-secrets`. This user is a superuser.
- **Data directory.** Since the 18 images, `PGDATA` is `/var/lib/postgresql/18/docker`, so the volume is mounted at `/var/lib/postgresql`. Do not mount it at the old `/var/lib/postgresql/data` path.
- **`init.sql` runs only once**, when the data directory is empty. Later schema changes need migrations. Editing the file afterwards changes nothing in the database, but restarts the pod because the ConfigMap hash changes.
- **`url_hash`.** A generated `md5(url)` column, used to deduplicate URLs (long URLs do not fit in a btree index). The unique constraint is on `(crawler, url_hash)`, so each crawler keeps its own row for a URL and two crawlers fetching the same page do not overwrite each other. md5 is used only for deduplication, not for security.
- **`/dev/shm`.** A 256Mi in-memory volume, since the container runtime's default (64Mi) is too small for some queries. It counts toward the pod's memory limit.
- **`Recreate` strategy.** Two Postgres instances must never run on the same data directory.
- **Hardening.** Runs as the image's `postgres` user (UID/GID 999) from the start, non-root, with no privilege escalation, all capabilities dropped and the default seccomp profile. The image's entrypoint then skips its root-only steps (fixing ownership and switching users), so the volume must be writable by UID 999. local-path creates volume directories with mode `0777`, which is enough.

## Check

In the Postgres pod's terminal:

```bash
psql -U crawler -d crawler -c '\d pages'
```

The output shows the `pages` table with the generated `url_hash` column and the indexes.

## Risks

Deleting the `postgres-data` PVC deletes the database.
