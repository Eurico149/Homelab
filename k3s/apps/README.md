# Apps

One folder per project. The folder name is also the namespace name, and everything inside it is deployed to that namespace.

| Folder | Description |
|--------|-------------|
| [`ai/`](ai/) | AI models behind a single HTTP API, loaded on demand and unloaded when idle. |
| [`crawlers/`](crawlers/) | Shared infrastructure for web scraping jobs: Garage (S3-compatible object storage) and PostgreSQL. |

## Project layout

```
<project>/
├── kustomization.yaml
├── namespace.yaml
├── secrets.example.yaml
└── <component>/
    ├── kustomization.yaml
    ├── <config file>
    ├── pvc.yaml
    ├── statefulset.yaml   (or deployment.yaml if it keeps no data)
    └── service.yaml
```

- The project's `kustomization.yaml` sets the namespace and common labels, includes the shared [`namespace-baseline`](../components/namespace-baseline/) Component, pins image versions and lists the components.
- `secrets.example.yaml` holds placeholders only and is never applied by Kustomize.
- Each component has its own folder. Its `kustomization.yaml` declares the component's labels, lists its files and turns config files (e.g. `garage.toml`, `init.sql`) into ConfigMaps with `configMapGenerator`.

## Adding a project

1. Create `<project>/` with `kustomization.yaml` (namespace, labels, images) and `namespace.yaml`, and include the baseline:

   ```yaml
   components:
     - ../../components/namespace-baseline
   ```
2. Add one subfolder per component, with one file per resource kind, config files kept as real files and the component's labels declared in its `kustomization.yaml`.
3. Add `secrets.example.yaml` with placeholders and create the real Secrets by hand.
4. Put each PVC on the right StorageClass for its data.
5. Set `resources.requests` and a memory limit on every long-running container. A CPU limit is not needed: a container at its CPU limit only gets slower. Containers that set nothing get the baseline's defaults.
6. Add NetworkPolicies for the traffic the project needs. The baseline denies everything except DNS.
7. Render, diff and apply (see [../README.md](../README.md)), check that the pods are healthy, then commit.
