# Components

Kustomize Components shared by projects in [`../apps/`](../apps/).

A Component (`kind: Component`) is a reusable set of manifests that a Kustomization includes with `components:`. Unlike a regular base, it is built as part of the Kustomization that includes it, so that Kustomization's `namespace`, `labels` and other transformers also apply to the Component's resources. A Component therefore never sets a namespace of its own.

Use a Component for manifests that several projects need in exactly the same form. If a project needs a different version of something, keep that version in the project instead of adding options to the Component.

| Folder | Description |
|--------|-------------|
| [`namespace-baseline/`](namespace-baseline/) | Default resource limits and default-deny network rules that every project namespace starts with. |

## Changing a Component

A change here affects every project that includes the Component. After changing one, render and diff each of those projects before applying them (see [../README.md](../README.md)).
