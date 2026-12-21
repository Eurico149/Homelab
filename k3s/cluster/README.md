# Cluster

Cluster-wide configuration, not tied to any project.

| Folder | Description |
|--------|-------------|
| [`k3s/`](k3s/) | k3s server config and install steps. |
| [`cilium/`](cilium/) | Cilium CNI install command and the reason for each flag. |
| [`storage/`](storage/) | StorageClasses and their provisioners. |

To rebuild the cluster from scratch, follow them in this order: install k3s, install Cilium, then apply the storage manifests.

Nothing here may contain secrets. The k3s token, the kubeconfig and any keys stay out of the repository.
