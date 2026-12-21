# Ansible

Playbooks that configure Linux hosts after the OS is installed: base system tuning, common tooling and services such as Docker.

## Contents

| Path | Description |
|------|-------------|
| `inventory.ini` | Hosts the playbooks run against. |
| `playbooks/` | The playbooks. See [playbooks/README.md](playbooks/README.md). |

## Requirements

- Ansible installed on the machine that runs the playbooks.
- Target hosts running Debian or Ubuntu, with Python 3 and a user allowed to use `sudo`.
- The playbooks target the `local` inventory group. As shipped, that group points at the machine you run Ansible on (`ansible_connection=local`), so the usual flow is to clone the repo on the host and run the playbook there. To configure remote hosts instead, add them to that group.

## Usage

Run from this folder:

```bash
ansible-playbook -i inventory.ini playbooks/basic-setup.yml
```

Add `-K` if `sudo` asks for a password.

Any variable in a playbook's `vars:` block is a default that can be overridden with `-e`. Use JSON for lists and dictionaries:

```bash
ansible-playbook -i inventory.ini playbooks/basic-setup.yml -e vm_swappiness=20
ansible-playbook -i inventory.ini playbooks/docker.yml -e '{"docker_users": ["alice"]}'
```

To preview changes without applying them, add `--check --diff`. Check mode can fail on tasks that depend on an earlier task having actually run, for example installing packages from an apt repository that has not been added yet.

## Secrets

This repository is public. Do not put credentials in playbooks or inventories. Encrypt them with Ansible Vault (`ansible-vault create <file>`) or keep them in gitignored files.
