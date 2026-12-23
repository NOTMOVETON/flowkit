---
id: 372dd96e-60a1-48c8-9132-d8459064a475
type: core.note@0.3.9
version: 1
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
---
# How do I turn a working note into an extension?

Start with a useful practice. A reader writes a claim next to a source passage and checks whether the passage really supports it. Try that check on several existing notes. A single reusable decision with clear inputs and one outcome is enough for a first skill.

## Write the method and contract

Create a directory named `reading-notes` outside the test project. Give it two files. In `instructions/check.md`, write the instruction the reader's agent should receive.

> Compare the claim with the supplied passage. Preserve the numbers, units and qualifications. Choose `supported` when the passage provides enough evidence. Otherwise choose `needs-evidence`. Explain which words support the claim or what evidence is missing.

In `extension.yaml`, declare the exact release, its primary process and the skill. Contracts describe values. The Markdown explains how to judge the evidence.

```yaml
format: 1
id: reading-notes
version: 0.1.0
process: read
skills:
  check:
    description: Assess a reading note's claim against its source passage.
    inputs:
      schema:
        type: object
        additionalProperties: false
        required: [passage, claim]
        properties:
          passage: {type: string, pattern: '\S', description: Verbatim source passage.}
          claim: {type: string, pattern: '\S', description: Statement to assess.}
    instructions: {file: instructions/check.md}
    outputs:
      schema:
        type: object
        additionalProperties: false
        required: [verdict, reason]
        properties:
          verdict:
            type: string
            enum: [supported, needs-evidence]
            description: Whether the passage supports the claim.
          reason: {type: string, pattern: '\S', description: Supporting words or missing evidence.}
```

## Try two instances

Run these commands from the directory containing `reading-notes`. Use a disposable project so the example does not replace an existing project configuration.

```bash
demo="$(mktemp -d)"
flowkit-engine --root "$demo" init
flowkit-engine --root "$demo" validate ./reading-notes
flowkit-engine --root "$demo" install ./reading-notes
```

In this disposable project's `flowkit.yaml`, keep the Core entry and select the installed release twice. Only the team instance asks for an exact quotation.

```yaml
format: 1
entry: [core]
instances:
  core: {package: core@1.0.0}
  personal: {package: reading-notes@0.1.0}
  team:
    package: reading-notes@0.1.0
    assemblies:
      quote: {text: Include a short quotation from the passage in your reason.}
    instructions:
      check: {append: [quote]}
```

```bash
flowkit-engine --root "$demo" validate
inputs='{"passage":"The motor reaches 60 rpm at 12 V.","claim":"The motor reaches 60 rpm at 12 V."}'
flowkit-engine --root "$demo" --session guide open team.check --inputs "$inputs"
flowkit-engine --root "$demo" --session guide open personal.check --inputs "$inputs"
```

The two opens give executing agents their instructions, values and expected results. Inspect the team-only addition. Ask the agent to carry out each check. A supported result should identify the speed and voltage. Change the claim to 70 rpm and expect `needs-evidence`. Missing `passage` and an undeclared field should fail input validation. A valid verdict can still be wrong. Check it against the quoted source.

## Decide what to add

- For another independently useful result, such as extracting a claim, add a skill. Put `use: [check]` on that skill if its caller should see the checking contract. This keeps both methods callable in any order.
- For shared wording, name a Markdown file under `assemblies` and choose it with `assemble`. Select style and behavior explicitly. Use [delegation context](context.md) to specify what a separate executor needs.
- For a deterministic action, declare an [operation](operations.md). Keep source passages and state in the project. Review any code before granting it execution privileges.
- To try a change, edit the source package and raise its version to `0.1.1`. Install the new release alongside the old one. [Select the new release](packages.md) for the team only. Retest both instances and the local quotation rule. Keep the previous selection available until the new behavior is satisfactory.

Use [Core](using.md) to record the practice, evidence and unresolved choices as ordinary notes. A project can adopt the method without adopting the author's other tools or workflow.
