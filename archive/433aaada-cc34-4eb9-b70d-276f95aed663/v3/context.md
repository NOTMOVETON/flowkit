---
id: 433aaada-cc34-4eb9-b70d-276f95aed663
type: core.note@0.3.9
version: 3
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
    id: 433aaada-cc34-4eb9-b70d-276f95aed663
    kind: note
    version: 1
- relation: core.based_on@0.3.0
  target:
    id: 433aaada-cc34-4eb9-b70d-276f95aed663
    kind: note
    version: 2
---
# What context does an agent receive for a given skill?

FlowKit resolves the complete route in the current project before selecting any text. In the [example workspace](../../../../examples/engine/workspace/flowkit.yaml), only `lab.code.discuss.architecture` offers the investigator's contract. The same package also supports `lab.code.architecture` and `sandbox.code.discuss.architecture`. Neither route adds that contract.

## Choose a reader

| Request | What the reader receives |
|---|---|
| Open the root | Entry instructions and catalogs for the configured entry instances in order. The map lists available spaces and instances. |
| Open a space | A scoped map and the space's own description and instructions. |
| Open an instance or skill | Missing entry context, the selected project's rules, and the instance entry and catalog. A skill adds the supplied values and its execution sections. |
| Ask for a brief or expose a skill through `use` | Description, input and output contracts, extra required fields for this route, and any local guidance for the caller. The executor receives the method and nested calls separately. |
| Open a delegated assignment | Its explicit `delegation.context`, assigned values and full target skill on this route. The child can request other permitted materials later. |

A catalog lists names and short descriptions for skills and operations, plus declared types and relations. The route through `discuss` selects how to use `architecture`. It does not execute `discuss` or load that skill's method. Ancestor spaces do not inject their rules. Reading a contract starts neither a handler nor a subagent.

## Compose in declaration order

1. Read the selected skill's sections in YAML order. In `assemble`, resolve section-local names first. Expand nested groups in list order and preserve repeated references. Resolve each `file` relative to the package or project that declares it. An explicit `core.execution` reference selects the named Core assembly.
2. Render each schema in a YAML fence, then its explanatory fragments. Preserve the source of a schema file including comments. Remove shared indentation for an inline schema. A particular use can require more of the declared fields through `required_inputs`. Show those names separately and enforce both constraints.
3. At `use`, show each target's public contract. At `operations`, show the public contracts for the selected operation names. Keep handler paths out of the response. A skill's list controls display. Any permitted operation of the instance remains callable by name.
4. Compose the target method, then the selected use's execution additions. Apply the instance's `replace` and `append` only at the exact local route. For example, `append: [use.research]` exposes the research contract and the caller's instructions at this point.
5. For a child, assemble the target's `delegation.context` with that route's local additions. Missing delegation settings contribute no extra parent material.

Fail with the affected route and reference when a name cannot be resolved, a group recurses, or a replacement matches zero or multiple positions. Keep task values separate from the resolution of assembly names or paths.

## Add a rule to one route

In the example, `lab.code` defines a local alias under `use.research` with `target: lab.research.investigate`. Its `assemble` list supplies the [caller's rule](../../../../examples/engine/workspace/caller.md). The instance appends `use.research` only at `instructions.discuss.architecture`. The two packages can be installed and used independently. A caller can use the target address directly or select the linked route `lab.code.discuss.architecture.research`. In either case the executor receives the investigation method. A delegated investigation gets the selected investigation context without the discussion and architecture methods.

Public input and output contracts are assembled automatically. For a sentence in the method that needs a specific task field, use `{{ task.question }}`. A project-owned instruction may include an exact skill description such as `{{ lab.research.investigate.description }}`. Missing optional task values remain visible as missing. A field absent from a closed object definition is a configuration error. Substitutions run once. Project descriptions, repository instructions, schemas and supplied values remain literal.

## Include a small part of working state

An extension can use `state_fields` as a source alongside `file`, `text` and `assemble`. Select a nonempty list of distinct top-level properties declared in that extension's `state.schema.properties`. Use a summary or links if the full roadmap would be too large.

```yaml
assemblies:
  latest: {state_fields: [done]}
  resume: {file: instructions/resume.md}
instructions:
  assemble: [resume, latest]
```

In this excerpt the named assemblies belong to the extension and the instructions belong to a skill. Put the selection in the entry method to give it to the whole instance, or in one method for a narrower audience. The [operation](operations.md) owns the meaning of `done`. The engine renders a fenced YAML value with `instance`, `revision` and the selected `state` mapping. A missing property is omitted. Before the first save the mapping is empty. Values remain data, including any template-like text.

Read one snapshot per selected instance per response. Public contracts, previews and verification of a package do not fetch state. Keep state selectors out of contract explanations and caller guidance. Delegated work receives a state's projection only when its method or explicit delegate context includes it. A changed revision makes the entry fragment eligible for redelivery. See the [state examples](../../../../examples/engine/state-cases.yaml).

## Reuse delivered context

Within one retained session, omit unchanged implicit parents already acknowledged for the same project and scope. Check the rendered content so a changed instruction appears on the next open. An explicit skill always provides its execution instructions and current task. A parent cannot acknowledge context for a child. Request `full` to repeat all applicable parts. Reset delivery history if retention is uncertain.

A failed assembly records no delivery. If a configured UTF-8 byte limit is exceeded, report the offending fragment and size. Leave the source intact and return no truncated instruction or partial schema.

## Compare two calls

From the repository root, use a temporary copy so that installs and delivery history stay outside the source tree.

```bash
tmp="$(mktemp -d)"
cp -R examples/engine/workspace/. "$tmp/"
flowkit-engine --root "$tmp" install --bundled core@1.0.0
flowkit-engine --root "$tmp" install "$tmp/packages/demo"
flowkit-engine --root "$tmp" install "$tmp/packages/study"
flowkit-engine --root "$tmp" validate
flowkit-engine --root "$tmp" --session guide open lab.code.discuss.architecture
flowkit-engine --root "$tmp" --session worker open lab.research.investigate --mode delegated \
  --inputs '{"question":"Is this field required?","scope":"Current reference."}'
```

The first answer includes the investigator's input and output rules. The second includes the investigation method and the public contract of `check`. The [context cases](../../../../examples/engine/context-cases.yaml) give expected text and omissions for each reader.
