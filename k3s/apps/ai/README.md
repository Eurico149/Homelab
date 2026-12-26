# ai

AI models behind a single HTTP API, for jobs in other namespaces. The server is [SIE](https://github.com/superlinked/sie) (Superlinked Inference Engine). It loads each model on the first request that names it and unloads it after 30 minutes without use, which gives most of their memory back: with the four models here, the server process goes from about 5 GB to under 1 GB. Everything runs in the `ai` namespace.

## Files

| Path | Description |
|------|-------------|
| `kustomization.yaml` | Entry point. Sets the `ai` namespace and common labels, includes the shared [`namespace-baseline`](../../components/namespace-baseline/) Component, pins the image tag and lists the components to apply. |
| `namespace.yaml` | The `ai` namespace. |
| [`sie/`](sie/) | The model server and the list of models it offers. |
| [`network-policies/`](network-policies/) | Network rules: who can call the API and what the server can reach. |
| [`tests/`](tests/) | Smoke test Jobs. Not applied by Kustomize. |

No Secrets are needed: the models are public and the API is protected by the network rules.

## Calling the API

The address is `http://sie.ai.svc.cluster.local:8080`. Always use the full name: the short form `sie.ai` is also a valid public domain name, so if the Service did not exist, requests could leave the cluster.

The model is chosen by name. The route depends on the task:

| Task | Route |
|------|-------|
| List the models | `GET /v1/models` |
| Embed text or images | `POST /v1/encode/<model>` |
| Extract entities, or read the text of an image | `POST /v1/extract/<model>` |

Extracting entities:

```bash
curl -H 'Content-Type: application/json' -H 'Accept: application/json' \
  -d '{"items":[{"text":"Ada joined Acme in London."}],"params":{"labels":["person","organization","location"]}}' \
  http://sie.ai.svc.cluster.local:8080/v1/extract/fastino/gliner2.5-multi-v1
```

The other models take these request bodies:

| Model | Body |
|-------|------|
| `jinaai/jina-embeddings-v5-text-nano` | `{"items":[{"text":"..."}],"params":{"options":{"task":"retrieval","is_query":true}}}` |
| `google/embeddinggemma-2` | `{"items":[{"images":[{"data":"<base64>","format":"png"}]}],"params":{"options":{"image_tokens":70}}}` |
| `PaddlePaddle/PP-OCRv6_small` | `{"items":[{"images":[{"data":"<base64>","format":"png"}]}]}` |

Every option is described in [`sie/models/`](sie/models/).

- Vectors from different models, or from different Jina tasks, cannot be compared with each other.
- Send `Accept: application/json`. Without it, the response is msgpack, a binary format.
- When the model is not loaded, the server starts loading it and answers `503` right away, with a `Retry-After` header. Clients must retry. The `sie-sdk` Python package does it on its own.

## Apply

From the `k3s/` folder:

```bash
kubectl kustomize apps/ai
kubectl diff -k apps/ai --server-side
kubectl apply -k apps/ai --server-side
```

`kubectl diff` fails with `namespaces "ai" not found` until the namespace exists.

The `crawlers` project also has to be applied, since its `jobs-egress` policy and `crawler-env` ConfigMap give its jobs access to the API.

## Known limitations

- **One pod for every model.** If it runs out of memory, all models go down until it restarts.
- **CPU only.** Text generation models need SIE's GPU image. Image embeddings are the slowest: on 3 cores of an older desktop CPU with AVX2, one image takes about 2 seconds with `image_tokens` at 70, 8 seconds at 280 and 19 seconds at 560, and longer when other models are busy.
- **Virtual machines.** Use the `host` CPU type for the VM. Generic types make most models about three times slower, even `x86-64-v3`, which has AVX2: the math library PyTorch uses (Intel MKL) picks its code by CPU model, and falls back to SSE4.2 on a model it does not know. To check, run any PyTorch matrix multiplication in the pod with `MKL_VERBOSE=1` and look for `AVX2` in the output.
- **No authentication.** Any pod in an allowed namespace can use every model.
