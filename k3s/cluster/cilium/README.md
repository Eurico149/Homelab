# Cilium

The cluster's CNI (pod networking and NetworkPolicy enforcement), version 1.20.5. Installed with the `cilium` CLI (v0.20.3), not from a manifest, so this folder only documents the install command.

Requires `flannel-backend: none` and `disable-network-policy: true` in [`../k3s/config.yaml`](../k3s/config.yaml).

kube-proxy is still running (Cilium does not replace it), and Hubble is not enabled.

## Install (new cluster only)

Run on the k3s node, as root:

```bash
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
cilium install --version 1.20.5 \
  --set ipam.operator.clusterPoolIPv4PodCIDRList="10.42.0.0/16" \
  --set operator.replicas=1
```

## Why each flag

- `ipam.operator.clusterPoolIPv4PodCIDRList`: Cilium's default pod range is `10.0.0.0/8`, which can overlap private networks the node needs to reach. Pick a range that does not overlap any of them. `10.42.0.0/16` is the same range k3s uses for pods by default.
- `operator.replicas=1`: by default the Cilium operator runs 2 replicas on different nodes. On a single-node cluster the second one stays `Pending`.
