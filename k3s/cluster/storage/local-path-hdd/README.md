# local-path-hdd

A second instance of Rancher's [local-path-provisioner](https://github.com/rancher/local-path-provisioner) (v0.0.39) that creates volumes on a separate disk, exposed as the `local-path-hdd` StorageClass.

`local-path-hdd.yaml` is based on the upstream `deploy/local-path-storage.yaml`. It is kept as a single file, like upstream ships it, so it is easy to compare with new releases. Changes from upstream:

- **Own names.** The namespace, ServiceAccount, RBAC objects and Deployment are all named `local-path-hdd*`, so this instance runs separately from the `local-path` provisioner bundled with k3s and is never overwritten by it.
- **Own provisioner name.** `PROVISIONER_NAME` is `rancher.io/local-path-hdd` instead of the built-in `rancher.io/local-path`. The StorageClass points at this name, so each provisioner only handles its own volumes.
- **Helper pod service account.** `SERVICE_ACCOUNT_NAME` sets the service account used by the helper pods that create and delete volume directories. Upstream gives them the provisioner's own service account, whose ClusterRole can read ConfigMaps and pod logs in every namespace. Here `helperPod.yaml` sets `automountServiceAccountToken: false`, since the helper pods only run a shell script on the node's disk and never call the Kubernetes API. The provisioner copies that template as-is, so the setting is kept.
- **Pinned helper image.** Upstream uses `busybox` with no tag, which means `latest`. Here it is pinned to `busybox:1.38.0`, set in `helperPod.yaml` inside the `local-path-config` ConfigMap.
- **Storage path.** Volumes are created under `/mnt/hdd/local-path`, set in `nodePathMap` inside the `local-path-config` ConfigMap. The target disk must be mounted there on the node. If it is not, volumes silently end up on the root disk (see [Protecting against a missing mount](#protecting-against-a-missing-mount)).

The StorageClass uses `volumeBindingMode: WaitForFirstConsumer` (the volume is only created once a pod using the PVC is scheduled) and `reclaimPolicy: Delete` (deleting the PVC deletes the data).

## Protecting against a missing mount

If the disk is not mounted at `/mnt/hdd` (failed disk, wrong `/etc/fstab` entry), new volumes and the directories of existing ones are created on the root disk instead, and pods write there without any error. On the node, as root, either of these makes it fail loudly instead:

- **Immutable mount point (recommended).** While nothing is using the disk, run `umount /mnt/hdd && chattr +i /mnt/hdd && mount /mnt/hdd`. The attribute is set on the empty directory under the mount, so the mounted disk works as usual, but when the disk is missing nothing can be created in `/mnt/hdd`: volume creation and pods using HDD volumes fail with an error, and everything else keeps running.
- **Make k3s wait for the disk.** Add a systemd drop-in so k3s only starts after the mount:

  ```bash
  mkdir -p /etc/systemd/system/k3s.service.d
  printf '[Unit]\nRequiresMountsFor=/mnt/hdd\n' > /etc/systemd/system/k3s.service.d/hdd-mount.conf
  systemctl daemon-reload
  ```

  If the mount fails, k3s does not start at all, which takes down the whole cluster, not only the pods that use the HDD.

## Apply

Already applied to the cluster on 2026-12-16, through a cluster UI. Always run the diff before re-applying. The pinned `busybox` tag and the helper pod's `automountServiceAccountToken: false` were added later, so the diff shows them as changes to the `local-path-config` ConfigMap until it is applied.

From the `k3s/` folder:

```bash
kubectl diff -k cluster/storage/local-path-hdd
kubectl apply -k cluster/storage/local-path-hdd --server-side
```
