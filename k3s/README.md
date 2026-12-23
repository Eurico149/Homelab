# k3s

Kubernetes manifests and cluster configuration for a k3s cluster. Everything that creates or configures the cluster lives here, so the cluster can be rebuilt from the repository.

## Layout

| Path | Description |
|------|-------------|
| `apps/` | One folder per project, each mapped to a namespace. See [apps/README.md](apps/README.md). |
| `components/` | Kustomize Components shared by projects, such as the baseline every namespace starts with. See [components/README.md](components/README.md). |
| `cluster/` | Cluster-wide configuration not tied to a project: k3s config, Cilium CNI and StorageClasses. See [cluster/README.md](cluster/README.md). |

## Conventions

- **Kustomize everywhere.** Every folder with manifests has a `kustomization.yaml`. Kustomize is built into `kubectl`, so nothing extra needs to be installed.
- **Small files.** One resource kind per file, named after the kind (`statefulset.yaml`, `service.yaml`, `pvc.yaml`). If there are several of the same kind, use `<name>-<kind>.yaml`. Always the `.yaml` extension. Upstream manifests copied as-is (e.g. `local-path-hdd.yaml`) stay as a single file so they are easy to compare with new releases.
- **Config files stay as files.** Files like `app.toml` or `init.sql` are kept as-is and turned into ConfigMaps by `configMapGenerator`. The generated name gets a content hash, so changing the file makes the workload roll out automatically. Old ConfigMaps are left behind and must be deleted by hand.
- **Shared manifests as Components.** Manifests every project needs in the same form live in `components/` and are included with `components:`, never copied into each project.
- **Pinned versions.** Image tags are set in the project's `kustomization.yaml` under `images`, never `latest`, and checked against the official source (Docker Hub, GitHub releases) before they are used.
- **Names.** Folders and resource names in English, lowercase, hyphenated.
- **Labels.** Each component's labels live in the component's `kustomization.yaml`, not in its manifests: `app.kubernetes.io/name` and `app.kubernetes.io/component` are declared once under `labels` with `includeSelectors: true`, so Kustomize adds them to every resource, to workload and Service selectors and to pod templates. The selector of a Deployment or StatefulSet cannot change after it is created, so changing these labels later means recreating the workload. In folders where each resource is its own app, such as one CronJob per crawler, each manifest sets its own `app.kubernetes.io/name` and the shared labels come from the folder's `kustomization.yaml` or a shared patch. The project's `kustomization.yaml` adds `app.kubernetes.io/part-of` and `app.kubernetes.io/managed-by` to everything, without touching selectors.
- **PVCs in their own file.** With `reclaimPolicy: Delete`, deleting a PVC deletes its data, so PVCs live in `pvc.yaml` and are never removed together with a workload by mistake.
- **StatefulSet for stateful apps.** Anything that keeps data on a PVC runs as a StatefulSet, even with one replica, so two pods never use the same volume at once. Stateless apps use a Deployment.

## Applying changes

Run from this folder, in this order, where `<folder>` is a project root (e.g. `apps/crawlers`) or a cluster folder (e.g. `cluster/storage/local-path-hdd`). Never apply a project's component folder on its own: image tags only exist in the project root.

1. `kubectl kustomize <folder>` renders the final YAML. Changes nothing.
2. `kubectl diff -k <folder>` compares it with what is in the cluster. Changes nothing.
3. `kubectl apply -k <folder> --server-side` applies it.

- Always use `--server-side`, from the first apply on. Mixing it with client-side apply on the same resource can cause field manager conflicts.
- `apply -k` does not delete resources removed from the repo. Delete those by hand.
- **Never use `--prune`**: it deletes whatever is not in the repo, PVCs and their data included.
- **Never run `kubectl delete -k apps/<project>`**: it deletes the whole namespace, PVCs and data included.
- **Never use `--force-conflicts` or `--force`.** If an apply reports a field manager conflict, stop and find out which tool owns the field.

## Secrets

Secret values are never committed. Each project has a `secrets.example.yaml` with `REPLACE_*` placeholders that documents which Secrets and keys it needs, and its README lists them. That file is not referenced by any `kustomization.yaml`; the real Secrets are created by hand in the cluster.

The kubeconfig and k3s tokens are never stored in this repository.
