# k3s

Server configuration for a single-node k3s cluster, running k3s `v1.37.3+k3s1` from the `stable` channel (installed on 2026-12-16).

`config.yaml` is a copy of `/etc/rancher/k3s/config.yaml` on the node, kept here because `k3s-uninstall.sh` deletes the whole `/etc/rancher/k3s` folder. Back it up before uninstalling.

The `REPLACE_*` values are placeholders. Fill them in with the node's real IP address and hostname before using the file.

## config.yaml

| Setting | Effect |
|---------|--------|
| `node-ip` | IP address the node advertises to the cluster. |
| `tls-san` | Extra IPs and hostnames added to the API server's TLS certificate, so `kubectl` can connect through them without certificate errors. |
| `cluster-init: true` | Starts the cluster with embedded etcd instead of the default SQLite datastore. |
| `secrets-encryption: true` | Encrypts Secrets at rest in the datastore. |
| `flannel-backend: none` and `disable-network-policy: true` | Turn off the bundled Flannel CNI and network policy controller, since [Cilium](../cilium/README.md) handles both. |
| `disable: [traefik, servicelb]` | Skips the bundled Traefik ingress controller and ServiceLB load balancer. |

## Install (new cluster only)

On the node, as root:

1. Copy `config.yaml` to `/etc/rancher/k3s/config.yaml` and fill in the placeholders. k3s reads this file automatically on install and on every start.
2. Install k3s from the `stable` channel:

   ```bash
   curl -sfL https://get.k3s.io | INSTALL_K3S_CHANNEL=stable sh -
   ```

   To get exactly the version above instead of the channel's current one, use `INSTALL_K3S_VERSION=v1.37.3+k3s1` in place of `INSTALL_K3S_CHANNEL=stable`.

3. Install [Cilium](../cilium/README.md). The node stays `NotReady` until a CNI is running.

## Backups

With embedded etcd, k3s takes a snapshot of the datastore at 00:00 and 12:00 and keeps the last 5, in `/var/lib/rancher/k3s/server/db/snapshots` on the node. To be able to rebuild the cluster after losing the node or its disk:

- Copy those snapshots off the node regularly. By default they sit on the same disk as the cluster.
- Back up the server token, `/var/lib/rancher/k3s/server/token`, somewhere safe outside the repository. A snapshot can only be restored with the token that was in use when it was taken, because the token encrypts confidential data inside the datastore. Without it, the snapshots are unusable.
- Snapshots hold the cluster's objects (Deployments, Secrets and so on), not the data inside volumes. Volume data needs its own backups.

The token and the snapshots contain secrets: never commit them. Details in the [k3s backup docs](https://docs.k3s.io/datastore/backup-restore).
