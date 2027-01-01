# In which file does a mechanism live?

Start from the command. Each command is an entry in one module of `flowkit/kernel/commands/`, and the first function of that entry shows which area does the work. The areas are folders beside it in `flowkit/kernel/`; everything that knows an agent environment is in `flowkit/adapters/`; everything an agent reads as instructions is in `flowkit/extensions/core/`, not in the code. The tables below name the file for each mechanism. Which file may import which is a separate matter: [Which part of the kernel may use which?](layers.md)

## Four ways to a file

- **You have a command.** Search for its name in quotes: `grep -rn '"register"' flowkit/kernel/commands`. The entry `Command("register", …, _register)` stands at the end of the module and names the function above it.
- **You have an error code.** Search for the code in quotes: `grep -rn '"field_changed"' flowkit/kernel`. Every code is raised by name, and `errors.py` lists all of them.
- **You have a sentence from an answer.** Sentences of the kernel are in `commands/`, `context/` and `hooks/texts.py`. A sentence that is not there is an instruction and comes from `flowkit/extensions/core` or from the extension of the instance.
- **You have a file in a project.** The table in [Where is what stored, and what survives when it is lost?](stored-state.md) names its area.

Names of modules repeat between areas on purpose: `storage/api.py`, `state/api.py`, `search/api.py` and `secrets/api.py` are the doors of their areas. In the first three `service.py` beside the door is the default implementation; `secrets` has one implementation and no such file.

## The entry of the kernel

| File | Mechanism |
|---|---|
| `kernel/api.py` | Table of commands `COMMANDS`, `dispatch`, the object `Kernel`, `Services`, checks of the project approval |
| `kernel/errors.py` | `KernelError(code, message, details)` and the list of codes |
| `kernel/commands/base.py` | `Command` and the helpers that declare arguments |

## Commands

One module for each group; the module name is the entry in `AREAS` of `api.py`.

| File in `kernel/commands/` | Commands and what else it does |
|---|---|
| `project.py` | `status`, `init`, `allow`, `revoke`, `allow-path`, `revoke-path`, `sync` |
| `extensions.py` | `extensions`, `validate`, `connect`, `disconnect`, `install`, `uninstall`, `approve`, `unapprove`, `upgrade` |
| `context.py` | `open`, `brief`, `ack`, `reset`: the texts for an agent |
| `storage.py` | Notes: `check`, `register`, `accept`, `revert`, `note-status`, `describe`, `forget`, `read`, `map`, `ignore`, `types`, `link`, `unlink`, `links`, `relink`, `problems` |
| `state.py` | `state`, `set`, `reopen`, `move`, `setup-git`, `merge-file`; also the list of works in an entry |
| `work.py` | `call` and all `assignments.*` |
| `search.py` | `search`, `index`, `fetch-model` |
| `following.py` | `follow`, `unfollow`, `watchlist`, `changed` |
| `hooks.py` | `wait`, `notices`; joins change rules and events to storage |
| `config.py` | `config`, `settings`, `rules` |
| `secrets.py` | `secrets`, `set-secret`, `allow-secret`, `revoke-secret` |
| `programs.py` | `programs`, `run`, `service-enable`, `service-disable` |

The other modules of the folder are helpers and declare no command:

| File | Mechanism |
|---|---|
| `consent.py` | What a person sees before they answer `yes` |
| `limits.py` | Pages of lists: `limit`, `offset`, `total` |
| `folders.py` | Registering a whole folder |
| `merging.py` | Which files `merge-file` may touch |
| `search_models.py` | What several commands tell about models |
| `closed_works.py` | Closed works as documents for search |

## Foundation

| File in `kernel/` | Mechanism |
|---|---|
| `io/files.py` | Reading and writing inside a folder without following links, atomic publication, the project lock and task locks |
| `io/content.py` | Digests, differences, writing several files as one change |
| `io/paths.py` | Form of paths, the folders of the user, finding the project |
| `io/yaml.py` | The YAML dialect: reading, canonical writing, editing with comments kept, unfinished merges |
| `io/store.py` | The database of the project on this machine |
| `io/git.py` | Running git |
| `io/kept.py` | Costly objects between commands |
| `fields.py` | Names, versions and fields of all YAML descriptions |
| `schema.py` | JSON Schema and the short form of contracts |
| `config.py` | `config.yaml` of the user and the search options a project may change |

## Extensions and projects

| File in `kernel/` | Mechanism |
|---|---|
| `extensions/manifest.py` | Form of `extension.yaml` and its short forms |
| `extensions/model.py` | One loaded extension as values, wherever its files come from |
| `extensions/state_parts.py` | How a manifest declares state |
| `extensions/checks.py` | Everything declared really exists |
| `extensions/contracts.py`, `extensions/templates.py` | Contracts with the defaults of Core; placeholders in texts |
| `extensions/assemblies.py` | Named parts of texts |
| `extensions/programs.py` | Command line and address of a program |
| `extensions/sources.py`, `extensions/store.py` | Fetching from git, a folder or FlowKit itself; the installed versions |
| `extensions/approvals.py` | What a person allowed on this machine |
| `project/config.py`, `project/instance.py` | `flowkit.yaml` and `instance.yaml` |
| `project/mapfile.py` | The canonical text of `map.yaml` |
| `project/tree.py` | Loading a project: addresses, visibility, broken instances |
| `project/locations.py` | Places and other paths that may lie outside |
| `project/connect.py`, `project/moved.py` | Connecting folders; finding a folder that was moved by hand |
| `project/pointer.py` | The line in `AGENTS.md` for agents without a plugin |

## Notes and secrets

| File in `kernel/storage/` | Mechanism |
|---|---|
| `model.py` | What storage tells others: changes, links, results of a check |
| `map.py`, `maps.py` | One map as values; all maps of a project through a cache |
| `register.py` | The states of a note, and `register`, `accept`, `revert` |
| `check.py`, `scan.py`, `digests.py` | Comparing files with the map; which files count; digests that are not computed twice |
| `shadow.py` | Copies of the last registered texts |
| `archive.py` | Editions kept for pinned references |
| `refs.py`, `links.py` | Form of a reference; links and dependents |
| `prose.py`, `prose_index.py` | Links in the text of notes |
| `describe.py`, `definitions.py` | Folders, descriptions; types and relations |
| `transfer.py`, `relink.py`, `crossing.py` | Notes that change their instance; instances that change their address; files two maps claim |
| `unread.py` | What cannot be read and may hold references: naming it in `not_checked`, or refusing a change that needs all references |
| `problems.py`, `report.py` | Disorder in notes; what the agent is told after a registration |

| File in `kernel/secrets/` | Mechanism |
|---|---|
| `stores.py` | Where a secret lies and how it is found |
| `api.py` | Needs, permissions, handing over |
| `masking.py` | Taking secrets out of what code answers |

## State and search

| File in `kernel/state/` | Mechanism |
|---|---|
| `parts.py`, `kinds.py` | What a kind of state has to provide; the kinds that exist |
| `works.py`, `work_rules.py`, `closing.py` | Works: changing, when one may begin, the archive |
| `records.py`, `document.py` | The two other kinds |
| `changing.py`, `ops.py` | The command `set` and its operations |
| `memory.py` | Which fields a session has seen and which works it has open |
| `files.py`, `disorder.py` | Reading a file of the state or the archive; damaged files and works that name no work or wait for each other, for `status` and `problems` |
| `merge.py`, `merge_files.py`, `git.py` | Merging by field, whole files, and the connection to git |
| `held.py` | References to notes that state keeps |

| File in `kernel/search/` | Mechanism |
|---|---|
| `pipeline.py` | The order of the steps of one search |
| `index.py`, `catalogue.py`, `notes.py` | Keeping the index equal to its sources |
| `markdown.py`, `chunk.py` | Splitting documents |
| `normalize.py`, `lexical.py` | Search by words |
| `semantic.py`, `vectors.py`, `embedders.py` | Search by meaning |
| `models.py`, `inference.py`, `optional.py` | Known models, running them, packages they need |
| `fusion.py`, `careful.py`, `graph.py` | Joining lists, reading again, following links |
| `scope.py`, `fragments.py`, `describe.py` | Where to search; the shown part of a text; the answer |
| `defaults.py` | The parts used when nothing else is registered |

## What agents read, and what sessions remember

| File in `kernel/context/` | Mechanism |
|---|---|
| `render.py` | Builds the answer of `open`, `brief` and a delegated assignment |
| `providers.py`, `entry.py`, `works.py` | Sections of an entry |
| `routing.py`, `parts.py`, `bindings.py` | From an address to a skill; expanding its text; the layers of instructions |
| `inputs.py` | The brief |
| `rules.py` | Local rules in effect |
| `sources.py`, `maps.py`, `state.py` | Texts of the project, maps and state inside instructions |
| `document.py`, `fitting.py` | The finished text; leaving out sections that do not fit |

| File in `kernel/sessions/` | Mechanism |
|---|---|
| `delivery.py` | Texts whose arrival was confirmed |
| `assignments.py`, `attachments.py` | Tasks for other sessions and their files |
| `receipts.py` | Repeated requests |
| `notices.py` | Notices for notes that rely on a changed one |
| `outside.py` | Edits a session did not make |
| `homes.py` | Recognizing an instance whose folder was moved |

## Code of extensions, and changes

| File in `kernel/` | Mechanism |
|---|---|
| `operations/call.py` | Who may call, what goes in, what is kept |
| `operations/handler.py` | The process of an operation |
| `operations/upgrade.py` | `migrate` and the switch to another version |
| `programs/launch.py`, `programs/runs.py` | Running a program; which ones run |
| `programs/services.py`, `programs/systemd.py` | Keeping one running |
| `hooks/rules.py`, `hooks/effects.py` | Which change rule applies; carrying it out |
| `hooks/recorder.py`, `hooks/noticed.py`, `hooks/arrivals.py`, `hooks/works.py` | What becomes an event |
| `hooks/changelog.py`, `hooks/news.py`, `hooks/signals.py` | Keeping events, whom they concern, waking |
| `hooks/following.py`, `hooks/feed.py` | What a session is bound to and what it hears |
| `hooks/wait.py`, `hooks/outside.py`, `hooks/log.py` | Waiting; edits nobody registered; doing things once |
| `hooks/texts.py` | The sentences about changes |

## Wrappers and plugins

| Place | Mechanism |
|---|---|
| `adapters/cli/` | `main.py` runs a command, `parser.py` builds the arguments, `render.py` prints, `consent.py` asks, `session.py` chooses a session key, `progress.py` shows how far a download is |
| `adapters/mcp/` | `server.py` reads and writes messages, `calls.py` finds session and project, `tools.py` makes tools from commands |
| `adapters/hosts.py` | The list of known environments |
| `adapters/claude/host.py`, `adapters/codex/host.py` | What only this environment needs |
| `adapters/common/` | Everything the wrappers share: `host.py` (protocol and hook runner), `agent.py` (the key of a session), `payload.py`, `projects.py` and `sessions.py` (what the environment sent, the project and the session behind it), `entry.py` (texts at the start), `registration.py`, `edits.py` and `notes.py` (an edit and what the agent is told of it), `watching.py` and `bindings.py` (watched files, waking), `budget.py` and `render.py` (size and form of an answer) |
| `plugins/claude/` | `.claude-plugin/plugin.json`, `.mcp.json`, `hooks/hooks.json`, `scripts/launch.sh`, one skill |
| `plugins/codex/` | `plugin.json`, `mcp.json`, `hooks/hooks.json`, `scripts/launch.sh`, one skill |
| `.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json` | How the two environments find the plugins in the repository |

A plugin has no logic. Its hooks and its MCP server start the program `flowkit` with the words `hook claude` or `mcp claude` (in Codex `codex`), and the work is done in `adapters/`: [What does a wrapper do, and what does the kernel not leave to it?](wrappers.md)

## Tests

| Folder | What it covers |
|---|---|
| `tests/kernel/` | One folder for each area, with its name, and a few more: `io/` and `schema/` for the foundation, `adapters/` for the command line, `work/` for assignments and attachments. `errors.py`, `fields.py` and `config.py` have no folder. Two files stand above them: `test_kernel_architecture.py` (borders) and `test_kernel_replacement.py` (other services in the place of the default ones) |
| `tests/adapters/` | Command line, MCP server, hooks and plugins against recorded forms of messages; `fake_host.py` is a complete wrapper for an environment that does not exist |
| `tests/extensions/` | Core, `authoring` and the examples |
| `tests/docs/` | Examples and links in the documents, and that the command reference is current |

To see how a mechanism is meant to behave in an odd case, read its test before its code: the names of the tests are sentences. How to run them is in [How do I test a change of FlowKit without touching my own data?](../scenarios/test-a-change.md)

## Places that look right and are not

`flowkit/runtime`, `flowkit/engine`, `flowkit/codex`, `flowkit/cli.py`, `plugins/flowkit`, `process/`, `archive/`, `tests/engine`, `tests/fixtures` and the test files directly in `tests/` belong to an older program that is still installed as `flowkit-legacy`. A search for a word often finds them first. Nothing in the kernel or in the wrappers uses them, so a change there has no effect on the command `flowkit`.

## One change traced through the map

You want the answer of `register` to say something more about a new note. `grep` finds `Command("register"` in `commands/storage.py`. Its function calls `storage.register(...)`, whose default is in `storage/service.py` and leads to `storage/register.py`, where the status of a note is decided. What the agent is told about the result is put together in `storage/report.py`, so the new sentence belongs there, and its test in `tests/kernel/storage/test_kernel_register.py`. If the sentence should appear only when a plugin registered the edit by itself, the place is another one: the hook shows its own few lines from `adapters/common/notes.py`.
