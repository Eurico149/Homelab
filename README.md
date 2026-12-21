# Homelab

Infrastructure-as-code for my homelab: the scripts, playbooks and manifests needed to set up and rebuild its machines and services, kept in one place.

## Structure

| Folder | Contents |
|--------|----------|
| [`ansible/`](ansible/) | Playbooks that configure hosts after the OS is installed. |
| [`k3s/`](k3s/) | Kubernetes manifests (Kustomize) and cluster configuration for a k3s cluster. |

Planned: Terraform configurations to provision infrastructure.

Each folder has its own `README.md` explaining what it contains and how to use it.

## Secrets

This repository is public. Credentials, keys, Terraform state and other secrets are never committed. They live in gitignored files (see [`.gitignore`](.gitignore)) or are encrypted.
