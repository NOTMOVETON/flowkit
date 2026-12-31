# File formats

All files are YAML in UTF-8. FlowKit refuses unknown fields and names the file and the field. Its commands keep comments and the order of what you wrote; only `map.yaml` and the state files are always written in one fixed form.

| File | Written by | Place |
|---|---|---|
| [`flowkit.yaml`](#flowkityaml) | `init`, `connect`, `disconnect`, `upgrade`, and by hand | Root of the project |
| [`instance.yaml`](#instanceyaml) | `connect`, `settings`, and by hand | Folder of an instance |
| [`map.yaml`](#mapyaml) | Commands only | Folder of an instance |
| [`works.yaml`](#worksyaml) and other state | Commands only | `state/` and `archive/` of an instance |
| [`extension.yaml`](#extensionyaml) | The author of an extension | Folder of an extension |
| [Contracts](#contracts) | The author of an extension | Any place in the extension |
| [`config.yaml`](#configyaml) | `config` | `~/.config/flowkit/` |

**Names.** Names in an extension, such as skills, types and settings, begin with a small Latin letter and go on with small letters, digits, `_` and `-`. Names in a project, such as instances, notes and works, may use letters of any alphabet, digits, `_` and `-`. A folder whose name does not fit needs `name` when it is connected.

**Text or file.** Where a field takes "text or file", write the text itself or `{file: <path>}`.

**Paths.** A path is relative to the folder of the file it is written in. A path that leads outside the project needs `flowkit allow-path`.

**References to notes.** `<id>` inside the instance, `<address>:<id>` elsewhere in the project. `@<n>` at the end names an edition.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q && flowkit init
E=extensions/research; mkdir -p $E/instructions $E/contracts $E/operations $E/templates
for i in order method record; do echo "Text of $i." > $E/instructions/$i.md; done
echo "# Title" > $E/templates/report.md
printf 'required: [found]\nproperties:\n  found: What was found\n' > $E/contracts/report.yaml
printf 'required: [title]\nproperties:\n  title: What was measured\n  value: The value\n' > $E/contracts/sample.yaml
printf 'properties:\n  last: The last step that was finished\n' > $E/contracts/progress.yaml
printf 'properties:\n  from: Old version\n  to: New version\n' > $E/contracts/versions.yaml
printf 'import json, sys\njson.dump({"result": {"found": "nothing"}}, sys.stdout)\n' > $E/operations/count.py
cp $E/operations/count.py $E/operations/migrate.py
mkdir -p $E/programs && echo 'print("samples")' > $E/programs/chart.py
mkdir -p rules robotics/arm/firmware robotics/arm/rules
echo "Answer in Russian." > rules/project.md
echo "Follow the style of the firmware." > robotics/arm/firmware/AGENTS.md
echo "Be brief." > robotics/arm/rules/delivery.md
-->

## `flowkit.yaml`

It makes a folder a project and lists what is connected.

<!-- file: flowkit.yaml -->
```yaml
format: 2
description: Личная вики                       # shown in the project entry
instructions: {file: rules/project.md}         # for every session of the project

extensions:                                    # every extension used here, except Core
  reading-list:
    version: 1.0.0                             # an installed version
    source: git+https://example.org/methods.git@v1.0.0#reading-list
  research:
    path: extensions/research                  # working mode: read from this folder

instances:                                     # folders, in the order of the lists
  - robotics
  - {path: robotics/arm, name: manipulator}    # another name than the folder has

search:
  external: false                              # never send texts of this project anywhere
```

| Field | Value | Meaning |
|---|---|---|
| `format` | `2`, required | Version of the format |
| `description` | text | What the project is |
| `instructions` | text or file | Given to every session after the general rules of FlowKit |
| `extensions.<id>.version` | `X.Y.Z` | The installed version this project uses |
| `extensions.<id>.source` | text | Where `sync` gets it: `git+<url>[@ref][#folder]`, `bundled`, or a folder. A folder relative to the project can be found on another machine, an absolute one cannot |
| `extensions.<id>.path` | path | A working folder, instead of `version` and `source` |
| `instances` | list | Paths of folders, or `{path, name}`. The address is made of the names of the instances around it |
| `search.semantic`, `search.model` | as in [`config.yaml`](#configyaml) | Choose the local search for this project |
| `search.external` | `false` only | Forbid an external service for this project |

## `instance.yaml`

It says which extension a folder uses and how the instance changes it for itself. `flowkit rules <address> --check` lists all that is wrong with it.

<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: research
description: "Манипулятор: прошивка и расчёты"

project:                              # the code this instance is about
  code: firmware
  rules: firmware/AGENTS.md

rules: Все величины в единицах СИ.    # for every skill
settings: {depth: deep}
extensions: {except: [reading-list]}  # which others can be used from here
places: {archive: old}                # another folder for closed works and editions
state: {samples: false}               # switch a part of the state off

skills:
  investigate:
    add: Называй прибор для каждой цифры.
    replace:
      delivery: {file: rules/delivery.md}
    use:
      overview: robotics.frame        # offer a skill of another instance
  frame: false                        # switch a skill off

secrets: {archive-key: archive/lab}   # which secret meets a need of the extension

types:
  meeting:
    description: Notes of one meeting
    when: After each call
```

<!-- setup
printf 'format: 1\nextension: core\n' > robotics/instance.yaml
-->

| Field | Value | Meaning |
|---|---|---|
| `format` | `1`, required | Version of the format |
| `extension` | id, required | The extension. Its version is in `flowkit.yaml` |
| `description` | text | What the instance is for |
| `project.code`, `project.docs` | folder | Code and documentation the instance works on |
| `project.rules` | file | Rules of that repository. Left out when the session already works inside `code` |
| `rules` | text or file | Added to every skill |
| `settings` | name: value | Values for the settings that skills declare |
| `extensions` | `all`, `none`, `{only: [ids]}`, `{except: [ids]}` | Which other installed extensions can be used from here; default `all` |
| `places.state`, `places.archive` | folder | Other folders for state and archive, below the instance or approved outside the project |
| `state.<part>` | `false` | Switches a part off |
| `skills.<name>` | `false` | Switches a skill off |
| `skills.<name>.add` | text or file | Added to this skill |
| `skills.<name>.replace.<assembly>` | `{text}`, `{file}` or names of assemblies | Takes the place of a named text that this skill uses |
| `skills.<name>.use.<alias>` | `<address>.<skill>` or `ext:<id>.<skill>` | Offers one more skill to call |
| `secrets.<need>` | name | The [secret](../using.md#secrets) for this need: a path inside `.secrets/`. Default: the name of the need. It allows nothing by itself |
| `types.<name>` | as in [`extension.yaml`](#extensionyaml) | A note type of this instance |

## `extension.yaml`

The manifest of an extension. How to use the parts is explained in [Writing an extension](../extensions.md).

<!-- file: extensions/research/extension.yaml -->
```yaml
format: 2
id: research
version: 1.0.0
description: Answer questions with evidence
requires: {core: ">=1.0,<2"}
entry: order                              # given when an instance is entered

assemblies:                               # named texts
  order: {file: instructions/order.md}
  method: {file: instructions/method.md}
  delivery: {text: "Give the answer first, then the evidence."}
  record: {file: instructions/record.md}

skills:
  frame:
    description: Turn a short request into a full brief
    outputs: contracts/brief.yaml
    instructions: [core.brief_form, core.frame]
  investigate:
    description: Answer a bounded question with evidence and limits
    inputs: contracts/brief.yaml
    outputs: contracts/report.yaml
    instructions: [core.framing, method, delivery, record]
    use:
      prepare: {target: frame, instructions: {text: "Name the units."}, required_inputs: [task]}
    operations: [count]
    delegation: {context: [core.flowkit, core.behaviour, order]}

operations:
  count:
    description: Count the samples
    inputs: core.brief
    outputs: contracts/report.yaml
    handler: operations/count.py
    timeout: 20
    secrets: [archive-key]
  migrate:
    description: Bring old state into the form of this version
    inputs: contracts/versions.yaml
    outputs: contracts/report.yaml
    handler: operations/migrate.py

programs:
  chart:
    description: A page with the samples
    run: [python3, programs/chart.py]
    secrets: [archive-key]
    url: http://127.0.0.1:8400/

secrets:
  archive-key: {description: Key of the archive of samples, as: value, required: false}

types:
  report:
    description: The finished answer to one question
    when: At the end of an investigation
    template: templates/report.md
    on_change: {hint: "Notes based on this report may need a review."}

relations:
  supports: {description: "The source gives evidence for the target.", from: [report], to: [report, core.note]}

layout:
  reports: Finished reports

state:
  works: {include: core.works, fields: {estimate: Hours of work}}
  samples: {kind: records, fields: contracts/sample.yaml}
  progress: {kind: document, schema: contracts/progress.yaml, file: progress.yaml}

migrate: migrate
initialize: frame
```

| Field | Value | Meaning |
|---|---|---|
| `format` | `2`, required | Version of the format |
| `id`, `version`, `description` | required | Name, `X.Y.Z`, and what the method is for |
| `requires.core` | comparisons joined by commas | Versions of Core it works with |
| `entry` | section | Text for every session that enters an instance |
| `assemblies.<name>` | section | A text with a name. An instance can replace it |
| `skills` | at least one | See below |
| `operations` | | See below |
| `programs` | | See below |
| `secrets.<need>` | `description` (required), `as`, `required` | What operations and programs need, see below |
| `types.<name>` | `description` (required), `when`, `template`, `on_change` | Kinds of notes |
| `relations.<name>` | `description` (required), `from`, `to` | Meaning of a link, and which types it may join: own ones and `core.note` |
| `layout.<folder>` | text | First folders with descriptions, copied into the map when an instance is connected |
| `state.<part>` | | See below |
| `migrate` | operation | Converts the state during `upgrade` |
| `initialize` | skill | Offered after `connect`. Default: the skill named `initialize`, else the one of Core |

The field `process` is accepted and ignored.

**Sections.** A section is one of these:

| Form | Meaning |
|---|---|
| `{text: ...}` | The text itself |
| `{file: <path>}`, or a string ending in `.md` | A file of the extension |
| `{assemble: [<names>]}`, or a name, or a list of names | Assemblies in this order |
| `{state_fields: [<part>, <part>.<field>]}` | The current content of the state |

A name is an own assembly, `core.<name>` for one of Core, or one of `instance.metadata`, `project.description`, `project.instructions`, `project.code`, `project.docs`, `project.rules`. A text may contain `{{task.<field>}}` for a field of the brief.

**Skills.**

| Field | Value | Meaning |
|---|---|---|
| `description` | text, required | The result it gives. Agents choose by it |
| `instructions` | section, required | How to do it |
| `inputs`, `outputs` | contract file, `core.brief` or `core.result` | The brief and the result. Default: those two of Core |
| `use` | list of skill names, or `<alias>: <target>` | Skills it may call |
| `use.<alias>.target` | skill, or `ext:<id>.<skill>` | Default: the alias |
| `use.<alias>.instructions` | section | Added to the called skill |
| `use.<alias>.assemble` | names | Texts for the one who calls |
| `use.<alias>.required_inputs` | field names | What the caller has to fill on this route |
| `operations` | names | Operations shown with the skill |
| `delegation.context` | section | Texts for an executor in another session |

**Operations.** `description`, `inputs`, `outputs` and `handler` (a `.py` file) are required. `timeout` is 1 to 300 seconds, 10 by default. `secrets` lists the needs it uses. A skill and an operation cannot have the same name. The messages of a handler are described [here](../extensions.md#operations).

**Programs.** What a person starts with `flowkit run`. How to write one is described [here](../extensions.md#programs).

| Field | Value | Meaning |
|---|---|---|
| `description` | text, required | What it is good for |
| `run` | list of texts, required | The command line. A word with a slash or the ending `.py` is a file of the extension, unless it begins with `/` or `-` or has `://` |
| `secrets` | names | The needs it uses |
| `url` | text | Where to see it. `{{settings.<name>}}` inserts a setting that a skill declares |
| `several` | `true` or `false` (default) | Whether it may run more than once at a time for one instance |

**Secrets.** `as` is `value` (default), the text of the secret, or `file`, the path of its file. `required` is `true` by default: without the secret the operation or program does not start. Each need is used by at least one of them, and `migrate` uses none. How a handler gets them is described [here](../extensions.md#secrets).

**State parts.**

| Form | Meaning |
|---|---|
| `core.works`, or `{include: core.works, fields: {<name>: <description>}}` | Works, with fields of your own |
| `{kind: records, fields: <contract>}` | Named records; the contract describes one |
| `{kind: document, schema: <contract>}` | One document |

`file` gives the last two another name than `<part>.yaml` in the state folder.

**Change rules.** `on_change` here and in `map.yaml` is `notify`, `{hint: <text>}` or `{operation: <name>}`. The operation has to accept `path`, `id`, `event` and `edition`. `urgent: true` beside `hint` or `operation` tells the agent to handle the change now.

## Contracts

A contract describes what goes in or comes out of a skill or operation, a record or a document. The short form:

<!-- file: extensions/research/contracts/brief.yaml -->
```yaml
# The brief of an investigation.
required: [task]
properties:
  task: What must be found out
  based_on: {type: array, items: {type: string, format: reference}, description: Notes to start from}
  depth: {type: string, enum: [quick, normal, deep], description: How deep to dig}
system:
  code: instance.project.code
  mode: call.mode
settings:
  depth: normal
```

<!-- run -->
```sh
flowkit approve --path extensions/research
flowkit validate extensions/research
flowkit rules robotics.manipulator --check
```

<!-- output -->
```
instance: robotics.manipulator
file: /home/you/wiki/robotics/arm/instance.yaml
valid: true
problems: []
```

| Field | Value | Meaning |
|---|---|---|
| `required` | list | Fields that must be there |
| `properties.<field>` | text, or JSON Schema | A text allows any value that is not empty |
| `system.<field>` | source | Filled by FlowKit. Passing it is an error |
| `settings.<field>` | value | Default of a field that an instance can set. The field must be in `properties` |

Fields that are not declared are refused. `format: reference` on a text checks that the note exists. An object with the single field `file` or `path` hands over a file with an assignment.

| Source | Value |
|---|---|
| `instance.address`, `instance.folder`, `instance.description` | The instance whose skill it is |
| `instance.project.code`, `instance.project.docs` | Folders from its `instance.yaml` |
| `caller.address`, `caller.folder`, `caller.project.code`, `caller.project.docs` | The instance named with `--from` |
| `project.root` | Folder of the project |
| `call.mode` | `agent` for an assignment, else `human` |

A source without a value leaves the field out. A file with `type` or `$schema` at the top is read as JSON Schema 2020-12. It must have `type: object` and `additionalProperties: false`, and cannot have `system` or `settings`. A result may always have `brief`, `assumptions` and `open_questions` in addition.

## `map.yaml`

What FlowKit knows about the notes of an instance. Files that `flowkit.yaml` or an `instance.yaml` name as rules, replaced texts or templates do not belong here. Change it with `register`, `describe`, `link`, `ignore`, `forget` and `accept`.

<!-- setup
mkdir -p robotics/обзоры robotics/arm/решения
echo "# Обзор DDS" > "robotics/обзоры/Обзор DDS.md"
echo "# Бюджет задержки" > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics "обзоры/Обзор DDS.md"
flowkit describe robotics.manipulator решения --about "Принятые решения и их причины" --on-change notify
flowkit register robotics.manipulator "решения/Бюджет задержки.md" --about "Сколько времени отводим на обмен"
flowkit link robotics.manipulator бюджет-задержки based_on robotics:обзор-dds@1
flowkit ignore robotics.manipulator --add "firmware/**"
-->

<!-- run -->
```sh
cat robotics/arm/map.yaml
```

<!-- output -->
```yaml
format: 1
ignore:
- firmware/**
folders:
...
  решения:
    about: Принятые решения и их причины
    on_change: notify
files:
  решения/Бюджет задержки.md:
    id: бюджет-задержки
    type: note
    about: Сколько времени отводим на обмен
    links:
      based_on:
      - robotics:обзор-dds@1
    edition: 1
    digest: sha256:745d6485df450611c76737f2731f9b089a0a200779a7037fe1bf3046048b4a92
```

| Field | Value | Meaning |
|---|---|---|
| `format` | `1` | Version of the format |
| `ignore` | list of globs | Files that are no notes |
| `folders.<path>.about` | one line | What the folder is for |
| `folders.<path>.on_change` | change rule | For all files below it |
| `files.<path>.id` | name | Permanent name of the note. Stays when the file moves |
| `files.<path>.type` | type | A type of the extension, of the instance or of Core |
| `files.<path>.about` | one line | What the note says |
| `files.<path>.links.<relation>` | list of references | Links from this note |
| `files.<path>.edition` | number | Raised by every registered change |
| `files.<path>.digest` | `sha256:...` | Checksum of the registered text |
| `files.<path>.on_change` | change rule | For this file |

Old editions that something names are kept in `archive/editions/<id>/<edition>.<ending>`.

## `works.yaml`

`state/works.yaml` holds the live works, `archive/works.yaml` the closed ones in the same form. If an extension has several parts of works, each has files of its own name. The order is the queue. Change it with `set`, `move` and `reopen`.

<!-- setup
flowkit set robotics.manipulator works.контур title="Контур управления за 10 мс"
flowkit set robotics.manipulator works.часы title="Проверить часы" parent=контур
flowkit set robotics.manipulator works.часы status=done outcome="Часы монотонны"
flowkit set robotics.manipulator works.расчёт title="Расчёт задержки" parent=контур after=[часы] status=active urgent=true estimate=6 question="Укладываемся ли в 10 мс?" open+="Какой худший случай?" now="Сравниваю две оценки" materials+=бюджет-задержки
-->

<!-- run -->
```sh
cat robotics/arm/state/works.yaml
```

<!-- output -->
```yaml
format: 1
works:
  контур:
    title: Контур управления за 10 мс
    status: open
    done:
      часы: Часы монотонны
    updated: '2026-12-31'
  расчёт:
    title: Расчёт задержки
    parent: контур
    after:
    - часы
    status: active
    urgent: true
    question: Укладываемся ли в 10 мс?
    open:
    - Какой худший случай?
    now: Сравниваю две оценки
    materials:
    - бюджет-задержки
    updated: '2026-12-31'
    estimate: 6
```

| Field | Value | Meaning |
|---|---|---|
| `title` | one line, required | What the work is |
| `parent` | work | The work it belongs to. A parent closes after its children |
| `after` | list of works | What has to be closed before it can start |
| `status` | `open`, `active`, `paused`, `done`, `cancelled` | `done` and `cancelled` close it |
| `urgent` | `true` | Ahead of the queue; sessions that hear of it are told to handle it now |
| `skill` | address of a skill | The skill it is done with. Filled by `open --work` |
| `question` | text | What has to be found out |
| `open` | list of texts | Questions that are left |
| `now` | text | What is going on |
| `materials` | list of references | Notes it relies on. FlowKit adds the editions when it closes |
| `outcome` | text | What came out. Required for `done` |
| `done` | work: line | Outcomes of closed children. Filled by FlowKit |
| `updated`, `closed` | date | Filled by FlowKit |
| others | any | Fields that the extension declares under `fields` |

Other state parts are `<part>.yaml` in the same folder: a mapping of names to records, or one document. Their form is the contract of the extension.

## `config.yaml`

Your settings on this machine. Change them with `flowkit config <key> <value>` in a terminal.

```yaml
search:
  semantic: http                                     # off, local or http
  http:
    url: https://openrouter.ai/api/v1/embeddings
    model: <model of the service>
    key_secret: openrouter-api-key                   # name of the secret with the key
  external: true                                     # allow sending texts to the service
```

| Field | Value | Meaning |
|---|---|---|
| `search.semantic` | `local` (default), `http`, `off` | How to search by meaning |
| `search.model` | preset | Which [local model](../install.md#semantic-search): `embeddinggemma-2` (default), `embeddinggemma-2-full`, `multilingual-e5-small` |
| `search.threads` | 1 to 256, default 4 | Threads of the processor for local models |
| `search.http.url`, `search.http.model` | text | Address and model of an external service |
| `search.http.key_env` | text | Name of the environment variable with the key. It comes first |
| `search.http.key_secret` | name | Name of the [secret](../using.md#secrets) with the key, looked for in your own folder and then in the project |
| `search.http.key` | text | The key itself, if neither of these has one. Commands show it as `(hidden)` |
| `search.external` | `true` or `false` (default) | Whether texts may be sent to the service |

## Other files

| File | Content |
|---|---|
| `.flowkit/` in a project | Memory of this machine: sessions and what they are bound to, assignments, notices, running programs, copies of registered notes, the search index. Not in git, not meant for reading |
| `.gitattributes` | A list between two comment lines that lets git merge maps and state with FlowKit. `flowkit setup-git` keeps it |
| `.secrets/` in a project, `~/.config/flowkit/secrets/` | [Secrets](../using.md#secrets), one file each. The path inside the folder is the name |
| `~/.config/flowkit/approvals/` | What you approved. Change it only with the commands |
| `~/.local/share/flowkit/extensions/<id>/<version>/` | Installed extensions |
| `~/.config/systemd/user/flowkit-*.service` | Programs that `service-enable` keeps running. `service-disable` removes the file |
