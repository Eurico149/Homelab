# network-policies

Network rules for the `crawlers` namespace. These are standard Kubernetes NetworkPolicies, enforced by the cluster's CNI (Cilium).

The namespace already denies all traffic except DNS through the shared [`namespace-baseline`](../../../components/namespace-baseline/) Component, included in the project root. That keeps the namespace closed to other namespaces and blocks traffic between its own pods. The policies here only open what the jobs need:

| File | Policy | Effect |
|------|--------|--------|
| `garage-ingress.yaml` | `garage-ingress` | Any pod in the namespace reaches Garage's S3 API (3900). The admin port (3903) is only reachable through port-forward. |
| `postgres-ingress.yaml` | `postgres-ingress` | Any pod in the namespace reaches Postgres (5432). |
| `jobs-egress.yaml` | `jobs-egress` | Every pod except Garage and Postgres can reach Garage (3900), Postgres (5432), the AI model API of the [`ai`](../../ai/) project (8080) and public internet addresses on any port and protocol. Private and special ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10`, `169.254.0.0/16`) are excluded, which blocks the local network, the node and the Kubernetes API. |

## How `jobs-egress` selects pods

Its `podSelector` uses `app.kubernetes.io/name` with the `NotIn` operator. `NotIn` also matches pods that do not have the label at all, so any pod a user creates gets these rules without declaring any label. Garage and Postgres are left out, so they keep no outbound access beyond DNS.

Nothing opens ingress to the jobs' pods, so they do not accept connections from other pods.

## Notes

- Health probes come from the node, which Cilium allows by default, and `kubectl port-forward` does not go through the pod network. Neither is affected by these policies.
- To undo, delete these policies. The namespace then falls back to the baseline, where only DNS works.
- The smoke tests in [`../tests/`](../tests/) check that the rules work.
