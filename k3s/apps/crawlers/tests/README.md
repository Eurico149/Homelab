# tests

End-to-end smoke tests, run as one-off Jobs. They are not listed in any `kustomization.yaml`. Each file uses `generateName`, so it is created with `kubectl create -f` (not `apply`) and every run gets a new name.

The Jobs delete themselves 10 minutes after finishing (`ttlSecondsAfterFinished`), so read the logs before that. A Job that ends as `Failed` means a check did not pass. They need no special label: like any pod in the namespace, they get the `jobs-egress` rules. They run as UID/GID 1000, non-root, with all capabilities dropped and the default seccomp profile.

`smoke-s3.yaml` and `smoke-postgres.yaml` load the `crawler-env` ConfigMap and the `crawler-credentials` Secret with `envFrom`, the same way a job does. Both must exist before they run.

| File | What it checks | Expected log |
|------|----------------|--------------|
| `smoke-s3.yaml` | Writes, lists and deletes an object in the `raw` bucket with the AWS CLI. | Ends with `S3 OK`. |
| `smoke-postgres.yaml` | Creates a temporary table with a `jsonb` and a `vector` column, upserts a row and finds it again by JSON content and vector distance. Needs the `vector` extension, see [`postgres/README.md`](../postgres/README.md#enabling-pgvector). The table is dropped when the session ends, so nothing is left in the database. | Shows the `id` and a `distance` of 0, ends with `Postgres OK`. |
| `smoke-egress.yaml` | The internet is reachable on any port and private destinations are blocked. | `200` on checks 1 and 2, `blocked` on checks 3 to 6. Any `FAIL` line makes the Job end as `Failed`. |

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

A `blocked` result only proves the policy works if the target is reachable without it. Pick a private address the node reaches directly, not one that another firewall already blocks (e.g. `http://<private-ip>`). Every port is open to public addresses in `jobs-egress`, so check 3 is the one that proves the private ranges are excluded.

Check 2 uses [portquiz.net](http://portquiz.net), a public server that listens on every TCP port, to prove that ports other than 80 and 443 are open.

Checks 4 and 5 make sure a job cannot reach the k3s API, directly on the node or through the `kubernetes` Service. They are always reachable from pods when no policy is in place.

`blocked` shows curl's exit code: 28 (timeout) is what a dropped packet looks like. A name that does not resolve (exit 6) counts as a failure, since it means DNS is broken rather than the traffic being blocked.

## Troubleshooting

- `garage` or `postgres` does not resolve: check the `allow-dns` policy from the `namespace-baseline` Component.
- `type "vector" does not exist`: the extension was not enabled in the database, see [`postgres/README.md`](../postgres/README.md#enabling-pgvector).
- S3 signature errors: the region must be `garage`.
- Pod stuck in `CreateContainerConfigError` with `configmap "crawler-env" not found` or `secret "crawler-credentials" not found`: the project root is not applied yet, or the Secret was not created.

## Image tags

Kustomize does not process these files, so their image tags are pinned in each file. Keep the `pgvector/pgvector` tag in `smoke-postgres.yaml` equal to the server's tag in [`../kustomization.yaml`](../kustomization.yaml), so the node does not download a second image.

`amazon/aws-cli` is only used by `smoke-s3.yaml`. After the tests, it can be removed by running `sudo k3s crictl rmi amazon/aws-cli:2.44.6` on the node.
