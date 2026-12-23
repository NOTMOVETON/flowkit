---
id: 1b5592ad-758a-4c29-bbaa-3471b6eab79e
type: core.note@0.3.9
version: 2
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: e233b9d3-48b4-4d3b-a7a2-3d374da4614a
    version: 1
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 0dafe11c-7b5e-45ab-8b77-4632de962fb2
    version: 27
- relation: core.based_on@0.3.0
  target:
    id: 1b5592ad-758a-4c29-bbaa-3471b6eab79e
    kind: note
    version: 1
---
# How does a project choose an exact extension release?

An author ships a directory with an `extension.yaml` manifest. Install that directory into each project that needs it. Bind an instance to a release in the project's `flowkit.yaml`. Two instances can use the same release with different instructions, links and working state. Opening a standalone project and opening a wiki use the same loader.

## Declare a release

Use UTF-8 YAML with unique string keys. Unknown declaration fields, duplicate keys, unsupported schema references and invalid resource paths fail validation. These are new format 1 manifests. The existing CLI continues to read its own workspace and releases separately.

| Field in `extension.yaml` | Meaning |
|---|---|
| `format`, `id`, `version`, `process` | Integer `1`, a package name, an exact version such as `1.2.0`, and the name of the one primary process. Names use lowercase letters, digits, underscores and hyphens, beginning with a letter. |
| `skills`, `operations` | Declare at least one named skill or operation. Each needs a description and input and output contracts. A skill supplies `instructions` and may add `use`, `operations` and `delegation`. An operation declares its Python `handler` path. |
| `entry`, `assemblies` | Optional name of a local entry skill and named parts shared by [context assemblies](context.md). |
| `ontology`, `state` | Optional type and relation descriptions keyed by exact definition versions, and a schema accepting the initial state `{}`. |

A contract's `schema` is a JSON Schema mapping or a package-relative YAML file. For skill and operation inputs and outputs, declare an object and set `additionalProperties: false`. Local references stay in that schema. Keep ordered instructions in Markdown. All package resources, including code, belong to the directory being installed. Validation reads declarations and resources without running handlers.

## Bind a project

The root manifest requires `format: 1`. Its `entry` list names the instances to open in order. Declare `instances` at the root or inside nested `spaces`. Each space can include a name, description, instructions, instances and more spaces. An instance and a space cannot use the same segment under one parent. This gives every instance one unambiguous dotted address.

Each instance selects an exact `package` such as `practice@1.2.0`. It can include a name, description, project paths, local assemblies, instruction and delegation adjustments, and links to other skills via `use`. Setting `notes: false` disables the instance's note operations. Loading checks the installed releases, references and local bindings before serving a project. No version range, network lookup or automatic fallback participates.

Local assembly files resolve from the project root. For a separate code checkout, `project.code` and `project.documentation` identify locations. Only `project.description` and `project.instructions` can request files from a directory explicitly approved by the owner for that project. Declaring a location grants no write access. Symlinks and special files cannot supply package or instruction content.

## Install, switch and recover

1. Validate a dedicated package directory. Install all required releases before opening a project that binds them. Install captures its regular files, excluding dot-prefixed entries, `__pycache__` and `node_modules`. A snapshot under `.flowkit/engine/packages` records a SHA-256 digest over sorted relative paths and file bytes. Changes to the author's directory leave installed snapshots intact.
2. Installing identical bytes returns `unchanged`. Different bytes under the same release key fail. Publish changes under a new version. Loading checks the snapshot against its recorded digest.
3. Switch one instance by giving its address, the expected current release and the new installed release of that package. A stale selection, an invalid resulting project or an incompatible saved state fails before replacement. FlowKit checks the candidate state schema under the same lock used to commit an operation. The switch preserves unrelated YAML and leaves state and older releases in place.
4. To reverse a compatible switch, select the previous exact release with the new release as the expected current one. This changes the selection only. A durable state format change needs its own migration and recovery plan.

Executing package code requires separate approval for the canonical project root, exact release and digest. Grants are per-user and stored outside the project. Verify the digest again before running a handler. Changing a release or copying a project does not transfer approval. Revoking a grant leaves the package and its data available for inspection.

The local grant store lives under `$XDG_CONFIG_HOME/flowkit/grants` or `~/.config/flowkit/grants`. Grants record the project directory's identity. Directory approvals also check the external directory's identity. Replacing either directory requires a new approval even when its path is unchanged. Use regular single-link files for the project manifest and its instructions. For an external checkout, approve its directory with `allow-path DIRECTORY` and revoke it with `revoke-path DIRECTORY`.

Try the [sample workspace](../../../../examples/engine/workspace/flowkit.yaml) for a shared project. The [static cases](../../../../examples/engine/packages-cases.yaml) document expected outcomes for a standalone release, independent mounted instances, rejected edits and explicit trust.
