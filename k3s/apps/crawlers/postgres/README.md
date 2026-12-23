# postgres

PostgreSQL 18 (Alpine image) for structured data from the jobs. The `crawler` database starts empty and each job creates the tables it needs.

## Files

| File | Description |
|------|-------------|
| `kustomization.yaml` | Lists the files and sets the `app.kubernetes.io/name: postgres` and `app.kubernetes.io/component: database` labels on every resource, selector and pod template. |
| `pvc.yaml` | `postgres-data`: 10Gi on `local-path` (SSD). |
| `statefulset.yaml` | The PostgreSQL server. |
| `service.yaml` | `postgres` Service on port 5432. |

## How it is set up

- **Database and user.** On first start the image creates the empty `crawler` database and the `crawler` user, with the password from the `PGPASSWORD` key of `crawler-credentials`. This user is a superuser, so jobs can create their own tables, schemas and extensions. The password is only set when the data directory is created: changing it in the Secret later does not change it in the database.
- **Alpine image.** The project pins the `18.7-alpine` tag, which takes much less disk space than the default Debian-based image. It uses musl instead of glibc, so text sorting (collation) can differ from the default image. This only matters when moving an existing database between the two variants.
- **Data directory.** Since the 18 images, `PGDATA` is `/var/lib/postgresql/18/docker`, so the volume is mounted at `/var/lib/postgresql`. Do not mount it at the old `/var/lib/postgresql/data` path.
- **Memory.** Postgres does not size its cache from the machine's RAM. The settings are passed as `args`, which the image's entrypoint hands to the `postgres` server because they start with `-`:
  - `shared_buffers=128MB`: Postgres's own cache. Same as the default, set explicitly so it is documented and easy to change. Beyond it, Postgres relies on the Linux page cache, which the kernel frees on its own when memory runs low, without killing the pod.
  - `max_connections=50`: half the default of 100. Enough for several jobs at once, even with connection pools, and reserves less shared memory.
- **Resources.** Requests 50m CPU and 256Mi memory. The 1536Mi memory limit only guards against leaks and sits well above the expected use (shared buffers, plus connections, plus page cache the kernel can free). There is no CPU limit: a container at its CPU limit only gets slower, so a cap gains nothing.
- **`/dev/shm`.** A 256Mi in-memory volume, since the container runtime's default (64Mi) is too small for some queries. It only takes RAM when used, and that counts toward the pod's memory limit.
- **StatefulSet.** Two Postgres instances must never run on the same data directory: a StatefulSet only creates the replacement pod after the old one is completely gone, even when the pod is deleted by hand. A Deployment does not guarantee that, and `ReadWriteOnce` does not prevent it either, since it limits a volume to one node, not to one pod. The PVC is declared in `pvc.yaml` instead of `volumeClaimTemplates`, since there is a single replica. `serviceName` points at the regular `postgres` Service because nothing needs a per-pod DNS name. If an update leaves the pod failing to start, fix the manifest, apply it and delete the pod by hand: a StatefulSet does not replace a broken pod on its own.
- **Hardening.** Runs as the Alpine image's `postgres` user (UID/GID 70) from the start, non-root, with no privilege escalation, all capabilities dropped and the default seccomp profile. The image's entrypoint then skips its root-only steps (fixing ownership and switching users), so the volume must be writable by UID 70. local-path creates volume directories with mode `0777`, which is enough.

## Check

In the Postgres pod's terminal:

```bash
psql -U crawler -d crawler -c 'SHOW shared_buffers' -c 'SHOW max_connections'
```

The output shows `128MB` and `50`.

## Risks

Deleting the `postgres-data` PVC deletes the database.
