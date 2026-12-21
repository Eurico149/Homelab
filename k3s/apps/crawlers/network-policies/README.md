# network-policies

Network rules for the `crawlers` namespace. These are standard Kubernetes NetworkPolicies, enforced by the cluster's CNI (Cilium).

The namespace already denies all traffic except DNS through the shared [`namespace-baseline`](../../../components/namespace-baseline/) Component, included in the project root. The policies here only open the traffic the crawlers need:

| File | Policy | Effect |
|------|--------|--------|
| `garage-ingress.yaml` | `garage-ingress` | Only pods labeled `app.kubernetes.io/component: crawler` reach Garage's S3 API (3900). The admin port (3903) is only reachable through port-forward. |
| `postgres-ingress.yaml` | `postgres-ingress` | Only crawler pods reach Postgres (5432). |
| `crawler-egress.yaml` | `crawler-egress` | Crawler pods can reach Garage (3900), Postgres (5432) and public internet addresses on TCP 80/443. Private and special ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10`, `169.254.0.0/16`) are excluded, which blocks the local network, the node and the Kubernetes API. |

## Notes

- Health probes come from the node, which Cilium allows by default, and `kubectl port-forward` does not go through the pod network. Neither is affected by these policies.
- To undo, delete these policies. The namespace then falls back to the baseline, where only DNS works.
- The smoke tests in [`../tests/`](../tests/) check that the rules work.
