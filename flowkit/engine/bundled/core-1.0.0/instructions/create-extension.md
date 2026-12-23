# Create an extension

Begin with a practice that helps someone accomplish a recurring task. Try it on real examples and identify one useful result. A local instruction may be enough for a project-specific rule. An extension makes a practice available across projects.

Choose a package ID, initial release and primary process. Create a dedicated source directory outside the test project. Give each skill a short description, bounded input and output contracts, and Markdown instructions that explain how to perform the work and judge the result. For a first method, try a reading-note check that compares a claim with a passage. Put the procedure in `instructions/check.md`.

> Compare the claim with the passage. Preserve numbers, units and qualifications. Choose `supported` when the passage provides enough evidence. Otherwise choose `needs-evidence`. Explain which words support the claim or what evidence is missing.

Declare the package in `extension.yaml`.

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
          verdict: {type: string, enum: [supported, needs-evidence]}
          reason: {type: string, pattern: '\S', description: Supporting words or missing evidence.}
```

When another independently useful result emerges, such as extracting a claim, declare its own skill and contracts. Use `use: [check]` to show the checking contract to its caller. Select shared Markdown with named `assemblies` and ordered `assemble` lists. Select style, behavior and delegation guidance explicitly, and set `delegation.context` when a worker needs selected parent materials. Add state or registered code only to meet an actual requirement. Review a handler and obtain execution trust before running it.

Create a disposable test project and install the extension from its source directory.

```bash
demo="$(mktemp -d)"
flowkit-engine --root "$demo" init
flowkit-engine --root "$demo" validate ./reading-notes
flowkit-engine --root "$demo" install ./reading-notes
```

Try the package with two independent instances by setting the test project's `flowkit.yaml` as follows.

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

Confirm that only the team instance includes its quotation rule. Execute a supported claim and a claim contradicted by the passage. Verify that missing fields and unrecognized fields fail the input contract. Check both the output shape and the reasoning itself. Try the practice as a user in a fresh session.

To revise the procedure, edit the source and increment the version to `0.1.1`. Validate and install the new release alongside the old one. Switch the selected test instance using the expected old release and repeat the checks. Confirm that the other instance still gets the original version and that the local addition remains effective. Existing project notes and state stay with their instances. Return the exact package release, source directory and observed verification results, including the limitations that remain.
