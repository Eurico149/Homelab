# tests

End-to-end smoke tests, run as one-off Jobs. They are not listed in any `kustomization.yaml`. Each file uses `generateName`, so it is created with `kubectl create -f` (not `apply`) and every run gets a new name.

The Jobs delete themselves 10 minutes after finishing (`ttlSecondsAfterFinished`), so read the logs before that. All of them are labeled `app.kubernetes.io/component: crawler`, so the NetworkPolicies treat them like a crawler.

`smoke-s3.yaml` and `smoke-postgres.yaml` read the shared, non-secret settings (endpoints, bucket, region, database and user) from the `crawler-env` ConfigMap, which comes with [`../jobs/`](../jobs/). Apply the project with `jobs` in its `resources` before running them. Only the credentials come straight from the Secrets.

| File | What it checks | Expected log |
|------|----------------|--------------|
| `smoke-s3.yaml` | Writes, lists and deletes an object in the `raw` bucket with the AWS CLI. | Ends with `S3 OK`. |
| `smoke-postgres.yaml` | Upserts and deletes a row in the `pages` table. | Shows the `id` and `url_hash`, ends with `Postgres OK`. |
| `smoke-egress.yaml` | The internet is reachable and private destinations are blocked. | `200` on check 1, `blocked` on checks 2, 3 and 4. |

## Running

From the `k3s/` folder:

```bash
kubectl create -f apps/crawlers/tests/smoke-s3.yaml
kubectl create -f apps/crawlers/tests/smoke-postgres.yaml
```

`smoke-egress.yaml` needs a private URL to test against. Replace `REPLACE_LAN_TEST_URL` on the fly, without editing the file:

```bash
sed 's|REPLACE_LAN_TEST_URL|http://<private-ip>|' apps/crawlers/tests/smoke-egress.yaml | kubectl create -f -
```

A `blocked` result only proves the policy works if the target is reachable without it. Pick a private address the node reaches directly, not one that another firewall already blocks. Check 3 uses the node's own IP (the k3s API), which is always reachable from pods when no policy is in place.

## Troubleshooting

- `garage` or `postgres` does not resolve: check the `allow-dns` policy from the `namespace-baseline` Component.
- S3 signature errors: the region must be `garage`.
- Pod stuck in `CreateContainerConfigError` with `configmap "crawler-env" not found`: `jobs` is not applied yet.

## Image tags

Kustomize does not process these files, so their image tags are pinned in each file. Keep the `postgres` tag in `smoke-postgres.yaml` equal to the server's tag in [`../kustomization.yaml`](../kustomization.yaml).
