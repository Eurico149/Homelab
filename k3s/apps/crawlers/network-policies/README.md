# network-policies

Network rules for the `crawlers` namespace. Everything is denied by default and only the traffic below is allowed. These are standard Kubernetes NetworkPolicies, enforced by the cluster's CNI (Cilium).

| File | Policy | Effect |
|------|--------|--------|
| `default-deny.yaml` | `default-deny-all` | Blocks all ingress and egress for every pod in the namespace. |
| `allow-dns.yaml` | `allow-dns` | Lets every pod query CoreDNS (`k8s-app: kube-dns` in `kube-system`) on port 53. |
| `garage-ingress.yaml` | `garage-ingress` | Only pods labeled `app.kubernetes.io/component: crawler` reach Garage's S3 API (3900). The admin port (3903) is only reachable through port-forward. |
| `postgres-ingress.yaml` | `postgres-ingress` | Only crawler pods reach Postgres (5432). |
| `crawler-egress.yaml` | `crawler-egress` | Crawler pods can reach Garage (3900), Postgres (5432) and public internet addresses on TCP 80/443. Private and special ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10`, `169.254.0.0/16`) are excluded, which blocks the local network, the node and the Kubernetes API. |

## Notes

- Apply all of them together: `default-deny` on its own cuts all traffic.
- Health probes come from the node, which Cilium allows by default, and `kubectl port-forward` does not go through the pod network. Neither is affected by these policies.
- To undo, delete the policies. This only affects the `crawlers` namespace.
- The smoke tests in [`../tests/`](../tests/) check that the rules work.
