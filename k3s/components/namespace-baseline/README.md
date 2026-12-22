# namespace-baseline

The baseline every project namespace starts with: default resource limits, network rules that deny all traffic except DNS, no Kubernetes API token in pods, and Pod Security warnings.

| File | Resource | Effect |
|------|----------|--------|
| `kustomization.yaml` | | Declares the Component, lists its files and applies the patch. |
| `limitrange.yaml` | LimitRange `default-limits` | Default requests and limits for containers that do not set their own (see [Default resources](#default-resources)). |
| `default-deny.yaml` | NetworkPolicy `default-deny-all` | Blocks all ingress and egress for every pod in the namespace. |
| `allow-dns.yaml` | NetworkPolicy `allow-dns` | Lets every pod query CoreDNS (`k8s-app: kube-dns` in `kube-system`) on port 53. |
| `serviceaccount.yaml` | ServiceAccount `default` | Sets `automountServiceAccountToken: false` on the namespace's default ServiceAccount, so pods do not get a Kubernetes API token unless they ask for one. |
| `pod-security-patch.yaml` | Patch on the project's Namespace | Adds the `pod-security.kubernetes.io/warn: restricted` label. Its `metadata.name` is ignored: the patch is applied to the Namespace through `target`. |

## Usage

In the project's root `kustomization.yaml`:

```yaml
components:
  - ../../components/namespace-baseline
```

The project's `namespace` and `labels` are applied to these resources, and the patch is applied to the project's `namespace.yaml`.

## Effect on the namespace

- As soon as the project is applied, pods in the namespace can only reach DNS. Each project adds its own NetworkPolicies to allow the traffic it needs.
- Health probes come from the node, which Cilium allows by default, and `kubectl port-forward` does not go through the pod network. Neither is affected.
- NetworkPolicies only work with a CNI that enforces them, such as Cilium.
- Kubernetes creates the `default` ServiceAccount in every namespace. Applying the Component only sets the automount field on it. A pod that really needs the API gets its own ServiceAccount, with the permissions it needs and `automountServiceAccountToken: true`. A project that needs more on the `default` ServiceAccount, such as `imagePullSecrets`, adds it with a patch instead of a second ServiceAccount manifest, which Kustomize rejects as a duplicate.
- With `warn: restricted`, creating a pod that does not meet the [restricted Pod Security Standard](https://kubernetes.io/docs/concepts/security/pod-security-standards/#restricted) (non-root, no privilege escalation, all capabilities dropped, default seccomp profile, no host paths) shows a warning in `kubectl` and the cluster UI. Nothing is blocked. Switching the label to `enforce` would reject such pods.

## Default resources

The LimitRange fills in each value a container leaves unset. Values a container declares are kept, so any workload can set others.

| Resource | Default request | Default limit | Why |
|----------|-----------------|---------------|-----|
| CPU | 50m | none | A container at its CPU limit only gets slower, so there is no default cap. |
| Memory | 128Mi | 1Gi | Room for workloads that declare nothing, while a leak still cannot take over the node. |
| `ephemeral-storage` | 64Mi | 2Gi | A container that keeps writing temporary files (writable layer, logs, disk-backed `emptyDir`) is evicted past 2Gi instead of filling the node's disk. |

- Defaults apply per resource. A container that sets CPU and memory but no `ephemeral-storage` still gets the `ephemeral-storage` defaults.
- A container that sets a memory request above 1Gi without a memory limit gets the 1Gi default limit, which is below its request, and is rejected. Set a limit along with such a request.
