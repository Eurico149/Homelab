# Storage

StorageClasses available in the cluster. Choose one based on the data the volume holds:

| StorageClass | Disk | Use for |
|--------------|------|---------|
| `local-path` | SSD | Databases, metadata, small and frequently accessed data. Built into k3s, so it has no folder here. |
| `local-path-hdd` | HDD | Large files such as objects, dumps and datasets. Defined in [local-path-hdd/](local-path-hdd/). |

Both use `reclaimPolicy: Delete`: deleting a PVC deletes its data. Keep PVCs in their own `pvc.yaml` so they are never deleted together with a Deployment by mistake.
