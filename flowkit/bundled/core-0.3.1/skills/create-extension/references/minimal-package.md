# Minimal package and acceptance commands

This package supplies one manual skill. The example uses explicit assemblies and no saved state. Give the example a new name or version if that exact ID is already in use.

`extension.yaml`

```yaml
id: editor-notes                    # Identifies this local package.
version: '1.0.0'                   # Pins the contents of the first release.
process: process.yaml              # Loads the skill registry.
```

`process.yaml`

```yaml
skills:                             # Registers standalone skills by name.
  inspect-note:                     # Selects the inspection procedure.
    source: skills/inspect-note/SKILL.md # Supplies metadata and body.
    views:                          # Separates selection, contract, and execution.
      header: {file: 'skill:/source#/frontmatter/name'} # Shows the chosen name.
      brief: {text: 'Return the note path and the statement that needs evidence.'} # Gives the return contract.
      full:                          # Assembles the complete skill.
        assembly: [contract, steps] # Delivers the amount needed by a fresh agent.
        contract: {include: 'skill:/brief'} # Preserves a configured effective brief.
        steps: {file: 'skill:/source#/body'} # Includes the actual procedure.
```

`skills/inspect-note/SKILL.md`

```markdown
---
name: inspect-note
description: Identify the factual statement in a local note that most needs evidence.
---

Read the note named by the user. Identify a concrete factual statement whose evidence is missing or unclear. Return its location and the kind of source needed to evaluate it.
```

`INSTANCE_DIR/instance.yaml`

```yaml
id: editor-demo                     # Identifies this instance across commands.
extension: editor-notes@1.0.0       # Selects the installed package version.
context:                            # Declares the project's available entry views.
  views:                             # Names the project views.
    entry: {text: 'Choose inspect-note to identify a missing source.'} # Starts the local scenario.
```

Use a new local directory for the workspace. The commands below assume the package and instance files already exist.

```bash
flowkit init WORKSPACE
flowkit --workspace WORKSPACE install PACKAGE_DIR
flowkit --workspace WORKSPACE register INSTANCE_DIR
flowkit --workspace WORKSPACE context editor-demo
flowkit --workspace WORKSPACE skill describe editor-demo inspect-note
flowkit --workspace WORKSPACE skill instructions editor-demo inspect-note
```

Verify that describe returns the name and promised result, while full delivers the procedure. Select a nonexistent occurrence and check that the error identifies the failed choice. When replacing this example with a saved workflow, develop one real assignment and one verifiable result, then exercise the applicable transitions and check the saved state. Add a negative case tied to your subject, such as a stale work revision or an unacceptable input.

If the user requests local discovery, add only the selected entry to the instance configuration. This example uses the normal project occurrence.

```yaml
native_skills:                        # Applies local installation in this instance.
  entries:                            # Chooses the visible local names.
    inspect-note:                     # Sets the generated directory and native name.
      skill: inspect-note             # Resolves the selected full view in this project.
```

Re-register with the actual configuration digest, then open the generated `.agents/skills/inspect-note/SKILL.md` and run its command. A project with no local choice still exposes the same FlowKit skill.
