# garage

[Garage](https://garagehq.deuxfleurs.fr/) v2.6.0, an S3-compatible object store, running as a single node. Crawlers store raw pages in its `raw` bucket.

## Files

| File | Description |
|------|-------------|
| `kustomization.yaml` | Lists the files, generates the ConfigMap and sets the `app.kubernetes.io/name: garage` and `app.kubernetes.io/component: object-storage` labels on every resource, selector and pod template. |
| `garage.toml` | Garage configuration. Turned into the `garage-config` ConfigMap by `configMapGenerator`. |
| `meta-pvc.yaml` | `garage-meta`: 2Gi on `local-path` (SSD) for the metadata database. |
| `data-pvc.yaml` | `garage-data`: 50Gi on `local-path-hdd` (HDD) for object data. local-path does not enforce the requested size. |
| `deployment.yaml` | The Garage server. |
| `service.yaml` | `garage` Service: S3 API on port 3900, admin API and web UI on port 3903. |

## How it is set up

- **No manual setup.** The server runs with `--single-node`, which creates a one-node cluster layout on its own, and `--default-bucket`, which creates the bucket named in `GARAGE_DEFAULT_BUCKET` (`raw`) and an access key from `GARAGE_DEFAULT_ACCESS_KEY` and `GARAGE_DEFAULT_SECRET_KEY`. No Garage CLI commands are needed, and restarting the pod does not recreate them.
- **Secrets from the environment.** Every key of `garage-secrets` is loaded with `envFrom`. Garage reads `GARAGE_RPC_SECRET` and `GARAGE_ADMIN_TOKEN` from the environment, so they are not in `garage.toml`.
- **Two disks.** Metadata (`metadata_dir`, LMDB) on SSD, object data (`data_dir`) on HDD.
- **`garage.toml` settings:**
  - `replication_factor = 1`: a single copy of each object, no redundancy.
  - `rpc_bind_addr` and `rpc_public_addr` are `127.0.0.1`: with a single node, the RPC port (3901) is only used inside the pod, so it is not reachable from the network.
  - `s3_region = "garage"`: clients must use this region, otherwise request signatures fail.
  - `[admin]` enables the admin API and web UI on port 3903.
- **Readiness.** The pod is ready when `GET /health` on the admin port returns 200, which Garage only does once the node can serve requests. The endpoint needs no token.
- **Hardening.** Runs as UID/GID 1000, non-root, with a read-only root filesystem, all capabilities dropped and the default seccomp profile. Garage only writes to its two volumes.
- **`Recreate` strategy.** The volumes are ReadWriteOnce, so the old pod must stop before the new one starts.
- The image has no shell, so there is no terminal into the pod.

## Admin web UI

1. Port-forward port 3903 of the `garage` Service, from your cluster UI or with `kubectl port-forward -n crawlers svc/garage 3903:3903`.
2. Open `http://localhost:3903` (it redirects to `/ui/`) and log in with `GARAGE_ADMIN_TOKEN`.
3. Check that the cluster has one node with a layout applied, that the `raw` bucket exists and that the default key has access to it.

The traffic is plain HTTP, so never expose port 3903 outside the cluster.

## Risks

- Deleting the `garage-data` PVC deletes every object. Deleting `garage-meta` loses the metadata. Deleting only the Deployment is safe.
- With `replication_factor = 1` there is no redundancy: back up anything important.
