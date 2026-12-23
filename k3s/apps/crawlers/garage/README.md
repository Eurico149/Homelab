# garage

[Garage](https://garagehq.deuxfleurs.fr/) v2.6.0, an S3-compatible object store, running as a single node. Jobs store raw files in its `raw` bucket or in buckets of their own.

## Files

| File | Description |
|------|-------------|
| `kustomization.yaml` | Lists the files, generates the ConfigMap and sets the `app.kubernetes.io/name: garage` and `app.kubernetes.io/component: object-storage` labels on every resource, selector and pod template. |
| `garage.toml` | Garage configuration. Turned into the `garage-config` ConfigMap by `configMapGenerator`. |
| `meta-pvc.yaml` | `garage-meta`: 2Gi on `local-path` (SSD) for the metadata database. |
| `data-pvc.yaml` | `garage-data`: 50Gi on `local-path-hdd` (HDD) for object data. local-path does not enforce the requested size. |
| `statefulset.yaml` | The Garage server. |
| `service.yaml` | `garage` Service: S3 API on port 3900, admin API and web UI on port 3903. |

## How it is set up

- **Almost no manual setup.** The server runs with `--single-node`, which creates a one-node cluster layout on its own, and `--default-bucket`, which creates the bucket named in `GARAGE_DEFAULT_BUCKET` (`raw`) and an access key from `GARAGE_DEFAULT_ACCESS_KEY` and `GARAGE_DEFAULT_SECRET_KEY`. Restarting the pod does not recreate them. The only manual step is the key's permissions (see [Permissions for the jobs](#permissions-for-the-jobs)).
- **Secrets from the environment.** `GARAGE_RPC_SECRET` and `GARAGE_ADMIN_TOKEN` come from `garage-secrets` with `envFrom`, so they are not in `garage.toml`. The default key comes from `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` of `crawler-credentials`, the same Secret the jobs read, so the key is stored in one place only. It is set with `env`, which takes precedence over `envFrom`: if `garage-secrets` still holds the old `GARAGE_DEFAULT_*` keys, they are ignored.
- **Two disks.** Metadata (`metadata_dir`, LMDB) on SSD, object data (`data_dir`) on HDD.
- **`garage.toml` settings:**
  - `replication_factor = 1`: a single copy of each object, no redundancy.
  - `rpc_bind_addr` and `rpc_public_addr` are `127.0.0.1`: with a single node, the RPC port (3901) is only used inside the pod, so it is not reachable from the network.
  - `block_ram_buffer_max = "64MiB"`: limit on the total size of data blocks kept in RAM while they wait to be written to storage. The default is 256MiB. With one node and a few jobs, 64MiB is enough and lowers peak memory. Garage's documentation notes that this is not a hard limit on its RAM use.
  - `compression_level` is left at Garage's default, zstd level 1, so data that jobs upload uncompressed still takes less space on the HDD.
  - `s3_region = "garage"`: clients must use this region, otherwise request signatures fail.
  - `[admin]` enables the admin API and web UI on port 3903.
- **Metadata cache.** LMDB reads its data through the Linux page cache, which the kernel frees on its own when memory runs low.
- **Resources.** Requests 50m CPU and 128Mi memory. The 1Gi memory limit sits well above the expected use, given the 64MiB block buffer and a metadata cache the kernel can free. There is no CPU limit: a container at its CPU limit only gets slower, so a cap gains nothing.
- **Readiness.** The pod is ready when `GET /health` on the admin port returns 200, which Garage only does once the node can serve requests. The endpoint needs no token.
- **Hardening.** Runs as UID/GID 1000, non-root, with a read-only root filesystem, all capabilities dropped and the default seccomp profile. Garage only writes to its two volumes.
- **StatefulSet.** Two Garage processes must never share the same metadata and data directories: a StatefulSet only creates the replacement pod after the old one is completely gone, even when the pod is deleted by hand. A Deployment does not guarantee that, and `ReadWriteOnce` does not prevent it either, since it limits a volume to one node, not to one pod. The PVCs are declared in `meta-pvc.yaml` and `data-pvc.yaml` instead of `volumeClaimTemplates`, since there is a single replica. `serviceName` points at the regular `garage` Service because nothing needs a per-pod DNS name. If an update leaves the pod failing to start, fix the manifest, apply it and delete the pod by hand: a StatefulSet does not replace a broken pod on its own.
- The image has no shell, so there is no terminal into the pod.

## Admin web UI

1. Port-forward port 3903 of the `garage` Service, from your cluster UI or with `kubectl port-forward -n crawlers svc/garage 3903:3903`.
2. Open `http://localhost:3903` (it redirects to `/ui/`) and log in with `GARAGE_ADMIN_TOKEN`.
3. Check that the cluster has one node with a layout applied and that the `raw` bucket exists.

The traffic is plain HTTP, so never expose port 3903 outside the cluster.

## Permissions for the jobs

After the first deploy, in the admin web UI:

1. Give the default key (the `AWS_ACCESS_KEY_ID` value) permission to create buckets.
2. Check that the key has read, write and owner access on the `raw` bucket.

The jobs can then create and use buckets of their own.

## Risks

- Deleting the `garage-data` PVC deletes every object. Deleting `garage-meta` loses the metadata. Deleting only the StatefulSet is safe.
- With `replication_factor = 1` there is no redundancy: back up anything important.
