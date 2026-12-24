# tests

Smoke tests, run as one-off Jobs. They are not listed in any `kustomization.yaml`. Each file uses `generateName`, so it is created with `kubectl create -f` (not `apply`). The Jobs delete themselves 10 minutes after finishing, so read the logs before that.

| File | Namespace | What it checks | Expected log |
|------|-----------|----------------|--------------|
| `smoke-ner.yaml` | `crawlers` | Lists the models and extracts entities, the same way a job would. | Ends with `NER OK`. |
| `smoke-text.yaml` | `crawlers` | Embeds a text with each of the four Jina tasks. | Ends with `TEXT OK`. |
| `smoke-image.yaml` | `crawlers` | Embeds a small image. | Ends with `IMAGE OK`. |
| `smoke-ocr.yaml` | `crawlers` | Reads the text of a small image. | Ends with `OCR OK`. |
| `smoke-isolation.yaml` | `default` | A namespace that is not allowed cannot reach the API. | Ends with `ISOLATION OK`. |

From the `k3s/` folder:

```bash
kubectl create -f apps/ai/tests/smoke-ner.yaml
kubectl create -f apps/ai/tests/smoke-text.yaml
kubectl create -f apps/ai/tests/smoke-image.yaml
kubectl create -f apps/ai/tests/smoke-ocr.yaml
kubectl create -f apps/ai/tests/smoke-isolation.yaml
```

- The first run of each test downloads its model and keeps retrying for up to 20 minutes.
- Run `smoke-isolation.yaml` after `smoke-ner.yaml` passes. A timeout only proves the policy works if the API is up.
- The tests in `crawlers` read the address from the `crawler-env` ConfigMap, so the `crawlers` project must be applied first.
