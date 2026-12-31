# FlowKit kernel specification

This is the working specification for the new FlowKit kernel. It turns the agreed decisions in
[`DECISIONS.md`](decisions.md) (Russian, authoritative on intent) into concrete formats,
commands and module boundaries. Where this file and `DECISIONS.md` disagree on intent,
`DECISIONS.md` wins; where `DECISIONS.md` is silent, this file decides.

The existing `flowkit/engine/` package is the source of reusable code and of behaviour that
does not change (context assembly, sessions and delivery, assignments, operation handlers,
receipts, the error shape). The old `flowkit/runtime/`, `flowkit/cli.py`, `flowkit/engine/`
and `flowkit/codex/` stay untouched until the cutover phase. New code must not import them:
copy and adapt what is needed.

## 1. Vocabulary

| Term | Meaning |
|---|---|
| kernel | Mechanisms: commands, storage, search, checks. `flowkit/kernel/`. |
| wrapper | Thin layer between the kernel and an agent environment: CLI, MCP server, Codex plugin, Claude plugin. `flowkit/adapters/`. |
| extension | A method: skills, instructions, operation code, type descriptions. No user data. |
| Core | The extension bundled with FlowKit and available in every project. |
| project | A folder with `flowkit.yaml`. The boundary of links and search. |
| instance | An extension applied to one concrete activity: a folder with `instance.yaml`, `map.yaml`, notes, state and local rules. |
| address | Dotted path of instance names by nesting: `robotics.arm`. |
| skill | What an agent opens to produce one kind of result. |
| brief | The single input of a skill. |
| setting | A value taken from the assignment, else the instance, else the extension default. |
| operation | Extension code run only through a FlowKit command. |
| program | Extension code that keeps running and that only a person starts (8.2). |
| note | An ordinary file in an instance folder. No front matter. |
| map | `map.yaml`: folders with descriptions and files with id, type, links, edition. |
| edition | Number of a registered version of a note. |
| state | Memory of the course of work; made of parts declared by the extension. |
| work | A record in the `works` state part. |
| session | One conversation of an agent with a project, identified by a session key. |
| binding | What makes events reach a session: it follows an instance, carries a work or wrote a note with a change rule (10.4). |
| assignment | A task one agent hands to another. |

## 2. Where things live

### 2.1 Per user

Resolved through `flowkit.kernel.io.paths`. `FLOWKIT_HOME`, when set, replaces all three roots
with `$FLOWKIT_HOME/{config,data,cache}` (tests always set it).

| Path | Content |
|---|---|
| `$XDG_CONFIG_HOME/flowkit/config.yaml` | User settings (search provider, defaults). |
| `$XDG_CONFIG_HOME/flowkit/secrets/` | Secrets of the user for all projects, one file each (8.1). |
| `$XDG_CONFIG_HOME/flowkit/approvals/` | Approved projects, approved extension code, approved external paths, secrets allowed for code. One private file per approval, never symlinks. |
| `$XDG_DATA_HOME/flowkit/extensions/<id>/<version>/` | Installed extensions (verbatim copy of the extension folder). |
| `$XDG_DATA_HOME/flowkit/extensions/index.yaml` | For each `id@version`: source, digest, install time. |
| `$XDG_CACHE_HOME/flowkit/models/` | Downloaded local search models. |

### 2.2 Per project

```
<root>/
  flowkit.yaml              project file (in git)
  <instance folder>/        any number, may nest (in git)
    instance.yaml           identity, settings, local rules
    map.yaml                folders and files
    state/                  state parts (default place)
    archive/                closed works, pinned old editions (default place)
    ...notes in ordinary folders...
  .secrets/                 secrets of the project, one file each, if there are any (8.1)
  .flowkit/                 machine-local cache, never in git
    store.sqlite3           sessions, delivery memory, assignments, receipts, notices, presence, events and
                            bindings (10.4), running programs (8.2)
    shadow/<address>/<id>   last registered text of each note (for diffs and revert)
    index/                  search index
    lock                    project lock file
    signals/                one small file per session that changes with its news (10.4)
    tasks/                  one lock file for each operation or report that is running
```

In a git repository `flowkit init` adds `.flowkit/` to `.gitignore` and does what `setup-git` does (6.4).
It also returns the line for agents without a plugin, `agents_line: {files, line}`, for `AGENTS.md` and for
`CLAUDE.md` if there is one; `--agents-file` appends it where it is missing (`agents_files_updated`).
`status` has `agents_hint` while neither file names FlowKit, and `git_hint` while `.gitattributes` asks for
the merge driver but the local git configuration lacks it, as after a clone. The project entry shows the
second one too.

## 3. Formats

All YAML is loaded with the safe loader rules of the engine (string unique keys, no merge keys,
no custom tags, depth 100, 100k nodes, files up to 16 MiB). Files that people edit
(`flowkit.yaml`, `instance.yaml`) are rewritten with comment-preserving round trip
(`ruamel.yaml`). Machine files (`map.yaml`, state, archive) are written in a canonical form:
block style, two-space indent, UTF-8, keys in the documented order, one trailing newline.
All writes are atomic (write to a temp file in the same folder, then rename).

### 3.1 `flowkit.yaml`

```yaml
format: 2
description: Personal knowledge wiki          # optional, short
instructions: Rules that apply at the root    # optional: text or {file: path}
extensions:                                    # what the project needs and where it comes from
  code:     {version: 1.0.0, source: "git+https://example.org/flowkit-code.git@v1.0.0"}
  research: {path: ../flowkit-research}        # working (development) mode, no version
instances:                                     # connected instance folders, relative to root
  - robotics
  - {path: robotics/arm, name: arm}
  - research
search: {external: false}                      # optional project override, see 9.4
```

- `core` never appears in `extensions`: the bundled Core is always used.
- An instance entry is a path string or `{path, name}`. `name` defaults to the last path
  segment; for path `.` it defaults to the extension id. Names match `[^\W_][\w-]*`
  (Unicode letters allowed), are unique among siblings and are compared case-sensitively.
- Address: names of enclosing connected instances, outermost first, joined by `.`, then the
  own name. An instance whose path is `.` encloses nothing for addressing purposes (its
  children are not prefixed by its name). An instance folder may not be the same as, or
  inside, the `state`/`archive` place of another instance.
- `source` kinds: `git+<url>[@ref][#subdir]`, a local folder path, `bundled`. Recorded so the
  project can be restored on another machine with `flowkit sync`. A folder is written relative to the
  project root when it lies inside the project or was given to `install` as a relative path; the index of
  the store keeps `relative: true` for the second case. Any other folder stays absolute. An absolute
  `source` or `path` is not portable: `status` marks the extension with `portable: false`, and `status`,
  `sync` and its error `sync_failed` name it in a `source_hint` or in the message.

### 3.2 `instance.yaml`

```yaml
format: 1
extension: code                 # required: extension id (version comes from flowkit.yaml)
description: Arm controller      # defaults to the extension description
project:                         # optional facts about the thing being worked on
  code: ../../arm-fw             # relative to the instance folder
  docs: docs
  rules: ../../arm-fw/AGENTS.md  # repository rules, delivered at instance-rule priority
rules: Local rules for every skill          # text or {file: path}
settings: {depth: deep}          # values for setting inputs
extensions: all                  # all | none | {only: [ids]} | {except: [ids]}; default all
places: {state: state, archive: archive}    # optional relocation, relative to the instance folder
state: {review: false}           # disable a state part
skills:
  implement:
    add: Extra rule for this skill              # text or {file}
    replace: {delivery: {file: rules/delivery.md}}   # replace a named assembly used by the skill
    use: {check: research.check}                # attach another skill under an alias
  roadmap: false                 # disable a skill
secrets: {search-key: service/key}           # names of secrets for needs of the extension; default: the need itself
types:                           # the instance's own note types
  meeting: {description: Notes of one meeting, when: After each call, template: templates/meeting.md}
```

What an instance may not change: skill input and output contracts, the meaning of extension
types and relations, operation code. A `replace` key must name an assembly the skill actually
uses (error `invalid_replacement` otherwise). Paths that leave the project root require an
approved external path (section 11).

A place lies inside the instance's own folder or, approved, outside the project; never in `.git`,
`.flowkit` or `.secrets` (`invalid_instance`), and never in the folder or a place of another instance, whose places
are not shared either (`invalid_location`). Only the instance that reaches into another one is broken.

`description` defaults to that of the extension. An instance of Core without one is listed with the
description its folder has in the map around it, else as "Notes in <folder>".

### 3.3 `map.yaml`

```yaml
format: 1
ignore: ["build/**"]             # optional globs of files that are never reported as unregistered; see 5.1
folders:
  decisions: {about: Accepted decisions with their reasons}
  questions: {about: Open questions for the owner, on_change: notify}
files:
  decisions/latency.md:
    id: latency
    type: decision
    about: Latency is treated as unknown
    links:
      based_on: ["research:dds-jitter@2"]
      about: [dds-overview]
    edition: 3
    digest: "sha256:…"
    on_change: {hint: Re-check the latency budget}
```

- Keys of `files` are paths relative to the instance folder, `/`-separated, sorted. Any file
  type may be registered; the digest is over raw bytes.
- `id`: `[^\W_][\w-]{0,79}`, unique in the instance, never changes on move or rename.
  The default id is a slug of the file stem (lower case, whitespace to `-`), made unique with
  a numeric suffix.
- `type` defaults to `note`. `about` is one line. Empty `links` and absent `on_change` are omitted.
- Never scanned as notes: `instance.yaml`, `map.yaml`, the state and archive places, folders of
  nested connected instances, `.git`, `.flowkit`, `.secrets`, dot-files, and `ignore` globs. In a git repository
  also what git ignores, except for the folder of the instance and the folders its map describes. In a
  folder with an `instance.yaml` that is not connected, FlowKit's own files are left out as well. Nor are
  the files that the configuration names: `instructions` of the project, and `rules`, `add`, `replace` and
  type templates of any instance. `register` refuses them with `ignored_path`, unless the map had the file
  before the configuration named it.

### 3.4 References

`[address:]id[@edition]`. Without an address the reference is to the same instance. Without an
edition it follows the current edition. References resolve only inside one project.

### 3.5 Extension manifest `extension.yaml`

```yaml
format: 2
id: research                     # [a-z][a-z0-9_-]*
version: 1.0.0                   # X.Y.Z
description: Answer questions with evidence
requires: {core: ">=1.0"}        # optional; comparison operators >=, >, ==, <, <=, comma-joined
entry: order                     # optional: assembly delivered when the instance is entered
assemblies:                      # named text parts, engine semantics (text|file|assemble|state_fields)
  order:  {file: instructions/order.md}
  method: {file: instructions/method.md}
skills:
  investigate:
    description: Answer a bounded question with evidence and limits
    inputs: contracts/brief.yaml          # optional; default is the Core brief
    outputs: contracts/report.yaml        # optional; default is the Core result
    instructions: {assemble: [method]}    # required; a string is shorthand, see below
    use: {check: {target: check}}         # optional routes, engine semantics
    operations: [record]                  # optional
    delegation: {context: {assemble: [method]}}   # optional
  frame: {description: Turn a short request into a full brief, outputs: contracts/brief.yaml, instructions: instructions/frame.md}
operations:
  record: {description: Save a source record, inputs: contracts/record-in.yaml, outputs: contracts/record-out.yaml, handler: scripts/record.py, timeout: 10, secrets: [search-key]}
programs:                        # what a person may start, see 8.2
  board: {description: A page with the works, run: [python3, programs/board.py], url: "http://127.0.0.1:8321/", secrets: [search-key]}
secrets:                         # what operations and programs need, see 8.1
  search-key: {description: Key of the search service, as: value, required: true}
types:
  report: {description: Finished answer, when: At the end of an investigation, template: templates/report.md, on_change: {hint: Dependents may need a review}}
relations:
  supports: {description: The source gives evidence for the target, from: [source], to: [report]}
layout:                          # initial folders, copied into the map when an instance is connected
  reports: Finished reports
  sources: Source records
state:
  works: core.works              # include the standard works part
  queue: {kind: records, file: queue.yaml, fields: contracts/queue.yaml}
migrate: migrate                 # optional operation run on version change
initialize: initialize           # optional skill offered right after connecting; default: a skill named initialize
```

Rules:

- Allowed top-level keys are exactly the ones above. `format`, `id`, `version` are required.
  At least one skill. `process` from format 1 is accepted and ignored.
- Shorthand: a string ending in `.md` where a section is expected means `{file: <string>}`;
  any other string or a list means `{assemble: [...]}`.
- The smallest valid extension: `format`, `id`, `version`, `description` and one skill with
  `description` and `instructions`.
- Types and relations carry no versions. `from`/`to` are optional lists of type names; absent
  means any. Type names and relation names are `[a-z][a-z0-9_-]*`; references to another
  extension's definitions are written `id.name` (only `core.*` and own names are allowed).
- `on_change` on a type is the default for notes of that type (section 10).
- Handlers are `.py` files inside the extension. `timeout` is 1–300 seconds, default 10.
- `secrets.<need>` has `description` (required), `as: value | file` (default `value`) and `required` (default
  `true`). `secrets` of an operation or a program lists the needs it uses. Every listed need is declared, every declared one
  is used, two needs never share an environment variable, and `migrate` uses none (`invalid_manifest`).
- `programs.<name>` has `description`, `run` (the words of a command line), and optional `secrets`, `url` and `several`
  (default `false`). A word of `run` with a slash or the ending `.py` names a file of the extension, which must exist,
  unless it begins with `/` or `-` or contains `://`; another word does so only if there is such a file. `url` may
  contain `{{settings.<name>}}` for a setting that a skill declares.
- `inputs` and `outputs` of a skill or an operation name a contract file of the extension or
  `core.<name>`, a contract that Core shares: `core.brief` and `core.result`. Core lists them under
  `contracts: {name: file}`, a key that no other manifest may have. An unknown name is
  `invalid_contract`. `core.yaml` and `core.yml` are files.

### 3.6 Contracts (inputs and outputs)

A contract file is either a full JSON Schema (it has a top-level `type` or `$schema`), handled
as in the engine, or the short form:

```yaml
required: [question]
properties:
  question: What must be found out          # string description => any non-empty JSON value
  depth: {type: string, enum: [quick, normal, deep], description: How deep to dig}
system:                    # filled by FlowKit, the caller may not pass these
  folder: instance.folder
  code:   caller.project.code
  mode:   call.mode
settings:                  # assignment value, else instance setting, else this default
  depth: normal
```

- Short form expands to `type: object`, `additionalProperties: false`.
- System sources: `instance.{address,folder,description}`, `instance.project.{code,docs}`,
  `caller.{address,folder}`, `caller.project.{code,docs}`, `project.root`, `call.mode`
  (`agent` when the skill is opened through an assignment and for operations that a change rule
  runs, `human` in a session of its own, with or without `from`). A source that has no value resolves to
  `null`; the field is then omitted. Passing a system field is error `system_input`.
- Folder values are absolute paths.
- A setting value is validated against the property schema wherever it comes from.
- The Core brief (used when a skill declares no `inputs`): required `task`; optional `context`,
  `scope`, `criteria`; system `mode`.
- The Core result (used when a skill declares no `outputs`): required `result`.
- Every output contract implicitly allows three optional fields: `brief` (the brief actually
  used), `assumptions` (list of strings), `open_questions` (list of strings).

## 4. Extensions: install, approve, connect

- `install <source>`: copy the extension into the per-user store, compute the engine digest
  (sha256 over length-framed sorted paths and bytes, excluding dot-files, `__pycache__`,
  `node_modules`), validate, record the source. Installing the same `id@version` with a
  different digest is `version_conflict`.
- Source kinds are a registry (`flowkit.kernel.extensions.sources`): `folder`, `git`
  (shallow clone with the system `git`), `bundled`. New kinds are added without touching callers.
- `validate <folder>`: check that the extension is well formed (manifest rules, every
  referenced file exists, contracts are valid, assemblies expand, handlers exist).
- Working mode: `extensions: {x: {path: ...}}` reads the folder directly on every load, no copy,
  no version pin. Instances of it are reported as "working".
- `connect <extension> <folder> [--name] [--description]`: create the folder if missing, write
  `instance.yaml`, write `map.yaml` with the extension `layout`, create empty state parts, add the instance
  and (if absent) the extension to `flowkit.yaml`. Nothing existing is moved or overwritten; if
  `instance.yaml` already exists the instance is reconnected as is, but for a new description. The notice
  `existing_content` tells that the folder had files of its own. FlowKit's files, a rules file with nothing
  but its line, dot-files, folders of other instances, empty folders and what git ignores are none. The result
  always offers a skill for getting to know the instance: `initialize` is the address to open, the instance's
  own skill or, when its extension has none or the instance switched it off, `ext:core.initialize`. In the
  second case `initialize_from` is the value for `from`.
- Notes that the enclosing instance has in the folder move to the new instance (5.6):
  `transferred: {from, notes, references, renamed}`.
- `disconnect <address>`: remove the entry from `flowkit.yaml`; the folder stays. The extension
  leaves `flowkit.yaml` too, reported as `extension_removed: <id>`, unless another instance belongs
  to it or has a route to `ext:<id>.<skill>`. It also stays while the file of another instance
  cannot be read, because that one might need it. The notes of a nested instance become unregistered
  files of the one around it (`notes_left`), or move to its map with `--merge-into-parent`
  (`transferred: {to, ...}`).
- Both keep the list in `.gitattributes` current when it was set up.
- `extension_not_installed` names the command that helps: `flowkit sync` when the project records the
  source, else `flowkit install`. `extensions` lists what comes with FlowKit and is not installed under
  `available`.
- Both report which existing instances have another address now, `addresses_changed: {old: new}`,
  and how many stored references still use each old one, `stale_references: {old: count}`.
  `relink` (5.5) corrects them.
- `upgrade <extension> [--to version]`: for every instance of the extension run the `migrate`
  operation of the new version (inputs `{from, to}`); if any migration fails nothing is
  switched. Report which assemblies replaced by instances changed between the two versions.
- A broken instance (missing extension, invalid files, incompatible Core) is disabled alone;
  the others keep working and the project entry names the broken one and the reason. When its folder has
  no `instance.yaml` and an unconnected one of an extension of this project lies elsewhere, the reason
  names that place and the `disconnect` and `connect` commands. Which extension the lost folder had is
  not recorded, so a folder with the same name is preferred.

Approvals (per user, outside the project):

| Approval | Granted by | Needed for |
|---|---|---|
| project | `init` in a terminal, or `allow` | any delivery of project text to an agent |
| code | `install` in a terminal, or `approve <id>[@version]`; for a working folder `approve --path` once per folder | running operations and `on_change` operations of that extension, and starting its programs |
| external path | `allow-path <folder or file>` | any configured path outside the project root; a file approves only itself |
| secret | `allow-secret <instance> <need>` | handing a secret to the operations and programs of an instance (8.1) |
| external service | `config search.external true` | sending note text to a remote embedding service |

Approvals are granted only by commands marked *human* (section 12). Code approval is tied to
the digest: a changed digest without reinstall needs approval again (working folders are
approved by path identity instead). An extension without operations and programs needs no code approval.

## 5. Storage

### 5.1 Check and registration

`check [address]` compares every registered file with the map and scans for new files:

| Status | Condition | What the agent does |
|---|---|---|
| unchanged | digest equal | nothing |
| changed | digest differs | own edit: `register`; with `outside: true` ask the owner: `accept`, `revert` or leave |
| missing | file absent | ask the owner, then `forget` or restore |
| moved | file absent and exactly one unregistered file has the same digest | automatic: path updated, id kept |
| new | unregistered file where notes are | `register` |

A new file is listed when it lies in a folder described in the map, next to a registered note, or
directly in the folder of an instance other than the project root. `other_unregistered` counts the rest,
such as source code; `register` takes these too.

A check runs for an instance when it is entered in a session (`open`), when a note is read
through `read`, and on `check`. There is no background watcher.

**Edits from outside.** The first check of an instance in a session marks the notes it finds changed, and
so does a check of one file right before an agent edits it (`note-status --before-edit`, for wrappers).
While a mark stands, `register` fails with `changed_outside`: `notes` has the difference of each and the
message the three choices. `accept` or `revert` clears it; so does another registered text. Edits that
later checks find are the session's own, and so are those of notes it has registered itself. Notes with
an effective `on_change` rule are never marked: the owner is expected to edit them. Marks are kept per
session; without a session key there are none. A mark belongs to the note and follows it when the note is
moved, gets another id or changes its instance. So `register --moved-from` fails with `changed_outside` for
a marked note as well, and `accept --moved-from` takes the text once the owner has agreed.

`register <path...> [id=] [type=] [about=]`: new file → add an entry with edition 1; changed
file → edition + 1, new digest, shadow copy updated. `accept` is `register` for a change made
outside the session. `revert <path>` restores the shadow copy (error `no_shadow` when absent).
`describe <path-or-folder> [id=] [type=] [about=] [on_change=]` edits map fields; a folder is
added to `folders` on first description. `forget <path>` removes the entry (deleting the file
itself is the agent's ordinary file operation, after asking the owner). It refuses with `note_in_use`
while other notes, works or closed works refer to the note, and lists them; `--force` does it anyway.

A path of `register` may be a folder; `.` is the whole instance. Every file below it is registered that is not
in the map yet and that `check` would list or count as unregistered: ignore rules, files named in the
configuration, FlowKit's own files and nested instances stay out. `type` applies to these new files. Registered
notes below the folder count as `unchanged`, or are registered when the session has edited them. Those changed
outside are left alone and listed under `changed_outside` (`count`, `paths`, `message`); so that no edit slips
through, a folder counts as a check of the instance. `id`, `about`, `moved_from` and `force` with a folder are
`invalid_request`.

`register` never takes a file that is no note: `instance.yaml`, `map.yaml`, anything in the
state and archive places or in a nested instance, dot-files (`.git`, `.flowkit`) and symbolic
links fail with `ignored_path`. So does a new file that the `ignore` globs of the map or git leave out;
only this can be overridden, with `force`. `moved_from` names the former path of one file that
was moved and edited, so that it keeps its id; a former path that was no note changes nothing. A note
of another instance is named `<address>:<id>` (5.6). `accept` takes `moved_from` too; there a former path
that was no note is `unknown_note`.

`ignore <address> [--add glob...] [--remove glob...]` shows and edits these globs. Adding a present
glob or removing an absent one changes nothing. Registered notes stay in the map also when a glob
matches them; `still_registered` names them.

Each registration result reports: the entry, prose links without a map link (5.2), dependents
to notify (10.3), and, after a move, notes whose prose still points to the old path. For more notes than
`--limit` (20) the result is a `summary` of counts and only the notes that need attention.

### 5.2 Links

- `link <from> <relation> <to...>` and `unlink <from> <relation> <to...>`; several targets per
  call. The relation must be defined by Core, by the instance's extension or by the target's.
  `from`/`to` type constraints are checked. A target is a reference (3.4).
- Pinned target `x@N`: if N is the current edition, its text is copied at once to
  `<archive>/editions/<id>/<N>.<ext>` of the owning instance; if N is older and not archived,
  error `edition_unavailable`. When the last pinned link to an archived edition disappears the
  archived copy is deleted.
- `links <ref>` returns outgoing and incoming links; incoming ones are collected from all maps
  in the project (cached in `.flowkit`, invalidated by map digests).
- Prose links: Markdown `[text](path)` with a relative path and Obsidian `[[name]]`/`[[name|text]]`
  are resolved to registered notes in the project. A resolved prose target with no map link
  from this note is reported as "link without relation"; an unresolvable relative path as
  "broken prose link". Reports never block.
- Visibility is enforced: linking to or reading a note of an instance whose extension is not
  visible from the acting instance is `not_visible`.

### 5.3 Reading

`read <ref>` returns path, entry, status after a check and, for `@N` of an archived edition, the archived
path. With `@N`, `edition` is N and `current_edition` the one in the map. `map <address> [path-prefix]
[--type] [--limit]` lists folders and entries. `types <address>` lists the note types and relations available
in the instance with their descriptions (Core + extension + instance).

### 5.4 Problems

`problems [address|--all]` lists: dangling links, broken prose links, prose links without relation, notes with
no links at all, missing and unregistered files, folders without a description, archived editions nobody pins,
broken instances, `secrets` that are not set or allowed (8.1), `dead_materials` of live and closed works, and
`claimed_twice`: files that two maps have, or a map although they lie in another instance, each with the command
that settles it (`check` lists these too). Dangling references whose target address does not exist any more are
also grouped: `lost_addresses: [{address, links, materials, routes, relink}]`. `relink` is the command that
corrects them. It is given only when exactly one other instance holds one of the notes, or has the skill of a
route, at a plausible new address: the same last name, or else the same enclosing address.

A map, state or archive file with conflict markers of git breaks its instance with `unresolved_merge`.
The message gives the two ways out: `flowkit setup-git` and `git checkout --merge -- <file>`, or
`flowkit merge-file`.

### 5.5 Changed addresses

The address of an instance follows from its folder, the instances around it and its `name`, so
connecting, disconnecting and renaming can change it. `relink <old> <new>` rewrites the stored
references to `old` in the whole project: links in every map, `materials` of live and closed
works, and the routes that instances attached with `skills.<skill>.use`. A route that leads to a
skill as it is stays. The copies of registered texts in `.flowkit/shadow` move to the new address
(`copies_moved`). Editions stay pinned. All files are prepared under the project lock before the first is
written, and a failed write restores the others. It refuses while `old` is still an address,
when `new` is none, and when a map cannot be read. The result is `{from, to, references,
changed: [{instance, kind, file, references}]}`, with `unresolved` for references that still
name no note and `not_checked` for broken instances, whose live state and routes cannot be read.
`stale_references` of `connect` and `disconnect` counts routes too.

### 5.6 Notes that change their instance

A note is handed over with its type, `about`, own `on_change`, edition, digest, links, shadow copy and
archived editions; links in all maps and `materials` of live and closed works follow it. An id that the
new instance uses, or keeps editions of, gets a numeric suffix and is reported. This happens:

- when `connect` makes a folder with notes an instance, together with the descriptions of inner folders,
  and with `disconnect --merge-into-parent` in the other direction;
- when a check or `register` finds that a note is missing in one instance and exactly one new file with
  its digest is in another: `crossed: [{from, to, path}]`;
- with `register <address> <path> --moved-from <address>:<id>` for a file that was edited as well.

A rule inherited from a folder of the former instance does not come along. Pending notices and marks
of edits from outside follow the note, here and with `relink`.

## 6. State

### 6.1 Parts

An extension declares parts under `state`. Kinds are a registry
(`flowkit.kernel.state.kinds`): `works`, `records`, `document`. What a kind can do is said by the kind itself
(13.3), and nothing else asks for its name: what its declaration may contain, whether it has records, whether
they can be removed, which fields hold references to notes, whether records are closed into the archive, how
versions are merged and what entries list.

- `works`: declared by Core as `works`; included by `works: core.works`, or with extra fields
  by `works: {include: core.works, fields: {name: description}}`. File `works.yaml` in the
  state place.
- `records`: a mapping `name -> fields`, validated per record by `fields` (contract file).
- `document`: one YAML document validated by `schema`.

Files live in the instance's state place. An absent file means an empty part.

### 6.2 The update command

`set <address> <part>[.<record>] <op>...` where an op is `field=value` (set scalar or whole
value), `field+=item` (append to a list if absent), `field-=item` (remove from a list), `field=`
(clear). A value is plain text and taken verbatim, for example `now=Comparing: two estimates`. It is
read as YAML only when it is quoted as a whole, starts with `[` or `{`, or is a bare `true`, `false`,
`null` or number. For `document` parts `field` is a dotted path. A record is
created on first `set` (for works `title` is then required). One `set` is atomic under the
project lock and changes only the named fields. `set <address> <part>.<record> --remove` removes a
whole record of a `records` part, once the session has seen it as it is; works are closed instead.

Conflicts: the kernel remembers, per session, the value of every field the session has been
shown or has written. A scalar `=` on a field whose current value differs from what this
session last saw (and is non-empty) fails with `field_changed {field, current}`; the error
itself counts as showing the value, so repeating the command succeeds. `+=` and `-=` never
conflict. Fields that an operation changed count as seen by the session that called it; the fields
it left alone do not, and neither do they for other sessions.

`state <address> [part[.record]]` shows parts. `reopen <address> works.<name>` and
`move <address> works.<name> before|after <other>` are described below.

### 6.3 Works

```yaml
format: 1
works:
  calc:
    title: Latency calculation
    parent: filter              # optional; the parent may be a plain group with no skill
    after: [clock]              # hard dependency
    status: active              # open | active | paused | done | cancelled
    urgent: true                # optional
    skill: discuss              # set by FlowKit when a skill is opened with this work
    question: What latency budget do we accept?
    open: ["Is the clock monotonic?"]
    now: Comparing two estimates
    materials: [latency, "research:dds-jitter"]
    outcome: null
    done: {clock-check: Clock is monotonic}   # one line per closed child, written by FlowKit
    updated: 2026-12-30
```

- Work names: `[^\W_][\w-]*`. The order of keys in the file is the soft queue among siblings;
  `move` changes it.
- `status=active` fails with `blocked {by: [...]}` while any `after` work is not closed. A cancelled
  one does not block: the answer that starts the work, and the work shown by `open --work`, name it
  with its outcome (`cancelled_prerequisites: [{work, outcome}]`) so that the agent can reconsider.
- `status=done` requires a non-empty `outcome`. `done` and `cancelled` close the work:
  it is removed from `works.yaml` and appended to `<archive>/works.yaml` with `closed: <date>`
  and with `materials` pinned to current editions (`latency@3`, archiving those editions).
  Closing a work with living children fails with `open_children`.
- When a child closes, its living parent gets `done: {<child>: <outcome>}`. When the parent
  closes, its `done` lines go to the archive record and disappear from the live state.
- `reopen` moves a record back from the archive with status `open`, unpinning materials.
- `materials` entries are references without editions and must resolve. When one is lost, closing the work
  fails and names it with the change that drops it, `materials-=<ref>`.
- `updated` is set by FlowKit on every change. `skill` is set when `open <skill> --work <name>`
  is called; that call also turns `open` into `active` (subject to `after`).
- Presence: the store remembers which sessions touched a work recently; `state` and the
  project entry show "also open in another session" (no locking).

### 6.4 Merge

`flowkit merge-file <base> <ours> <theirs> <path>` is a three-way merge for `map.yaml`, state part files and
archive files: by entry/record and then by field. Lists merge as sets preserving order. A field changed
differently on both sides is a conflict: the merged file keeps ours, the command exits 1 and prints the
conflicting fields with both values; `--take theirs|ours` resolves all of them. What a list, a counter or a
date does is said by the kind of the part. `flowkit setup-git` writes `.gitattributes` entries and the local
git merge-driver configuration; `init` does it in a repository.

`merge-file` is a command for git, not for agents (audience `tool`). `<path>` must be a map, a state part
or an archive file of an instance of the project that the current folder belongs to or contains. The
three versions must lie in that project, outside `.git` and `.flowkit`, or be the `.merge_file_*` files
that git puts at the top of the working tree. Links and FlowKit's per-user folders are refused.

## 7. Context: entries, skills, briefs

Engine semantics are preserved unless stated: section kinds, assembly lookup and limits,
placeholders `{{task.x}}`, routes through `use`, two-phase delivery with acknowledgement,
per-session deduplication of slotted parts, `full`, `reset`, `context_overflow` (never truncate).

Two arguments of `open` limit an answer. `limit_bytes` is all or nothing: a longer answer is
refused with `context_overflow`. `budget` (in characters, counted as UTF-16 units, or with
`budget_unit: bytes` in UTF-8 bytes) gives as many whole sections as fit, in the order below,
and drops the rest from the end. A skill or an assignment counts as one section, but the entry texts
that an assignment begins with (7.5) are sections of their own; when it is dropped it was not opened.
A last line, which counts too, names what was left out and the call that gives it. The token
acknowledges exactly the delivered sections. The result always lists the names of `delivered` and `omitted` sections. A budget too small even for that last line is
`context_overflow`; both arguments together are `invalid_request`.

What is told only once is used up only by an answer that contains it. The result of a hook operation
that an entry set off is kept in the project database until a section with it was given out; a notice
stays until it is acknowledged.

### 7.1 Project entry: `open` with no address

Delivered parts, in order, each a remembered slot:

1. Core entry text (how to work with FlowKit), short. It names the shell commands; that they exist as tools is
   said by the wrapper that offers the tools.
2. Project `description` and `instructions`.
3. Instances: address, extension, description, flags (working, broken + reason).
4. Works with status `active` across instances: address, name, title, `now` (at most 20, then a count).
5. Attention: a missing git merge driver, counts of changed (outside the session or not), missing and new
   files per instance, pending notices, presence notes.

The whole entry must stay small (target under 6,000 characters); details are fetched by commands.

### 7.2 Instance entry: `open <address>`

Instance description, the extension `entry` assembly, instance `rules`, `project` facts,
repository rules file (`project.rules`; skipped when the session's working directory is inside
`project.code`), the instance's folders with descriptions, its skills (name + description,
disabled ones omitted), visible extensions, active works, the result of `check` as counts.

### 7.3 Skill: `open <address>.<skill> [--work name] [inputs]`

Order: entries not yet delivered in this session (7.1 parts 1–2, 7.2), then the skill:
description; the resolved brief (caller inputs + system values + settings, each marked with
its origin); input and output contracts; instructions = extension assemblies with instance
`replace` applied, then `skills.<skill>.add`, then (inside an assignment) the assignment's
instructions; routes (`use`, including instance-attached ones) with their contracts;
available operations; the work record when `--work` is given.

Priority when texts conflict is stated in the output: extension instruction, then instance
rules, then assignment instructions.

Inputs are validated against the contract; a reference-typed input that names a note must
resolve. `brief <address>.<skill>` returns description, contracts and required extras only.

### 7.4 One-off calls and visibility

`open ext:<extension>.<skill>` opens a skill of an installed extension with no instance:
no folder, map or state; settings are extension defaults. `--from <address>` names the instance the
session is working in: it gives the `caller.*` system values, and the extension must be visible from it.
Without `from`, also in a project without instances, these values are absent and nothing is hidden,
because visibility restricts what an instance sees. The same holds for `call` and `assignments.create`.
`use` targets may also be `ext:<id>.<skill>`.

### 7.5 Delegated context (fix of a known gap)

When a skill is opened through an assignment in another session, the executor receives: the
target skill's `delegation.context`, the instance additions for it, **the caller route's local
additions and the caller's `project` facts**, and the assignment's inputs and instructions.
Texts that an entry holds too count as delivered in both directions: a `delegation.context` part with the text
of an entry section is given as that section, and the rules of the instance under their usual heading, both under
the slot of the entry. So an `open` after the assignment does not repeat them, nor does the assignment repeat what
an entry gave. The skill itself is what was asked for and is always given in full.

A plain `open` without an assignment in a subagent session never delivers the root entry of a
different project than the one bound to the parent session.

## 8. Operations and assignments

- Operations keep the engine protocol: separate Python process (`python -I -B -X utf8`), cwd =
  extension folder, environment empty but for secrets (8.1), stdin JSON, stdout JSON, 1 MiB per stream, process group
  killed on timeout. stdin: `{inputs, state: {<part>: <content>}, system: {instance, folder,
  root}}`. stdout: `{result, state?: {<part>: <new content>}, files?: [<path>]}`. `request_id` replay and
  receipts are kept. Callers no longer pass `expected_revision`. `files` names the notes that the handler
  wrote, relative to the instance folder; it matters for change rules (10.2).
- The project lock is held while the state is read and while it is written, not while the handler runs, so
  a long operation holds up nobody. Returned parts are validated and merged by field (6.4): base is what
  the handler was given, ours what is stored now, theirs what it returned. Changes of others to other
  fields survive. When both changed a field, or the instance was disconnected or replaced meanwhile, the
  call fails with `state_changed` (`conflicts`) and the state stays as it is. A failed call leaves no
  receipt, so the same `request_id` runs it again. Two calls with one `request_id` wait for each other.
- Operations of change rules work the same way; after `state_changed` the next check tries again. A check
  does not wait for an operation that another session has started for the same edit. `migrate` runs under
  the project lock.
- `handler_failed` and `handler_timeout` carry the last 4 KB of standard error as `stderr`;
  `stderr_cut` says how much there was when it is not all.
- `call <address> <operation> [inputs] --request-id` checks code approval, validates inputs
  and outputs. One-off form: `call ext:<id> <operation>` (no state).
- Assignments keep the engine rules (create, get, resume, complete, problem, correct,
  attachment; owner/executor visibility; transitions; attachments limits; `assignment_changed`).
  They live in `.flowkit/store.sqlite3` and do not expire; a changed definition ends them.
- `create` with `delegate` makes an assignment without an executor, because a host may know the key of a
  subagent only after its start: `session` is null, `delegated` true and `claimed` false. The first session other
  than the owner that gets it from `open` becomes the executor, once; `claimed` is then true. An `open` that
  fails, does not fit or is cancelled before its answer is given out claims nothing. The id is random and is the
  permission to claim, so the owner gives it to the executor only. Another session gets `assignment_claimed` with the status. Until it is
  claimed, the owner reads the assignment and its attachments, and everything only an executor may do is
  `assignment_unclaimed`, for the owner and for others. `child_session` names an executor whose key is known;
  both together are `invalid_request`.
- An assignment may carry `work` (a work name in the
  target instance) and `instructions` (text, highest priority). Completing validates outputs
  against the skill's output contract.

### 8.1 Secrets

A secret is a file with a name. Extensions declare needs, instances bind needs to names, a person grants the
binding, and the kernel hands the secret to the process of an operation or a program. Agents get names, purposes and states,
never a value.

**Stores.** `<project root>/.secrets/` first, then `secrets/` of the user. A name is the normalized relative path of
the file in its store (`openrouter-api-key`, `glab/config.yml`), anything else is `invalid_path`. A store is a real
folder, not a link. A link inside it may lead to another file of the same store; one that leads out is
`invalid_secret`, and the other store is not asked then. `set-secret` writes a file with mode 600. When it creates
the project store it adds `.secrets/` to `.gitignore`; a folder that exists is left as it is, in git or not, and
nothing is said about it.

**Needs.** The name bound in `instance.yaml` counts, else the name of the need. The binding is ordinary configuration
and grants nothing. `status` and `problems` list under `secrets` the needs that are `unbound` (no entry and no file),
`missing` (an entry without a file), `not_granted` or `invalid`, with the `command` for a person; an optional need only
if it is bound or its file exists.

**Grants.** `allow-secret` keeps, for the project folder, the folder of the instance and the need, exactly these terms:

- the name of the secret and the store it is found in;
- the id of the extension and, for a working folder, that folder;
- the set of operations and the set of programs that use the need.

The grant holds as long as all of them are the same as now. So it ends with another name in `instance.yaml`, a
file of that name in the project store when the one of the user was allowed, another extension, a change between
an installed version and a working folder, or a version (or an edit of a working folder) that gives the need to
one operation or program more or less. It survives new content of the secret, a new version with the same ones, whose
code has an approval of its own, and disconnecting. If the old terms return, it holds again; `revoke-secret`
removes it.

**Delivery.** `call`, and a change rule in the same way, puts each granted need of the operation into the environment
of the handler process alone: `FLOWKIT_SECRET_<NEED>` (upper case, `-` as `_`) with the text without space around it
for `as: value`, `FLOWKIT_SECRET_<NEED>_FILE` with the absolute path for `as: file`. A value is UTF-8 text of at most
64 KiB, not empty; else the secret is `invalid_secret`. A required need that cannot be delivered fails the call before the
handler starts, with `secret_missing`, `secret_not_granted` or `invalid_secret` and the command for a person; several are
listed under `problems`. An optional one is absent. An `ext:` call has no instance and so no secrets.
A program gets its needs in the same way when it starts. Its output is not masked: it goes to the person's terminal.

**Masking.** In `result`, `state`, `files` and standard error every occurrence of a delivered value, or of the whole
text of a delivered file, becomes `[secret]` before anything is checked, stored or returned; forms escaped as in JSON
and in a Python traceback count too. A part of a secret or another encoding is not recognized. Texts that the
state had before the call stay. What a handler writes into files or sends away is outside this protection.

**Off limits.** Nothing in `.secrets` is a note, a text or an instance: scan, `register`, `describe`, maps, configured
paths, places, attachments and working folders refuse it, so entries, `read`, search and watching never see it.
`secrets` lists needs and the names nothing uses, without sizes; `secrets --path <name>` gives the absolute path for
another program.

### 8.2 Programs

`run <instance> <program> [-- arguments]` runs a program of the instance's extension in the foreground. It is for a
person in a terminal and asks no question, because starting it is the consent; the code must be approved.

- The working directory is the folder of the instance. The environment is that of the person without variables
  `FLOWKIT_SECRET_*`, plus `FLOWKIT_PROJECT_ROOT`, `FLOWKIT_INSTANCE`, `FLOWKIT_INSTANCE_FOLDER`,
  `FLOWKIT_EXTENSION_FOLDER`, `FLOWKIT_SETTINGS` (JSON), `FLOWKIT_BIN`, `FLOWKIT_SESSION` and the granted secrets (8.1).
- The session key is `program:<address>.<name>`. What the program does with `flowkit` commands is attributed to it, merged
  by field and told to bound sessions (10.4) like the work of an agent.
- Signals are passed on, and the exit code of the command is that of the program (128 and the number of a signal). The
  command line prints nothing of its own.
- While it runs, the project database holds its process id, start time and the identity of the process, so a record
  whose process is gone, or whose number belongs to another one now, is ignored. A second start is `program_running` unless
  the manifest says `several`.

`programs [<instance>]` lists for agents `{instance, program, description, url?, running: [{process, since}], service,
start, problem?}`; `start` is the command for the person. The instance entry names the programs in one line if there are any.

`service-enable <instance> <program>` gives `flowkit run ... --root <root>` to the service manager of the user, and
`service-disable` takes it away, also for an instance that is gone, named by its folder. Both are for a person in a terminal. Enabling is
remembered among the approvals: exactly this program without arguments may then be started without a terminal, by the
service manager. The unit holds `PATH` and `FLOWKIT_HOME` at most and no secret. Managers are objects in
`kernel.service_managers`; built in is systemd with units of the user. Without one that answers the error
`service_unavailable` names `flowkit run`. There are no timers: schedules are not part of extensions.

## 9. Search

### 9.1 Command

`search [instance] <query> [--also q]... [--careful] [--in address|--tree address|--project] [--type t...]
[--folder f...] [--depth 0..8] [--limit 1..100] [--archive]`. Default scope is the acting instance.
Without an acting instance it is the whole project, nothing is hidden and every `ref` has an address. On the
command line a single word is the query. Results:
`{ref, edition, path, type, fragment, heading, found_by: [lexical|semantic|link], formulations, distance, via,
links, more_links}`, sorted by distance then score. The scope limits direct hits and respects visibility; links found
with `--depth` lead to every instance visible from the acting one. `--archive` adds closed works.

- `also` has up to five other formulations of the question. `formulations` numbers those that found the note, as
  they were given; the query is 1. It is there only when several different ones were given. The fragment is chosen by the formulation that found it best.
- `links` are the notes that a hit links to and that link to it: `{relation, to|from, about}`. Only the first five
  hits have them, at most six each: first those the question finds too, by their place in the whole ranking, last
  those that are results themselves, which come without `about`. An `about` is cut at 120 characters. `more_links`
  counts the rest. Notes in instances that are not visible are neither shown nor counted.
- `careful: {reranker, read, seconds}` tells what a careful search has read and how long that took.

### 9.2 Pipeline

1. Direct hits from every enabled retriever (lexical always; semantic when configured) for every formulation, fused
   by reciprocal rank, weighted by the share of the query a hit covers. All formulations count the same, so a note
   that several of them find rises.
2. With `--careful` the reranker reads the first 20 hits, each as the chunk that was found, together with the query.
   Its order and the fused one are joined by reciprocal rank with the constant 10. The hits below stay where they are.
   Without its model the order stays, and `unavailable` names the method `careful` with the command that helps.
3. Expansion along map links in both directions up to `--depth`, across instance borders and
   beyond the scope, through visible instances only, shortest path kept (engine graph rules). By default 0: linked
   notes stand after all direct hits, and what the links of the best hits lead to is shown with these anyway.
4. Filters by type and folder apply to direct hits; linked results are reported with their type.

### 9.3 Modules

`flowkit/kernel/search/api.py` holds the protocols `Retriever`, `Embedder`, `Reranker`, `Chunker` and
`DocumentSource`. Implementations are selected by configuration and registered by name (section 13.3); replacing one
does not touch the others. The index lives in `.flowkit/index/`, is updated on registration,
and is fully rebuilt by `index rebuild`; when the configured embedder changes, all vectors are computed again.

### 9.3.1 Default stack

The choices below were measured with this command on a wiki of 1,488 notes in Russian and English and 75 questions of
five kinds; the table and what was rejected are in [the decisions](decisions.md#поиск-что-показали-замеры). In short, as
nDCG@10: words 0.591, with the vectors of the default model 0.676, with three more formulations 0.807. Differences
of 0.01–0.02 mean nothing with 75 questions.

- Adding the scores of all formulations was as good as joining their rankings (0.773 and 0.752) and is one formula.
- The `about` in the vector of every chunk gave 0.665 instead of 0.635. Using the title field of the model's own format
  gave 0.643, leaving out front matter changed nothing.
- `--careful` gave 0.712 instead of 0.676 for one formulation and 0.814 instead of 0.807 for four.

All but the last were compared outside the command, on at most 12 chunks of a note, so these numbers are lower than
those of the command.

- Lexical (always on, no extra dependency): SQLite FTS5 with the `unicode61` tokenizer over
  normalised text: lower case, `ё→е`, Snowball stemming (`snowballstemmer`; Russian for
  Cyrillic tokens, English for Latin ones). Queries are normalised the same way.
- Semantic (optional extra `flowkit[semantic]`: `onnxruntime`, `tokenizers`, `numpy`; no PyTorch). A model is a preset
  of `search.model`, an entry in `flowkit/kernel/search/models.py` with its source, revision, SHA-256 of every file,
  licence, prefixes, pooling, dimensions and token limit. All of them can be downloaded without an account.

  | Preset | Files from | Licence | Download | Vector |
  |---|---|---|---|---|
  | `embeddinggemma-2` (default) | `ichorid/embeddinggemma-2-mini-ru-en-nl-ONNX` | Apache-2.0 | 232 MB | 768 |
  | `embeddinggemma-2-full` | `onnx-community/embeddinggemma-2-ONNX` | Apache-2.0 | 346 MB | 768 |
  | `multilingual-e5-small`, the former default | `Xenova/multilingual-e5-small` | MIT | 136 MB | 384 |

  The default is Google's EmbeddingGemma-2 with 8-bit weights, cut by a third party to its text part and to the tokens
  of Russian, English and Dutch. Compared with the export by onnx-community, all its token rows and the last 158 MB of
  weights are identical; about 9 MB between them were not matched one by one. Texts in other languages work, but their rare words fall into small pieces;
  the full preset is for them, at 1.4 times the time and 150 MB more memory.
- One text runs at a time, on `search.threads` threads, 4 by default. Vectors are a float32 matrix stored next to the
  SQLite chunk table and searched by brute-force cosine with NumPy. A model is downloaded only by the
  explicit human command `fetch-model`, because the model
  is a file that is run; normal runs never touch the network.
- Reranker for `--careful`: `sshalimov04/ru-reranker-edge-150m` (Apache-2.0, 156 MB, Russian and English), downloaded
  by `fetch-model --reranker`.
- Remote: `HttpEmbedder` for any OpenAI-compatible `/embeddings` endpoint (OpenRouter
  confirmed). Opt-in only, never a fallback.
- Fusion: a hit at rank r adds `coverage³ / (5 + r)`, summed over retrievers and formulations; top 50 from each
  retriever for each formulation; type and folder filters
  applied before ranking. `coverage` is reported by the retriever. Lexical: the largest share of the query
  words, without Russian and English stop words, that one chunk of the document has. So one common word of
  several weighs almost nothing beside the best match by meaning, and still is a result. A document with a rare
  name gets 1.1 whatever else was asked: a word with a digit among letters, `_`, a capital inside a sentence, Latin
  letters in a Cyrillic query, or a long number, that at most 3 documents or 2% have. Semantic: 1.
- Chunking: by heading; at most about 400 model tokens; the note title, the heading path and the `about` of the note
  are prefixed to each chunk for its vector, so a new `about` computes the vectors of the note again. Search by words
  has the `about` in the first chunk only, where it counts once; tiny sections are merged; long ones split at paragraphs with a small
  overlap; code blocks are kept whole unless oversized. Files above 4 MiB are not searched.
- Incremental: vectors are keyed by hash(embedder id, chunk text); orphans are deleted;
  embedding is resumable; lexical search works immediately while embedding catches up. Registration
  computes no vectors. `index sync` computes all missing ones, or stops soon after `--seconds`; the answer has
  `embedded_chunks`, `embedded_now` and, when some are left, `waiting` with their number and the time they take: by
  the pace of this machine so far, else by that of the preset. In a terminal it shows its progress. Every batch is
  stored at once, so a run that was stopped goes on where it was. A search spends about 2
  seconds on them, finds the rest by words and reports `waiting` as well. So do `index status`, `fetch-model` and
  `config` after a change of a `search` setting.
- Without the optional dependency or the model, search returns lexical results and says so,
  with the command that enables semantic search. The one for the model is for a person, and the message
  says so.
- When the default model changes, a machine that has only the former one goes on by words. `status` or `search`,
  whichever comes first, says so once in `search_hint`, with the commands to switch and the one to stay.

`Embedder` protocol: `id` (backend + model + revision + prefixes; a change triggers a rebuild),
`dim`, `max_tokens`, `pace`, `embed_documents(texts)`, `embed_query(text)`. `Reranker` protocol: `id`,
`scores(query, texts)`.

### 9.3.2 What a process keeps

A command builds everything it needs and leaves nothing behind. Loading a model takes about half a second, and a search
in a fresh process one second instead of 0.1, so a process that serves many commands owns one `Kept` (`flowkit/kernel/io/kept.py`) and passes it to every `dispatch(...,
kept=...)`. The kernel puts there what is costly to make: loaded models, the parsed maps, stems and vectors. Maps and
vectors are used again only while the digests of the files and the state of the index are the same. The MCP server is
such an owner. What nobody used for 10 minutes is let go, so that open sessions do not hold a model each. Without an
owner `Kept` lives as long as its command. There is no module-level state.

### 9.4 Configuration

User `config.yaml`, overridable by the project file:

```yaml
search:
  semantic: local            # off | local | http
  model: embeddinggemma-2    # preset for local
  threads: 4                 # of the processor for local models; only in the user configuration
  http: {url: https://openrouter.ai/api/v1/embeddings, model: ..., key_env: OPENROUTER_API_KEY, key_secret: openrouter-api-key}
  external: false            # must be true (set by a human) before `http` is used
```

A project may set `search: {external: false}` to forbid remote services, or select a provider.
Which key is used only the user settings say: the environment variable `key_env`, else the secret `key_secret`, else
`key`. `key_secret` is looked for in the store of the user first and then in that of the project (8.1), so a project
cannot replace the key of the user.

## 10. Change hooks

### 10.1 Rules

`on_change` may be set on a type (extension), a folder or a file (map). The most specific
wins: file, then nearest folder, then type. Values: `notify`, `{hint: text}`,
`{operation: name}` (inputs `{path, id, event, edition}`; needs code approval). The last two may also have `urgent: true`
(10.4).

### 10.2 When they fire

On `register`/`accept`, on `check` when a change is found, and inside `wait`. Changes made
by a hook operation do not fire hooks.

Such changes are the files that the operation names under `files` in its answer. They are registered
without firing hooks if they had no unregistered edit before the run and still are as they were right after
it. Otherwise they stay unregistered and the effect lists them under `unregistered`. Notes that changed
during the run and are not named are never taken for work of the operation, because somebody may have edited
them at the same time. They are listed under `changed_meanwhile` and handled like any other edit.

A change found by `wait` or `changed` in a file that has an effective `on_change` rule is registered automatically
(the owner's edit of a watched file is expected input), without an author. It is registered once, by whoever notices it
first, its hooks fire once, and the report goes to every session it concerns (10.4).

`wait <instance> <note...> [--timeout seconds]` blocks until one of the files changes on disk or the timeout passes
(default 600, max 3600), then returns the changed path, a unified diff against the shadow copy and the hook result:
`{changed, watched, instance, id, edition, diff, effects, text, timed_out}`, where `text` is the message for the agent
and `watched` tells whether the file has a rule. It also returns at once with what others did to these notes and the
session has not seen, since its first `open`, `follow`, `watchlist` or `wait`; several missed reports are joined.

A report counts as seen only when the wrapper confirms with `ack <token>` that the answer was written, as
for `open`. An answer that got lost, or was dropped because the call was cancelled, comes again.

A caller may give a waiting call up: `dispatch` takes `cancelled`, a function without arguments that
tells so. `wait` asks it at every poll, and `open` before it gives its answer out. The command then
ends with the error `cancelled`. A cancel that comes later finds the answer unconfirmed, so nothing is
marked as seen in either case.

### 10.3 Dependents

When a note's edition grows, every note that links to it gets a notice in its own instance
(coalesced per target): "X changed, edition 3 → 4; Y relies on it". Notices are stored in the
project store and shown in the instance entry until acknowledged by `notices --ack`. When a note or an
address changes its name, pending notices name the new one.

### 10.4 Which session hears of what

A session is pushed nothing by default. Pushed is what reaches it without a question: the wake of a host, the reports
of `changed` and of `wait` without notes, and the files of `watchlist`. Opening, reading, searching, `check` and
`notices` bind to nothing and show what is there to anybody.

**Bindings.** They are kept per session and instance folder in the project database. There are three kinds:

| `why` | Begins | Hears of | Ends |
|---|---|---|---|
| `follow` | `follow <instance>` | every event of the instance: changes of files with an effective rule, new files in folders with a rule, works | `unfollow` |
| `work` | the session makes a work `active`: with `set ... status=active`, also when it is active already, or through an operation it calls. It is then the only carrier. A skill opened with `--work` that leaves the work active makes the session a carrier too, without ending that of others | changes of this work, and of the notes among its `materials`, with a rule or without, in other instances too | the work closes or leaves `active`, which is still told; another session makes it active by `set`; `unfollow` |
| `wrote` | the session registers a text of a note | changes of this note while it has an effective rule | `unfollow`; without a rule it is dormant |

`unfollow <instance>` ends all three for the instance. A session that was not there for 30 days is forgotten with its
bindings; `reset` keeps them. A binding counts from the moment it begins: what is there already is no news, neither for
`follow` nor when a folder gets its rule. Bindings to notes follow a new address or id; `follow` belongs to the folder.
A subagent has a session of its own, so what it writes binds only itself.

**Events.** Each has an author: the session that registered or set something, or none when a file was saved outside. It
is told to every bound session but its author, once each. Two sessions bound to the same thing both hear of it.

- *A note*: registered as new, changed, accepted or moved. A move without a change of the text is told, but binds
  nobody.
- *A file*: new in a folder with a rule and not registered. It is told once; registering the same text later is not
  news. Folders whose names begin with a dot, ignored files and folders of other instances do not count.
- *A work*: `new`, `changed` with the `fields`, `closed` or `gone`. A state file that was edited outside is compared with
  its last known content, by the next command that changes the state of the instance or the next bound session that
  asks.
- An edit of a material without a rule, or the loss of a file, is told and stays unregistered.

Events are kept for a day, at most 500.

**Urgency.** `news_text` ends with a paragraph of its own that tells the agent to go on with what waited for this, or
else to tell the person in one line and continue its task. When the rule has `urgent: true` or the work is `urgent`, it
says to handle these now and names them. Wrappers that shorten a message keep this paragraph.

**Commands.** `follow [<instance>]` → `{bound: [{instance, why, work? | note?, path?}]}`; without an instance it only
lists. `unfollow <instance>` → the same and `changed`. `changed <path>` (absolute or root-relative) looks at this file and
at everything the session is bound to → `{changed, reports: [<report>], text}`. A session bound to nothing gets nothing,
but the edit of a file with a rule is registered and logged for the others. `wait [<instance>]` without notes blocks
until there is such news in the instance or anywhere, and returns the same with `timed_out`; a session bound to nothing
there gets `nothing_followed`. Answers with reports have a `token`.

`watchlist` → `{paths: [{path, instance, why, id?, on_change?, folder?}], declared_in: [path]}` with absolute paths
(wrappers ask for `all`). `paths` are the notes, the state files of works and, marked `folder`, the folders with a rule that a
session is bound to. `declared_in` are the files whose change can change this list: the signal file of the session,
always, and for a followed instance `flowkit.yaml`, `instance.yaml` and `map.yaml`.

**Signals.** `.flowkit/signals/<hash of the key>` changes whenever there is an event for the session or its bindings
change. For a session bound to nothing it is the only file on the list, so other work in the project causes no
event of the host at all, and it brings what touches no watched file, such as a new note that a program registered.

**Claude Code.** `FileChanged` gives the new watch list and wakes the agent (`asyncRewake`) with the text of `changed`.
Hooks of one session take turns, so that two events at once do not tell the same. The documentation of Claude Code does
not say whether a folder may be watched. If it cannot, a new file that nobody registers is found at the next event or
`wait`. Hosts that cannot wake use `wait`.

## 11. Rules the kernel enforces

- Human-only actions (cannot be relaxed by an extension or an instance): approving a project,
  approving extension code, starting its programs, giving it a secret, storing a secret, enabling an external service, approving a
  path outside the project.
- These commands are not exposed to MCP. In the CLI they require an interactive terminal. Each first shows
  exactly what is approved or changed: project path; extension id, version, digest, operations and programs with the
  secrets they ask for and their files; outside path; the instance, operations, programs, name, store and file of
  a secret, never its text; the service and that note texts will be sent to it; the model and where it is
  downloaded from. Then it reads `yes` from the controlling terminal (`/dev/tty`) and only then acts; anything
  else is `not_confirmed`. There is no option that skips the question. Only `run`,
  `service-enable` and `service-disable` (8.2) need the terminal but no `yes`. `human_required` gives an agent the
  command line for the person. An installed copy is shown from the files that will be stored.
- Every configured or given path is resolved through symbolic links before it is checked, so a link in
  the project that leads out needs the same approval as the place it leads to. FlowKit's own per-user
  folders are never used as a path. A refused path names the `allow-path` command that works.
- No agent command writes outside the project; the paths that agents give are checked for that.
- Everything an extension does goes through a FlowKit command; agents edit notes and code
  directly but never run extension files themselves.

## 12. Commands

One table in `flowkit.kernel.api` drives the CLI, the MCP server and the docs. Each command has
a name, a JSON schema for arguments, an audience (`agent`, `human` or `tool`) and a function
`(kernel, session, args) -> dict`. Results are `{ok: true, ...}`; failures
`{ok: false, error: {code, message, details}}` (engine shape; CLI exit code 1).

| Area | Agent commands | Human commands |
|---|---|---|
| project | `status` | `init`, `allow`, `revoke`, `allow-path`, `revoke-path`, `sync` |
| extensions | `extensions`, `validate`, `connect`, `disconnect` | `install`, `uninstall`, `approve`, `unapprove`, `upgrade` |
| context | `open`, `brief`, `reset`, `ack` | |
| storage | `check`, `register`, `accept`, `revert`, `describe`, `forget`, `read`, `map`, `types`, `link`, `unlink`, `links`, `relink`, `ignore`, `problems` | |
| state | `state`, `set`, `reopen`, `move`, `setup-git` | |
| work | `call`, `assignments.{create,get,resume,complete,problem,correct,attachment}` | |
| search | `search`, `index` (status/sync/rebuild) | `fetch-model [--reranker]` |
| following | `follow`, `unfollow`, `watchlist`, `changed` | |
| hooks | `wait`, `notices` | |
| config | `settings` (show/set instance settings), `rules` | `config` |
| secrets | `secrets` | `set-secret`, `allow-secret`, `revoke-secret` |
| programs | `programs` | `run`, `service-enable`, `service-disable` |

Commands with the audience `tool` are run by programs: `merge-file` by git (6.4), and by wrappers
`note-status <path> [--before-edit]` → `{instance, path, id, status, candidate, outside}`. The MCP server
does not offer them and agents are not told about them.

Commands that list things give a page: `--limit` and `--offset`, with `counts` of each kind or `total`
when something was left out. `check` and `problems` show 20 entries of each kind for one instance and 5
for all; others 100. A list inside an entry ends after 20 with `<name>_not_shown`.

Around an edit with a file tool of the host, wrappers call `note-status`. Before it, a note that was
changed outside stops the edit once with the difference and the choices, because both hosts pass other
texts on only after the edit. After it, they register the file when it is a `candidate`.

Every agent command takes the session key from the wrapper. A wrapper that can put it into a tool call
itself (`Host.fills_session_key`; Claude Code, through `PreToolUse`) names no key in the text a session or
a subagent gets at its start; otherwise (Codex, not checked live) that text gives the key and the agent
passes it as `_session`. The tools accept `_session` either way. Without the hook the MCP server uses the
key of the session that started it. Human commands may also be run by an agent's shell but refuse to work
without an interactive terminal.

`rules <address>` shows the configuration of an instance in effect: description, visible extensions, places,
settings, state parts, names of secrets, skills with additions, replacements and routes, own types, local rules and project
facts. Each has `from`: `instance.yaml`, `extension` or `default`. `rules <address> --check` reads
`instance.yaml` as it is on disk, also of a broken instance, and returns `valid`, `problems` (a file that is
missing is named with its field) with everything that is wrong (fields, names, files, settings, routes, and
placeholders once the rest is right) and `warnings` for project facts that cannot be used. Agents edit the
file directly, after the owner agreed; there is no command for single fields.

On the command line `--root`, `--session` and `--json` may stand anywhere before `--`. The key comes from
`--session`, else from `FLOWKIT_SESSION`, else from the agent session that runs the shell (Claude Code:
`CLAUDE_CODE_SESSION_ID`, the key of the main agent; the shell of a subagent has the same variable, so a
subagent there passes `--session`), else from the terminal: all commands of one terminal session share a
key made of the process id and start time of its first process. Commands without a controlling terminal share
one key per user and project, and `open` then says so. Agents that work at the same time therefore need keys
of their own.

The MCP server runs every tool call in a thread, so a waiting call holds up nobody. An `open`, `wait` or
`changed` is acknowledged after its answer was written, and not if it was cancelled meanwhile. Where the host
limits the time of a call, `wait` ends before that and its description tells the agent to call it again;
`index` gets `seconds` in the same way.
`notifications/cancelled` reaches the running command as `cancelled` (10.2), and its answer is dropped.

## 13. Code layout

```
flowkit/kernel/
  errors.py            KernelError(code, message, details) and the list of codes
  io/                  yaml.py, files.py (safe paths, atomic write, project and task locks), content.py (texts and
                       digests, several files at once), paths.py, git.py, store.py (the machine-local database),
                       kept.py (what a long-lived process keeps between commands)
  fields.py            names, versions and fields of YAML descriptions
  schema.py            JSON Schema validation, short contract form
  config.py            settings of the user
  extensions/          manifest.py, state_parts.py (how state is declared), checks.py, store.py, sources.py,
                       approvals.py, contracts.py, assemblies.py, programs.py (command line and address of a program)
  project/             config.py (flowkit.yaml), instance.py, tree.py (addresses, visibility), connect.py,
                       moved.py (lost instance folders), pointer.py (the line in AGENTS.md)
  storage/             api.py (public), service.py (default service), model.py (exchanged data); inside: map.py,
                       refs.py, check.py, register.py, links.py, archive.py, problems.py, relink.py, transfer.py ...
  secrets/             api.py (public: needs, grants, delivery); inside: stores.py, masking.py
  state/               api.py (public), service.py (default service), kinds.py (built-in kinds); inside: works.py,
                       records.py, document.py, changing.py, closing.py, memory.py, merge.py, git.py ...
  search/              api.py (public), service.py (default service), defaults.py (built-in parts); inside:
                       pipeline.py, index.py, chunk.py, lexical.py, semantic.py, embedders.py, fusion.py, graph.py,
                       describe.py (the answer), careful.py (reranker), models.py (presets), inference.py (runs them) ...
  context/             providers.py (entry sections), parts.py, bindings.py, routing.py, render.py, document.py,
                       fitting.py, inputs.py, entry.py, rules.py (local rules in effect and their check)
  sessions/            delivery.py, assignments.py, attachments.py, receipts.py, notices.py, outside.py
  operations/          handler.py, call.py, upgrade.py
  programs/            launch.py (run one), runs.py (which run), services.py (protocol), systemd.py
  hooks/               rules.py, effects.py, wait.py, outside.py (edits from outside), changelog.py (events),
                       following.py (bindings), recorder.py, works.py, arrivals.py, noticed.py (what becomes an event),
                       news.py (whom it concerns), signals.py, feed.py (what one session hears), texts.py
  commands/            project.py, extensions.py, context.py, storage.py, state.py, work.py, search.py,
                       following.py, hooks.py, config.py, secrets.py, programs.py; helpers: consent.py (what a person is asked), limits.py (pages), folders.py
                       (registering folders), merging.py (merge-file), search_models.py (what is told of models), closed_works.py (closed works as documents
                       for search)
  api.py               Kernel (composition root), Services, COMMANDS table, dispatch
flowkit/adapters/
  cli/                 CLI built from COMMANDS
  hosts.py             the known hosts and the protocol a new one implements
  common/              everything the wrappers share
  mcp/                 MCP stdio server built from COMMANDS (shared by all plugins)
  codex/               hooks, plugin resources
  claude/              hooks, plugin resources
flowkit/extensions/core/   the bundled Core extension
tests/kernel/          tests, one folder per area
```

### 13.1 Layers

An area is a folder or a module directly in `flowkit/kernel/`. It imports only from the areas above it
in this list; areas on one line do not know each other.

1. `errors`
2. `io`
3. `fields`, `schema`
4. `config`
5. `extensions`
6. `project`
7. `storage`, `secrets`
8. `state`, `search`
9. `context`
10. `sessions`
11. `operations`, `programs`
12. `hooks`
13. `commands`
14. `api`, the composition root, the only module of the kernel that wrappers import

Functions that need the kernel get it as an argument, so any module may import the name `Kernel` for
type hints only (`TYPE_CHECKING`).

### 13.2 Areas replaced as a whole

`storage`, `state` and `search` each have one public module, `api.py`. It holds the data they exchange, the
protocol of the service and pure helpers for values, such as `parse_ref` and `part_of`. Other areas import
nothing else from them and get the service from the kernel. Only `flowkit/kernel/api.py` names the default
implementations.

| Area | Protocol | From the kernel | Replaced by |
|---|---|---|---|
| storage | `StorageService`, `StorageFactory` | `kernel.open_storage()` | `kernel.services.storage` |
| state | `StateService`, `StateFactory` | `kernel.open_state(storage)` | `kernel.services.state` |
| search | `SearchService`, `SearchFactory` | `kernel.search` | `kernel.services.search` |

Storage and state are opened anew for every use and read the files as they are then. State works through
the storage service it is given, and search gets one with every question. A service must keep the formats of
section 3: a hook, git and the text index read the files of notes themselves.

### 13.3 Parts added or replaced one by one

| Part | Protocol | Registered in |
|---|---|---|
| kind of state part | `Kind` in `state/api.py` | `kernel.state_kinds[name]`; manifests may then use the kind |
| kind of extension source | `SourceKind` in `extensions/sources.py` | `kernel.sources.register(kind)`; asked before the present ones |
| document source, retriever, chunker, embedder, local model, reranker | `search/api.py` | `kernel.search_parts` |
| entry sections, reader of state for texts | `context/providers.py` | `kernel.providers` |
| service manager | `ServiceManager` in `programs/services.py` | `kernel.service_managers`; the first one available is used |
| agent environment | `Host`, described in `flowkit/adapters/hosts.py` | `HOSTS` in the same module |

A kind derives from `Kind` and overrides what differs from a part that is one document: `form` (what a manifest
says about it, a `PartForm`), `record`, `nested`, `removable`, `references`, `closes`, `merging` (a `MergeForm`) and
`listed`, and the methods that load, check, commit and list its content. The rest of the kernel asks only these.

Areas also tell each other what happens through lists of the kernel: `change_observers` (called once for each
command with all changes it registered), `rename_observers` (called with the old and new names when an address, an
id or the instance of a note changes), `open_observers` (called for every `open`), `state_guards` (context managers around every change of the state of
an instance), `reference_sources` (who else keeps
references to notes and pins editions) and `reference_rewriters` (correct them when an address or a note
changes).

All of this is filled in by the optional `setup(kernel)` function of a commands module. Whoever builds a
kernel can pass one more function, `Kernel(..., setup=...)` or `dispatch(..., setup=...)`; it runs last and
may replace whatever the others registered. Registrations belong to one `Kernel` object. Each
`commands/<area>.py` exports `COMMANDS`; `api.py` lists these modules in `AREAS` and joins their commands.

### 13.4 Areas that are not replaced

- `errors`, `io`, `fields`, `schema`, `config`, `extensions` and `project` are the shared foundation: error
  codes, safe file access, and the formats of section 3 as values. Everything is written in their terms, so
  another implementation would be another FlowKit. Other areas import their public names directly. The one
  part of them with variants, extension sources, has a registry.
- `context`, `sessions`, `operations`, `programs` and `hooks` have one implementation each, and only higher layers use them,
  directly. `secrets` has one too, and other areas use only its `api.py`. What varies in them is an entry in the
  tables above. `commands` is replaced by module, in `AREAS`.

### 13.5 The architecture test

`tests/kernel/test_kernel_architecture.py` parses all imports and holds the layers as a table. It fails when

- an area imports from an area that is not above it in the list;
- a new area has no place in the table;
- an area other than `api` imports anything but `api.py` from `storage`, `state`, `search` or `secrets`;
- the kernel imports another package of FlowKit, or a module imports a name with a leading underscore;
- a wrapper imports anything but `flowkit.kernel.api` from the kernel, or uses a name it does not export;
- a module keeps state: `global`, a mutable container at module level, or a change of a module-level value.
  A dictionary that nothing changes is a constant.

`tests/kernel/test_kernel_replacement.py` and `tests/adapters/test_adapter_new_host.py` replace storage,
state and search, and add a kind of state, a kind of source and a host, without a change in the kernel.

## 14. Quality bar

- Python ≥ 3.10, type hints, docstrings on public functions, no dead code.
- Every command has tests through `flowkit.kernel.api.dispatch` in a temporary project with
  `FLOWKIT_HOME` set; pure logic has unit tests. No test touches the real user home or network.
- Error codes are stable strings listed in `errors.py`.
- Run with `uv run --project . --locked pytest tests/kernel`.
