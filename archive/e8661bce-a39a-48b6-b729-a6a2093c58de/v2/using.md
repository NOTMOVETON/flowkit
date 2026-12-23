---
id: e8661bce-a39a-48b6-b729-a6a2093c58de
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
    id: e8661bce-a39a-48b6-b729-a6a2093c58de
    kind: note
    version: 1
---
# How do I work from the project root?

Start in the directory containing `flowkit.yaml`. Describe the result you need in ordinary language. For example, “Find the evidence for the motor speed in our reading notes. Keep the answer in this conversation.” The agent should choose the relevant instance, find and read the evidence, and answer with exact references. A request to find evidence gives no reason to create a note or start a separate worker.

## Get oriented once

With the [Codex adapter](adapter.md), use the available FlowKit tools for the project. In a terminal, open the same context directly. These examples use a fresh, disposable project with the minimal Core package.

```bash
demo="$(mktemp -d)"
flowkit-engine --root "$demo" init
flowkit-engine --root "$demo" --session guide open
flowkit-engine --root "$demo" --session guide open core.create-note
```

The first open gives the entry instructions and catalog. The second selects a method. Repeat the same session key while the agent retains its context. Use `--full` on an open when the earlier context may be gone. A new agent uses its own session. The [context guide](context.md) explains the difference between looking up a public contract and executing a skill.

In Codex, the plugin can deliver the first entry automatically. Inside an approved project, use `flowkit_open` with `{"address":"core.create-note"}` to get the same method. For a named operation, convert dots to underscores and add the `flowkit_` prefix. For instance, the CLI request `notes.save` below corresponds to `flowkit_notes_save` with the same argument object. The transport supplies the acting thread. Administrative commands stay with the owner.

## Save a note and use it later

When the owner asks to record a finding, look for an existing note that answers the same question. For the first save in this empty project, use the example UUID below. For your own note, generate a fresh UUID once. Keep the same ID and inputs if the original receipt was lost.

```bash
flowkit-engine --root "$demo" --session guide request notes.save \
  --args '{"instance":"core","id":"9834adc9-9af0-46c1-8c28-a877a8520f09","expected_version":0,"body":"Trial A measured 60 rpm at 12 V."}'
flowkit-engine --root "$demo" --session guide request search \
  --args '{"instance":"core","query":"60 rpm","depth":1}'
flowkit-engine --root "$demo" --session guide request notes.read \
  --args '{"instance":"core","ref":"9834adc9-9af0-46c1-8c28-a877a8520f09@1"}'
```

The save receipt establishes which edition was published. Search and read are shown for the next question. Inspect the cited evidence before relying on it. If the owner supplies a correction, use `core.update-note`, keep the ID, and pass the current version as `expected_version`. Follow [exact links](knowledge.md) to assess what else the correction affects.

## Give an agent a bounded assignment

Ask for a specific result and state any restrictions, such as “Use only these passages.” Open the skill's contract, collect the required values and decide whether separate work will help. The agent environment starts workers. FlowKit connects each [assignment](sessions.md) to the responsible session. A result that meets the field schema still needs a check against the actual evidence. Report unresolved gaps rather than treating an incomplete result as final.

When the same practice recurs, use `core.create-extension` and the [first extension walkthrough](authoring.md) to make it reusable.
