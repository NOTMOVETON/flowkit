# Workspace, instructions, and sessions

Set up a local workspace with `flowkit init DIR`. Run its commands from that directory or prefix each command with `flowkit --workspace DIR`. Install local packages in dependency order. For a new project in FlowKit 0.7.0, use the exact installed package key (`EXACT`, for example `reading-notes@1.0.0`):

```bash
flowkit --workspace WORKSPACE install PACKAGE_DIR
flowkit --workspace WORKSPACE project templates EXACT
flowkit --workspace WORKSPACE project create EXACT TEMPLATE ID PATH
```

Choose a template that fits the request; do not assume a process or project mode. Create outside the package in a fresh destination. The CLI writes `instance.yaml`, the listed author files, and only the empty material map, work tree and roadmaps declared under `resources`. It does not create notes from material role templates or register the project. If the package has no matching template, do not copy an old instance as a substitute.

Review the generated files, fill in local rules, and clarify only choices that affect the outcome. Set any parent, connections and external skill uses in this project's configuration; external uses belong at the caller's exact occurrence. Then register the directory. For an existing instance you can give its configuration file or directory. Each parent is a registered instance in the same workspace.

```bash
flowkit --workspace WORKSPACE register PATH
flowkit --workspace WORKSPACE instances
flowkit --workspace WORKSPACE instance move ID --parent PARENT --expected-config DIGEST
```

Use `--root` in place of `--parent PARENT` to remove an existing parent. Use `register ... --expected-config DIGEST` for other declared configuration changes. If installed source bytes change, give the package a new version before installing it.

## Choose skills for a local agent catalog

An instance creates no local `SKILL.md` files by default. Choose names in `native_skills.entries` for the current project. Use `space.native_skills` for the defaults inherited by registered descendants.

```yaml
native_skills:                        # Applies this policy to the current project.
  directory: .agents/skills           # Selects a directory relative to this project.
  entries:                            # Chooses the local names to install.
    flowkit:                          # Places a local entry under the flowkit name.
      package: core@0.3.6             # Pins the standalone definition's package version.
      skill: flowkit                  # Reads its complete packaged instruction.
    review-guide:                     # Places a local entry under a separate name.
      skill: discuss.review           # Reads the complete project-specific application.
```

In the local policy, `{enabled: false}` under an inherited name disables it. Registration reconciles only the registered project's local files. For an existing project, run `native-skills preview PROJECT`, then `native-skills sync PROJECT --expected-plan DIGEST` with that digest. Add `--recursive` to both commands to include registered descendants. Review any local-file conflict before proceeding. Existing user-owned skills retain their contents.

## Read an exact scope

```bash
flowkit context SOURCE
flowkit context SOURCE --view ontology
flowkit instructions pkg:core@0.3.6 'extension.yaml#/context/views/ontology'
flowkit skill children SOURCE CATALOG_PATH
flowkit skill describe SOURCE CATALOG_PATH.CHILD
flowkit skill instructions SOURCE CATALOG_PATH.CHILD
```

A skill can have distinct applications within two parent skills. A path component after the first selects a declared `use`. A path like `ANCESTOR::EXPORT` chooses an explicit export on the current ancestry route. In an external application SOURCE is still the calling project; the selected owner supplies the external procedure and its instance-local resources. `context:project/VIEW` in a declaration addresses a named view from the registered source project. `parent:/brief` addresses the effective brief of the immediate parent application. These addresses are used by assemblies, while direct package reads use the `instructions` command above.

Read `flowkit operations` for available families and `flowkit operations OPERATION` for the operation inputs. Read separate `context` views or named skill parts when only those details are needed. A CLI argument containing `#`, `>`, spaces or shell-sensitive characters should be quoted.

## Observe actual calls

Open `flowkit session open SOURCE` for the required context of the registered project route. Add `--context` for its extended entry. Use global `--format yaml` to extract the key and opening call ID programmatically. Use the returned `--session KEY`. If the work was handed to a separate performer, pass the originating session and call ID. That performer runs `flowkit session open SOURCE --parent KEY --parent-call CALL --skill CATALOG_PATH.CHILD` and keeps the new key. The selected path supplies its executor instructions while source project rules follow the root-to-project route at every depth. Use `--parent-call CALL` on a recorded command to identify its initiating call where the operation accepts it. The original source project, worker's target instance and workspace remain explicit in the handoff.

```bash
flowkit diagnostic report KEY --output report.md
```

The report shows exact recorded calls, rendered instruction fragments, their sources, results and post-state. Use it for evidence of recorded FlowKit events, including source bytes from previous versions. Keep separately collected evidence for external tool actions and the actual human decision.

For installations that already have a workspace, [package and CLI upgrades](upgrades.md) describes the compatibility check, explicit adoption of a supported legacy schema, and verified package changes.
