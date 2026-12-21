# namespace-baseline

The baseline every project namespace starts with: default resource limits, and network rules that deny all traffic except DNS.

| File | Resource | Effect |
|------|----------|--------|
| `kustomization.yaml` | | Declares the Component and lists its files. |
| `limitrange.yaml` | LimitRange `default-limits` | Containers that do not set `resources` get a request of 100m CPU / 128Mi and a limit of 1 CPU / 512Mi, so one of them cannot take over the node. |
| `default-deny.yaml` | NetworkPolicy `default-deny-all` | Blocks all ingress and egress for every pod in the namespace. |
| `allow-dns.yaml` | NetworkPolicy `allow-dns` | Lets every pod query CoreDNS (`k8s-app: kube-dns` in `kube-system`) on port 53. |

## Usage

In the project's root `kustomization.yaml`:

```yaml
components:
  - ../../components/namespace-baseline
```

The project's `namespace` and `labels` are applied to these resources.

## Effect on the namespace

- As soon as the project is applied, pods in the namespace can only reach DNS. Each project adds its own NetworkPolicies to allow the traffic it needs.
- Health probes come from the node, which Cilium allows by default, and `kubectl port-forward` does not go through the pod network. Neither is affected.
- NetworkPolicies only work with a CNI that enforces them, such as Cilium.
