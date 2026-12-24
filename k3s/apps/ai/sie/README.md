# sie

[SIE](https://github.com/superlinked/sie) v0.13.0, a model server that loads and unloads models on demand.

## Files

| File | Description |
|------|-------------|
| `kustomization.yaml` | Lists the files, generates the `sie-models` ConfigMap from [`models/`](models/) and sets the `app.kubernetes.io/name: sie` and `app.kubernetes.io/component: model-server` labels. |
| `statefulset.yaml` | The server. |
| `service.yaml` | `sie` Service: HTTP API on port 8080. |
| `pvc.yaml` | `sie-cache`: 10Gi on `local-path` (SSD) for downloaded model weights. local-path does not enforce the requested size. |
| [`models/`](models/) | One YAML file per model the server offers, and the Python adapters SIE does not have. |

## How it is set up

- **Image variant.** `cpu-transformers5` is the CPU image with Transformers 5. SIE ships each group of models in a separate image, with a bundle file that lists the adapters of that group.
- **Models.** `--models-dir=/models` replaces the catalog built into the image, so the server only offers the models in the ConfigMap. Changing a model file changes the ConfigMap name, which restarts the pod.
- **Our own adapters.** With a bundle active, SIE drops every model whose adapter is not in it, including ours. An empty `SIE_BUNDLE` turns the bundle off, and `--models` lists the models to offer instead. A model missing from `--models` is not served.
- **Idle unload.** `SIE_IDLE_EVICT_S=1800` unloads a model after 30 minutes without requests. The server process itself, with Python and PyTorch, stays in memory. PyTorch frees the weights, but the C library keeps much of that memory for the process, so every adapter in [`models/`](models/) calls `malloc_trim` when it unloads to return it to the system. `kubectl top` still shows more than the process uses, because it counts the model files Linux keeps cached from disk. That cache is given up when something else needs the memory.
- **Authentication.** `SIE_AUTH_MODE=none` is explicit because SIE otherwise requires a token when it listens on the network. Access is controlled by [`../network-policies/`](../network-policies/).
- **Telemetry.** `SIE_TELEMETRY_DISABLED=1` stops the anonymous usage reports, which this image sends by default.
- **Threads.** `SIE_TORCH_NUM_THREADS` should match the node's CPU count. SIE otherwise uses half of it.
- **Memory allocator.** `MALLOC_ARENA_MAX=2` limits how much freed memory the process keeps for itself.
- **Crash traces.** `PYTHONFAULTHANDLER=1` prints the Python stack to the log when native code crashes. Read it with `kubectl logs sie-0 -n ai --previous`.
- **`enableServiceLinks: false`.** Kubernetes would otherwise add variables such as `SIE_PORT` for the `sie` Service, and SIE reads its settings from variables with the `SIE_` prefix.
- **Resources.** Requests 100m CPU and 1Gi memory, with an 8Gi memory limit. SIE measures the memory of the node, not of the pod, so it does not unload models when it gets close to the pod's limit. The limit must fit every model that can be loaded at once, plus the batches being processed.
- **Readiness.** The pod is ready when `GET /readyz` returns 200. The probe tolerates one minute of failures, since heavy CPU work can delay the answer.
- **Hardening.** Runs as UID/GID 1000, non-root, with a read-only root filesystem, all capabilities dropped and the default seccomp profile. It only writes to the cache volume and to `/scratch`, an `emptyDir` set as `TMPDIR` and `HOME`. `SIE_IPC_SOCKET_PATH` points there too, since the server always creates that socket and its default path is in `/tmp`. Never mount a volume on `/tmp`: the image keeps the `sie_sdk` library there, and hiding it stops the server from starting.
- **StatefulSet.** Keeps two pods from ever using the cache volume at once. If an update leaves the pod failing to start, fix the manifest, apply it and delete the pod by hand.

## Risks

- Deleting the `sie-cache` PVC only deletes downloaded weights. They are downloaded again on the next use.
