# Workspaces, instructions, and sessions

Create a local workspace with `flowkit init DIR`. Run commands from that directory, or use `flowkit --workspace DIR` before the subcommand. Install local packages in dependency order. In FlowKit 0.9.0, use the exact installed package key (`EXACT`, for example `reading-notes@1.0.0`) when creating a project:

```bash
flowkit --workspace WORKSPACE install PACKAGE_DIR
flowkit --workspace WORKSPACE project templates EXACT
```

Choose a template that fits the request without assuming a project process or mode in advance. If the selected template defines `language_question` and the language for responses and new materials has not been agreed, ask the user that question before creating the project. Do not infer the project language from the package or the current conversation. If the choice is already known, do not ask again. For example, to choose English, run this from the workspace:

```bash
flowkit project create EXACT TEMPLATE ID PATH --language English
```

A language name or a code such as `pt-BR` is valid. After trimming leading and trailing spaces, the value must be 1 to 64 characters long: letters, digits, single spaces, and hyphens between words. If you omit the language for a template that asks for it, the CLI returns the same question with `invalid_arguments` and `field: language` before writing anything. Get the user's answer and rerun the command with the argument; the command does not read stdin. For an older template without `language_question`, use `flowkit project create EXACT TEMPLATE ID PATH` without `--language`: the command rejects that option. If no template fits, do not copy an old instance as a substitute.

Create the project at a new location outside the package. The CLI writes `instance.yaml`, the listed authored files, and only the empty material map, work tree, and plans declared in `resources`. For a template that asks about language, the selected language goes into a language rule in the generated text, not into filenames or YAML configuration. The receipt returns it in the `language` field. Check the rule in the usual project context. In development templates, it is in `project.md`; for wikis, in `rules/local.md`; and for labs, in `method.md`. Different projects in the same workspace can use different languages. Tell the user which language was selected when you create the project.

Creation does not publish notes from role templates or register the project. Review the generated files, fill in local rules, and clarify only what affects the result. Set the parent, attachments, and external skill applications in this project's configuration. Declare each external application at the exact path of the calling skill. Then register the directory. For an existing instance, you can pass the configuration file or the directory. The parent must be registered in the same workspace.

```bash
flowkit --workspace WORKSPACE register PATH
flowkit --workspace WORKSPACE instances
flowkit --workspace WORKSPACE instance move ID --parent PARENT --expected-config DIGEST
```

To remove the parent, use `--root` instead of `--parent PARENT`. For other declared configuration changes, use `register ... --expected-config DIGEST`. If the source bytes of an installed package have changed, assign the package a new version before installing it.

## Skills in the agent's local directory

By default, an instance does not create local `SKILL.md` files. Choose names in `native_skills.entries` for the current project. Use `space.native_skills` for defaults inherited by registered descendants.

```yaml
native_skills:                        # Policy for the current project.
  directory: .agents/skills           # Directory relative to the project.
  entries:                            # Local names for installed skills.
    flowkit:                          # Local entry named flowkit.
      package: core@0.4.0             # Exact package version with a standalone skill.
      skill: flowkit                  # Full instructions from the package.
    review-guide:                     # A separate local name.
      skill: discuss.review           # Full instructions for the skill application in the project.
```

Set `{enabled: false}` under an inherited name in the local policy to disable that entry. Registration reconciles local files only for the project being registered. For an existing project, run `native-skills preview PROJECT`, then use the returned digest with `native-skills sync PROJECT --expected-plan DIGEST`. Add `--recursive` to both commands to include registered descendants. Resolve conflicts with local files before writing. User-created skills retain their contents.

## Read within an exact scope

```bash
flowkit context SOURCE
flowkit context SOURCE --view ontology
flowkit instructions pkg:core@0.4.0 'extension.yaml#/context/views/ontology'
flowkit skill children SOURCE CATALOG_PATH
flowkit skill describe SOURCE CATALOG_PATH.CHILD
flowkit skill instructions SOURCE CATALOG_PATH.CHILD
```

A skill can have different applications under two parent skills. Each path component after the first selects a declared `use`. A path of the form `ANCESTOR::EXPORT` selects an explicit export on the current inheritance route. For an external application, `SOURCE` remains the calling project; the selected owner supplies the external procedure and its instance's local resources. In a declaration, `context:project/VIEW` refers to a named view of the registered source project. `parent:/brief` refers to the active brief of the immediate parent application. These addresses are used when assembling instructions. To read directly from the package, use the `instructions` command shown above.

Use `flowkit operations` for a list of operation families and `flowkit operations OPERATION` for an operation's inputs. Read a specific `context` view or named part of a skill when you only need that information. Quote arguments containing `#`, `>`, spaces, or other shell-special characters.

## Sessions and call records

Run `flowkit session open SOURCE` to get the required context of the registered project along its inheritance route. Add `--context` only if you need the expanded opening context. Do not request fragments you already received. To extract the session key and opening call ID programmatically, use the global `--format yaml` option. Pass the returned key with `--session KEY`. When handing off work to a separate worker, give them the source session and call ID. For a saved assignment, use the two-command entry described in the [work reference](work.md#hand-off-an-assignment). To open a session for a skill path, the worker runs `flowkit session open SOURCE --parent KEY --parent-call CALL --skill CATALOG_PATH.CHILD` and keeps the new key. The selected path supplies the worker's instructions, and the source project's rules follow the route from the root to the project at any depth. Include `--parent-call CALL` in a recorded command if it accepts the option, to link it to the initiating call. In the assignment, explicitly identify the source project, the worker's target instance, and the workspace.

Export diagnostics on request. Start with a summary and check the contents before sharing:

```bash
flowkit diagnostic report KEY --summary --output report.md
```

A full local report (`flowkit diagnostic report KEY --output report.md`) may contain private data. It shows the exact recorded calls, the instruction fragments delivered and their sources, results, and state after each call, including the original bytes of older versions. Use it as evidence of recorded FlowKit events. Collect evidence of external tool actions and actual human decisions separately.

For an existing workspace, see [upgrading the package and CLI](upgrades.md) for compatibility checks, explicit adoption of a supported older schema, and verified package changes.
