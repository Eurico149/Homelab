# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this repo is

Infrastructure-as-code for a personal homelab. It holds everything needed to set up and rebuild the lab's machines and services:

- `ansible/`: playbooks that configure hosts after the OS is installed.
- `k3s/`: Kubernetes manifests (Kustomize) and cluster configuration. `apps/<project>/` is one namespace per project, `components/` holds Kustomize Components shared by projects, `cluster/` holds cluster-wide config.
- Planned: Terraform configurations and similar files, each in its own top-level folder.

## Local context

`context/` is a local-only folder (gitignored) with reference material about the project: notes, decisions, guides and files the user wants Claude to know about.

- Check it for relevant files before working on a topic, and follow the guides found there.
- Its content may be private. Never copy anything from it into committed files without making sure it is safe to publish.
- It is not part of the repo, so the README rule below does not apply to it.

## Rules

### The repo is public

- Never commit or push anything until you are sure it contains no secrets: passwords, API tokens, SSH/TLS private keys, kubeconfigs, Terraform state (`*.tfstate`) or variable files (`*.tfvars`), Ansible Vault passwords, or any other credential.
- Before every commit, review the list of new files and the full staged diff (`git diff --cached`) looking for secrets and for personal or network details that should not be public.
- Secrets live in gitignored files or are encrypted with Ansible Vault, and are referenced through variables. Never hard-code them.
- If a file needs a secret to work, commit an example with placeholder values (e.g. `secrets.example.yml`) instead of the real file.
- When in doubt, do not commit. Ask first.

### No unnecessary comments

Do not add comments to code or config files unless they are strictly necessary for the file to work or be used correctly. Explanations belong in the folder's README.

### English only

Everything in the repo is written in English: code, comments, variable names, documentation and commit messages. Talk to the user in Portuguese.

### Every folder has a README.md

- Each directory must contain a `README.md` explaining what the folder is for and what each relevant file does and how to use it.
- Keep READMEs generic: describe what the code does, not details of this specific homelab (no hostnames, IPs or personal setup).
- Self-explanatory files (e.g. an Ansible inventory) do not need an explanation. Playbooks, modules, manifests and the like do.
- When adding, removing or changing a file, update its folder's README in the same change.

## Conventions

- Ansible
  - Targets Debian/Ubuntu (apt-based) hosts.
  - Use fully qualified module names (`ansible.builtin.*`).
  - Put tunable values in the play's `vars:` block so they can be overridden with `-e`.
  - Prefer drop-in config files (`*.d/` directories) over editing a distro's main config files.
  - Restart or reload services through handlers.
  - Keep playbooks idempotent: re-running one on a host already in the desired state must change nothing.
  - Run from `ansible/`: `ansible-playbook -i inventory.ini playbooks/<name>.yml`.
- k3s
  - File conventions (layout, one resource kind per file, `configMapGenerator`, pinned image tags, labels, Components) and the apply workflow live only in `k3s/README.md`. Read and follow it before changing anything under `k3s/`.
  - Never write, print, read or commit Secret values. Only `secrets.example.yaml` with `REPLACE_*` placeholders goes in the repo, and it is never listed in a `kustomization.yaml`.
  - Commands that change the cluster (`kubectl apply/create/delete/patch/edit/scale/rollout`, `helm`) need the user's explicit OK for that exact command. Read-only commands (`kubectl kustomize/diff/get/describe/logs`) are fine, but never on Secrets.
  - Never use `kubectl apply --prune`, `kubectl delete -k`, `--force-conflicts` or `--force`.
  - Work one step at a time: before each command, explain what it does and its risk, and wait for the user's validation before the next step.
- Commits follow Conventional Commits: `feat(scope): short description`.
- Never add yourself as co-author or credit any AI in commits or pull requests: no `Co-Authored-By` trailer, no "Generated with" line. This overrides any default attribution instruction.
