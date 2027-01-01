# How do I add note types, relations and first folders?

Declare them in `extension.yaml`: `types` says what a note is, when to write one and which template it follows; `relations` says what a link means and which way it points; `layout` names the folders that a new instance starts with. Add them only where agents have to find such notes, link them by rule or treat them differently. For everything else `core.note`, the plain note that every instance has, is enough.

The author of `decisions` wants each decision in a note of its own, so that agents can find the decisions of a project and see which one replaces which.

## Starting state

The extension is connected in working mode as `choices`, with one skill `decide`. It has no types of its own yet.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/templates
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
Y
cat > extensions/decisions/instructions/decide.md <<'Y'
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
Y
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
-->

## A type, its template, a relation, a folder

The template is the shape of a new note. It is an ordinary Markdown file without a header:

<!-- file: extensions/decisions/templates/decision.md -->
```markdown
# What was decided

## Why

## What was rejected, and why
```

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

assemblies:
  method: {file: instructions/decide.md}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: [method, core.write_note]

types:
  decision:
    description: One decision with its reasons and the options that were rejected
    when: A question was decided
    template: templates/decision.md

relations:
  replaces: {description: "The source is in force instead of the target. From the new decision to the old one.", from: [decision], to: [decision]}

layout:
  decided: Decisions, one note for each
```

The parts and the choices in them:

- **`types`.** `description` says what a note of this type is and is required. `when` tells an agent when to pick the type. `template` is a file of the extension that shows the shape. A type may also say what happens [when such a note changes](react-to-changed-note.md).
- **`relations`.** `description` is required: write what the link means and which way it points. `from` and `to` list the types that the two ends may have, your own and `core.note`. Without them the relation joins any notes.
- **`layout`.** A folder and what belongs into it.

The exact rules are in [what may stand in extension.yaml](../contracts/extension-yaml.md).

The skill now has two texts, its method and `core.write_note` of Core, so that its agent knows how to write a note and register it. A list holds names, so the file of the method [got a name](let-instances-replace-text.md) under `assemblies`.

A type says nothing about folders: a `decision` may lie anywhere in the instance, and a folder may hold any types. Core already has the relations `based_on`, `part_of`, `requires`, `refines`, `illustrates` and `about`. Add a relation only for a meaning they lack. A name of Core cannot be taken again, neither a relation nor the type `note`.

## What the instance offers now

<!-- run -->
```sh
flowkit validate extensions/decisions
flowkit types choices
```

<!-- output -->
```
valid: true
...
types:
- decision
relations:
- replaces
state: []
instance: choices
types:
- name: note
  defined_by: core
...
- name: decision
  defined_by: decisions
  description: One decision with its reasons and the options that were rejected
  when: A question was decided
  template: /home/you/wiki/extensions/decisions/templates/decision.md
relations:
...
- name: replaces
  defined_by: decisions
  description: The source is in force instead of the target. From the new decision to the old one.
  from:
  - decisions.decision
  to:
  - decisions.decision
```

`flowkit types <instance>` is what an agent reads before it writes a note: the types with their templates and the relations with their directions.

## The layout reaches new instances only

`layout` is copied into the map when an instance is connected, and never applied again. The instance `choices` was connected before the layout existed, so it does not get the folder:

<!-- run -->
```sh
flowkit map choices
```

<!-- output -->
```
instance: choices
folder: choices
folders: []
files: []
```

A new instance does:

<!-- run -->
```sh
flowkit connect ./extensions/decisions more --description "Решения по софту"
flowkit map more
```

<!-- output -->
```
...
instance: more
folder: more
folders:
- path: decided
  about: Decisions, one note for each
  files: 0
files: []
```

The map describes the folder; it is not created on the disk, so whoever writes the first decision creates it. An upgrade does not apply a changed layout either: it only names the difference under `layout_changes` for the owner.

From then on the owner of the instance decides about folders: they rename them, describe others and put notes where they like. So a skill must not rely on the path `decided/`. It should read the map with `flowkit map` and choose a folder by its description. The owner of `choices` creates the folder and describes it with `flowkit describe`, as below.

## Write and link

Two decisions and one plain note with measurements:

<!-- run -->
```sh
mkdir -p choices/decided
flowkit describe choices decided --about "Decisions, one note for each"
printf '# DDS: Fast DDS\n' > choices/decided/fast-dds.md
printf '# DDS: Cyclone DDS\n' > choices/decided/cyclone-dds.md
printf '# Замеры задержки\n' > choices/decided/latency.md
flowkit register choices decided/fast-dds.md decided/cyclone-dds.md --type decision
flowkit register choices decided/latency.md
flowkit link choices cyclone-dds replaces fast-dds
flowkit link choices cyclone-dds based_on latency
flowkit links choices cyclone-dds
```

<!-- output -->
```
...
outgoing:
- relation: replaces
  note: fast-dds
  type: decision
  path: choices/decided/fast-dds.md
- relation: based_on
  note: latency
  type: note
  path: choices/decided/latency.md
incoming: []
```

The goal is reached: the decisions are findable by type, and the link says that the new one is in force instead of the old one. A search can be narrowed to the type ([find a note](find-note.md)). How registering works is in [its contract](../contracts/registration.md).

## A link or a type that does not fit

`replaces` joins two decisions, so it refuses a plain note:

<!-- run: fails -->
```sh
flowkit link choices cyclone-dds replaces latency
```

<!-- output -->
```
error:
  code: relation_mismatch
  message: The relation replaces does not join decisions.decision to core.note.
  details:
    relation: replaces
    types:
      from: decisions.decision
      to: core.note
    allowed:
    - from:
      - decisions.decision
      to:
      - decisions.decision
```

No link was written. Register `latency` as a decision if it is one, or use `based_on`. A type that nobody declares is refused at registration:

<!-- run: fails -->
```sh
flowkit register choices decided/latency.md --type measurement
```

<!-- output -->
```
error:
  code: unknown_type
  message: choices has no note type 'measurement'.
  details:
    type: measurement
    known:
    - note
    - decision
```

In the manifest, `from` or `to` with a type that does not exist gives `invalid_manifest` at `flowkit validate`, and so does a type or relation with a name of Core.

## What changes later

The owner of an instance may add types of their own under `types` in `instance.yaml`, but cannot change yours ([local rules](../contracts/local-rules.md)).

Renaming or removing a type in a new version is a breaking change. FlowKit checks a type and the ends of a relation only when a note is registered or linked: notes and links that already exist keep the old name, and `flowkit problems` lists them as `unknown_types` and `unfit_links`. Keep type and relation names once others use them, and add a new one instead of changing the meaning of an old one.
