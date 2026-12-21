# Playbooks

Each playbook handles one concern and can be run on its own. All of them target Debian/Ubuntu hosts in the `local` inventory group and run with root privileges (`become: true`).

Every value under a playbook's `vars:` block is a default that can be overridden with `-e`. See [../README.md](../README.md) for how to run them.

## basic-setup.yml

Baseline tuning and tooling for a fresh Debian/Ubuntu machine, especially a virtual machine.

What it does:

- **Limits journald disk usage.** Writes a drop-in at `/etc/systemd/journald.conf.d/50-limits.conf` that compresses the system journal and caps its total size, file size and age. Then restarts journald and deletes old entries that exceed the new limits. This keeps system logs from slowly filling the disk.
- **Reduces swapping.** Sets `vm.swappiness` in `/etc/sysctl.d/90-swappiness.conf` and applies it right away. A lower value makes the kernel prefer keeping application memory in RAM instead of moving it to swap (the kernel default is 60).
- **Shortens the GRUB menu timeout.** If the host uses GRUB (`update-grub` exists), writes `/etc/default/grub.d/99-timeout.cfg` and regenerates the GRUB config so the machine boots faster. Skipped on hosts without GRUB.
- **Installs common admin tools:** editors, network, disk and process diagnostics, `git`, `jq`, `tmux`, `unattended-upgrades` and others (see `packages_present`).
- **Installs the hypervisor guest agent** when the host is a VM: `qemu-guest-agent` on KVM (e.g. Proxmox, plain QEMU/KVM) and `open-vm-tools` on VMware. The agent lets the hypervisor read information from the VM (such as its IP address) and shut it down cleanly. On Proxmox, the agent must also be enabled in the VM's options.
- **Removes unwanted packages** listed in `packages_absent`, purging their config files. Does nothing by default.

| Variable | Default | Description |
|----------|---------|-------------|
| `journal_max_use` | `200M` | Maximum disk space the journal may use. |
| `journal_max_file_size` | `50M` | Maximum size of a single journal file. |
| `journal_retention` | `14d` | Journal entries older than this are deleted. |
| `vm_swappiness` | `10` | Kernel swappiness value. |
| `grub_timeout` | `1` | Seconds the GRUB menu is shown before booting the default entry. |
| `packages_present` | list of tools | Packages to install. |
| `packages_absent` | `[]` | Packages to remove. |
| `guest_agent_packages` | KVM and VMware | Guest agent package for each hypervisor type, keyed by Ansible's `virtualization_type` fact. |

## docker.yml

Installs Docker Engine from Docker's official apt repository, following the method in [Docker's installation docs](https://docs.docker.com/engine/install/).

What it does:

- **Checks the distribution** and stops early unless the host runs Debian or Ubuntu.
- **Removes conflicting packages** such as the distro's `docker.io`, `podman-docker` and standalone `containerd`/`runc`, which clash with Docker's official packages.
- **Adds Docker's apt repository:** the GPG key goes to `/etc/apt/keyrings/docker.asc` and the repository to `/etc/apt/sources.list.d/docker.sources`, matching the host's distribution, release and CPU architecture.
- **Configures the Docker daemon** by writing `/etc/docker/daemon.json` from `docker_daemon_config`. The default sets the `local` log driver, which rotates and compresses container logs automatically (the default `json-file` driver does not rotate logs unless configured to). Log driver changes only apply to containers created afterwards.
- **Installs Docker** (Engine, CLI, containerd, and the Buildx and Compose plugins), then enables and starts the `docker` service.
- **Adds users to the `docker` group** (from `docker_users`) so they can run `docker` without `sudo`. Users must log out and back in for this to take effect. Membership in this group gives root-level access to the host, so only add trusted users.

| Variable | Default | Description |
|----------|---------|-------------|
| `docker_distro` | from host facts | `debian` or `ubuntu`. Used to build the repository URL. |
| `docker_conflicting_packages` | list | Packages removed before installing Docker. |
| `docker_packages` | list | Packages installed from Docker's repository. |
| `docker_daemon_config` | `{"log-driver": "local"}` | Contents of `daemon.json`, as a dictionary. |
| `docker_users` | `[]` | Users added to the `docker` group. |
