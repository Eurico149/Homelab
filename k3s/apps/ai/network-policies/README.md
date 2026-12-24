# network-policies

Network rules for the `ai` namespace, on top of the shared [`namespace-baseline`](../../../components/namespace-baseline/) Component, which denies everything except DNS.

| File | Policy | Effect |
|------|--------|--------|
| `sie-ingress.yaml` | `sie-ingress` | Pods in the `crawlers` namespace reach the API (8080). No other namespace does. |
| `sie-egress.yaml` | `sie-egress` | SIE reaches public internet addresses on port 443, to download model weights. Private and special ranges are excluded, which blocks the local network, the node and the Kubernetes API. |

## Allowing another namespace

1. Add its name to `from` in `sie-ingress.yaml`, as another `namespaceSelector`.
2. If that namespace restricts outbound traffic, allow port 8080 to the `ai` namespace there too. In `crawlers`, the `jobs-egress` policy does this.
