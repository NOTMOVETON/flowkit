# Getting started with a project · FlowKit 0.8.2

Install the package you need from the source tree or a source archive. All three are independent and rely on `core@0.3.9`, which `init` installs. Each package contains instructions and documented templates, not project working directories.

| Package | Template | Purpose |
|---|---|---|
| [code-process@0.7.3](code-process/README.md) | `development` | Start with code or documentation and return to either task later |
| [wiki@0.7.3](wiki/README.md) | `space` | Bring together the knowledge in a wiki branch |
| [research@0.7.3](research/README.md) | `laboratory` | Check sources and hypotheses |

## Choosing a language

The instructions and templates themselves are written in English. When creating a project, the agent asks, “Which language should I use for replies and new materials?” Pass the answer once with `--language`. If the assignment already specifies a language, the agent does not ask again. Without an answer, the command shows the question and creates no files.

For development, the choice is stored in `project.md`; for wikis, in `rules/local.md`; and for research, in `method.md`. A one-off request for a different language does not change the project rules. When handing a task to an external agent, distinguish the language of the reply to the requester from the language of the material that stays with the owner.

## One project, different assignments

Run this Bash example from the repository root with a temporary workspace:

```bash
W=$(mktemp -d)
fk() { flowkit --workspace "$W" "$@"; }
flowkit init "$W"
fk install extensions/code-process
fk project templates code-process@0.7.3
fk project create code-process@0.7.3 development atlas "$W/atlas" --language English
fk register "$W/atlas"
fk session open atlas --context
fk skill brief atlas document
fk skill brief atlas implement
```

`project templates` shows what each file is for and what goes into it. `project create` fills in the ID, creates the declaration and author-editable files, and creates an empty map, work tree, and plans. Before registering a real project, clarify its scope in `project.md` and its settings in `implement.md`. Existing files are not overwritten. Register the project once, not every time the assignment changes.

“Describe how the card behaves” does not authorize code changes. “Fix ISBN validation” does not require writing a reference guide first. You can return to the guide later. To assign a single step to the architect alone, see [connecting to the laboratory](../examples/architecture/README.md) and [RSVP](../examples/rsvp/README.md).

Installing a package does not switch existing instances, change note types, or merge graphs. For existing projects, use the [upgrade preview](../process/knowledge/contracts/technical/19-workspace-upgrade.md), not `project create`.
