# Extensions, instances, and delegation

- [Package](#package)
- [Instance](#instance)
- [Catalog and contract](#catalog-and-contract)
- [Connections and delegation](#connections-and-delegation)
- [Worker instructions](#worker-instructions)

## Package

An extension is a reusable package identified by an exact `name@MAJOR.MINOR.PATCH` ID. The manifest stores the ID and version separately. It can reference a skill catalog, an ontology, and a layout. Installation saves a snapshot of the package in the workspace. You can reinstall an identical snapshot. Release changed content under a new version.

```text
extension/
├── extension.yaml           package manifest
├── process.yaml             skill catalog
├── ontology.yaml            optional types and relations
├── layout.yaml              optional roles for project files and directories
├── instructions/            shared instructions
├── skills/
│   └── <name>/
│       └── SKILL.md         instructions for this skill
├── contracts/               Markdown describing field meanings and formats
├── notes/                   note type definitions
├── relations/               relation definitions
└── placement/               additional instructions for placement roles
```

The directory names are conventions. The manifest and catalog specify the actual paths. The standard [core@0.1.1](../flowkit/bundled/core/extension.yaml) ships with the CLI and provides the general-purpose `flowkit` skill, the free-form note type `core.note`, and [common relations](workspace.md#materials-and-versions). The [Slate manifest](../examples/portal/extension/extension.yaml) references all the main resources shown in the tree.

## Instance

An instance provides persistent context for a specific body of work, project, or collection. You can use one package in several instances with different settings and files. A registered instance references an exact version of an installed package. Registration stores the configuration path, so subsequent reads pick up changes to that file.

```text
instance/
├── instance.yaml            ID, package, parameters, project instructions
├── process.yaml             optional complete local catalog
├── connections/
│   └── <alias>/
│       └── caller.md        instance instructions for calling this connection
├── templates/               templates passed to workers
├── map.yaml                 map of project files
├── state.yaml               resume points for project work
├── state/
│   └── <child>.yaml         checkpoint for a child assignment
├── roadmaps/
│   ├── discussions.yaml     discussion plan in the Portal instance
│   └── implementation.yaml  implementation plan in the Portal instance
├── slices/                  descriptions of implementation slices
└── <domain folders>/        project materials
```

A minimal configuration has `id` and `extension`. When present, `format_version` must be `1`. The `parameters` field supplies values declared by the provider. The `instructions` field points to local worker instructions. The `context_files` field lists UTF-8 files to read from the instance and supports `*` in the final path component. The `process` field selects a complete local catalog. For compatible packages without a modern catalog, the separate `connections` field defines connections and their additional `caller` and `worker` layers.

In the manifest and package catalog, ordinary instruction and contract references resolve from the package root. In a local catalog, ordinary references resolve from the instance root, and `package:` refers to the base package snapshot, as in `package:contracts/formats.md#question`. In `bind.from_file`, an ordinary path resolves from the directory containing `process.yaml`, and `package:` again resolves from the snapshot root. Role paths in `directory` and `reference` resolve from the instance root. Role instructions live in the package, and their paths resolve from the directory containing the layout file.

## Catalog and contract

The top-level `skills` list declares the names of available skills. Each skill entry specifies `instructions`, the `inputs` and `outputs` name lists, and field definitions. If the skill needs to make calls, its nested `skills` list declares aliases and their definitions. The [prototyping catalog](../examples/prototyping/extension/process.yaml) has one skill, one input, and one output.

Each contract field has `required`, `meaning`, and `format`. When FlowKit reads a catalog, it resolves references such as `contracts/formats.md#observations` to the text of the corresponding Markdown section. FlowKit checks catalog structure and references and verifies that a result is present when the output is required. The worker checks that the content matches the contract. Each skill's contract determines whether to use plain text, structured YAML, or an exact material reference.

Starting a run saves the selected skill, its input, and a snapshot of the settings. FlowKit reads the target instance or package definition when it creates a child run. The child then uses its saved context.

## Connections and delegation

1. Install the packages. If you use `source.instance`, register the target instance as well. Under the calling skill, declare an alias in the nested `skills` list and set `use: <skill name>` in its definition.
2. Set `source.package: name@version` to call a package skill or `source.instance: ID` to use an instance's settings. When you omit `source`, FlowKit uses the current catalog. The connection is available within the skill that declares it.
3. If needed, set `caller` to supply instructions to the caller and `bind` to supply fields for the target input. A value can be a literal, text from `from_file`, or role context from `from_layout`. Explicit input cannot overwrite a bound field.
4. Read the contract with `connection.describe`, then create a child run with `delegate` or `run.call`. Pass the returned resume command to the worker. The worker gets its own ID, revision, input, and instructions. When a child that the parent is waiting for finishes or is cancelled, FlowKit updates the parent record. Read the parent's latest revision before writing to it.

```mermaid
sequenceDiagram
    participant P as Calling agent
    participant F as FlowKit
    participant W as Worker
    P->>F: Create a child run by alias
    F-->>P: Return the ID, resume command, and call details
    P->>W: Pass the assignment and resume command
    W->>F: Read the child run context
    W->>F: Save the result and finish the run
    P->>F: Read the updated parent context
```

In Portal, the `research` alias is available only to `slate-discuss`. It selects the `research-code` instance and binds the `research_reports` role to `destination` and a Markdown template to `report_format`. In turn, `research-code` connects to the focused `prototype` skill from `prototyping@0.1.1` and the local `synthesize` skill. See the [Portal catalog](../examples/portal/process.yaml) and the [Research catalog with prototyping](../examples/research-code/process.yaml).

## Worker instructions

Start with `flowkit guide`. To prepare an assignment, first request context for the instance or selected skill. To pick up an existing run, call `resume` with its ID. Read the `instructions` layers and their sources, the contract, the input materials, and the available calls. A catalog supplies shared package and instance instructions first, followed by the selected skill's instructions. The `caller` instructions apply to the caller. A child worker loads its instructions by its own run ID. If work is interrupted, save a short `run.checkpoint` with the progress made and the next action.

[Commands and operation fields](cli.md)
