# What may stand in instance.yaml?

`instance.yaml` turns a folder into an instance of one extension and says how this instance differs from what the extension brings: its description, the code it is about, settings, extra rules, replaced texts, further skills, note types, and the folders for its data. Only `format: 1` and `extension` are required. A mistake in the file disables this one instance; the rest of the project goes on. [`flowkit rules <address> --check`](../reference/commands/settings.md#rules) lists everything that is wrong with it at once.

[`connect`](connecting.md) creates the file, [`settings`](../reference/commands/settings.md#settings) changes values in it, and [`relink`](../reference/commands/notes.md#relink) corrects the addresses in `use` after an instance got another one. All three keep your comments. The rest is written by hand, by a person or by an agent on their request. The file belongs to the instance and not to the extension, so an [upgrade](upgrading-extensions.md) leaves it alone.

## A complete example

The extension `research` of this example has the skills `frame` and `investigate`, a named text `delivery`, a setting `depth`, the state parts `works` and `samples`, and a need for a secret, `archive-key`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
E=extensions/research; mkdir -p $E/contracts $E/operations
printf 'required: [task]\nproperties:\n  task: What must be found out\n  depth: {type: string, enum: [quick, normal, deep], description: How deep to dig}\nsettings: {depth: normal}\n' > $E/contracts/brief.yaml
printf 'properties:\n  title: What was measured\n' > $E/contracts/sample.yaml
printf 'import json, sys\njson.dump({"result": {"result": "nothing"}}, sys.stdout)\n' > $E/operations/count.py
cat > $E/extension.yaml <<'Y'
format: 2
id: research
version: 1.0.0
description: Answer questions with evidence
assemblies:
  method: {text: "Look at the primary sources first."}
  delivery: {text: "Give the answer first, then the evidence."}
skills:
  frame:
    description: Turn a short request into a full brief
    instructions: [core.frame]
  investigate:
    description: Answer a bounded question with evidence and limits
    inputs: contracts/brief.yaml
    instructions: [method, delivery]
    operations: [count]
operations:
  count: {description: Count the samples, inputs: core.brief, outputs: core.result, handler: operations/count.py, secrets: [archive-key]}
secrets:
  archive-key: {description: Key of the archive of samples, required: false}
state:
  works: core.works
  samples: {kind: records, fields: contracts/sample.yaml}
Y
flowkit approve --path $E
flowkit connect core robotics
flowkit connect ./$E robotics/arm --name manipulator
mkdir -p robotics/arm/firmware robotics/arm/rules
echo "Следуй стилю прошивки." > robotics/arm/firmware/AGENTS.md
echo "Сначала вывод, потом одна таблица." > robotics/arm/rules/delivery.md
-->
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
<!-- run -->
```sh
flowkit rules robotics.manipulator --check
```
<!-- output -->
```
instance: robotics.manipulator
file: /home/you/wiki/robotics/arm/instance.yaml
valid: true
problems: []
```

## The fields

| Field | Value | Default |
|---|---|---|
| `format` | the number `1`, required | |
| `extension` | id of an extension, required. Its version stands in [`flowkit.yaml`](flowkit-yaml.md) | |
| `description` | text that is not blank | see below |
| `project` | mapping with `code`, `docs`, `rules` | nothing |
| `rules` | [text or file](yaml-files.md) | nothing |
| `settings` | mapping: setting to value | the defaults of the extension |
| `extensions` | `all`, `none`, `{only: [ids]}` or `{except: [ids]}` | `all` |
| `places` | mapping with `state`, `archive` | `state` and `archive` in the instance folder |
| `state` | mapping: part to `true` or `false` | every part is on |
| `skills` | mapping: skill to `true`, `false` or `{add, replace, use}` | every skill is on and unchanged |
| `secrets` | mapping: need to the name of a secret | each need has the secret of its own name |
| `types` | mapping: name to a note type | the types of the extension and of Core |

Paths in this file start at the folder of the instance. A field that takes a mapping may be there without a value, which means empty. `description:`, `rules:` and `extensions:` with nothing behind them are refused.

`description` says what the instance is for, and it stands beside the address in every list. Without it the description of the extension is taken. An instance of Core has none to take, so it gets the description of its folder in the map of the instance around it, and without that the words "Notes in" and its folder.

## What the instance works on: `project`

Every key is optional.

| Key | Value | What it does |
|---|---|---|
| `code` | folder | The code this instance is about. Entry and skills name it, and contracts can take it from the [system source](contract-files.md) `instance.project.code` |
| `docs` | folder | The same for documentation, as `instance.project.docs` |
| `rules` | file | Rules of that code repository, such as its `AGENTS.md`. Given in the [entry](entries.md) of the instance |

`rules` is left out when the working folder of the session lies inside `code`, because an agent environment reads the rules of the repository it works in by itself.

Paths may lead out of the project after a person allowed them with [`allow-path`](../reference/commands/project.md#allow-path). A path that is missing, not allowed or in `.secrets` does **not** disable the instance. The fact is left out, and the entry of the instance and `rules --check` say so, the check under `warnings` with `valid: true`. The reason: the code may simply not be checked out on this machine, and the notes are useful without it. An unknown key under `project` is an ordinary mistake, `invalid_fields`, and so is a value that is no text, `invalid_value`.

## Settings and rules

`settings` gives values to the settings that the skills of the extension declare in their input contracts. An operation that declares a setting of the same name gets the value too. A value is checked against the contract of every skill that has the setting: an unknown name gives `unknown_setting`, a wrong value `schema_validation`. `null` does not mean the default: it is checked like any other value, and most contracts refuse it. Remove the line to get the default back, or use `flowkit settings <address> <name> --unset`. A caller who passes the field in a brief wins over the setting.

`rules` holds for every skill of the instance. It is given once, in the [entry](entries.md) of the instance, and with the skill to an executor who gets no entry. It is text as it stands: `{{task.…}}` in it is not replaced.

## Changing one skill: `skills`

`false` switches a skill off. Opening it gives `skill_disabled`, and a skill that wants to call it shows the call as not available. `true` and an absent skill mean the same: on and unchanged. A mapping changes the skill:

| Key | Value | What it does |
|---|---|---|
| `add` | text or file | Added to this skill only |
| `replace.<assembly>` | `{text: …}`, `{file: …}`, a path ending in `.md`, or the names of assemblies | Takes the place of a named text that this skill uses |
| `use.<alias>` | `<address>.<skill>` or `ext:<extension>.<skill>` | Offers one more skill to call from this one |

For `replace`:

- The name has to be a named text that the skill really uses, directly or inside another one. `flowkit rules <address>` prints the texts and where each comes from; for any other name the error lists the possible ones in `used`.
- Names of assemblies refer to the extension's own ones or to `core.<name>`. They stand for the original texts, so `replace: {delivery: [delivery, core.behaviour]}` adds to a text instead of dropping it, without going round in circles.
- The replacement holds in this skill only. For the same change in two skills write it twice.
- `state_fields` and new named texts cannot be defined here; both belong to the extension.

`add` and the replacements may use the fields of the brief as `{{task.<field>}}`. A field that the brief does not have does not disable the instance. It shows when this skill is opened, with `invalid_template`, and in `rules --check`.

For `use`: the alias must not be one that the skill already has. A target of the wrong form disables the instance. A target that has the right form but cannot be reached does not, because the other instance may be broken or away for a while: the skill opens and says in place of the call that it is not available. `rules --check` still lists it, with the code that opening the target would give, such as `unknown_instance`.

How these texts are ordered, which one wins, and what an instance can never change is described in [Which text wins, and what can an instance not change](local-rules.md).

## Data: `places` and `state`

`places.state` and `places.archive` name other folders for the [state](works-yaml.md) and for the archive, where closed works and [old editions](editions.md) go. Each is a folder of its own:

- below the folder of the instance, or outside the project in a folder that a person allowed;
- not the instance folder itself or one around it, and the two not equal or inside each other;
- not in `.git` or `.flowkit`, and not in `.secrets`;
- not in the folder or in a place of another instance.

Symbolic links are followed before this is checked. A place in `.secrets` gives `invalid_path`, one outside the project without permission `path_not_approved`. The last rule is about an instance nested in this folder and about two instances with the same place outside. It gives `invalid_location` and breaks only the instance that reaches into the other. Everything else gives `invalid_instance`. The last rule holds in the other direction too: an instance whose own folder lies in a place of another one is refused with `invalid_location`.

Changing a place moves nothing. The instance looks into the new folder from the next command on, finds no state there and starts with empty parts, while the old files stay where they were. Move the folder yourself in the same step.

`state.<part>: false` switches a part of the state off. Its file stays untouched; commands for it are refused with `part_disabled`.

## `extensions`, `secrets` and `types`

`extensions` decides which other extensions this instance may use, through `use` or by a one-off call. Its own and Core always count as allowed. An id that is not installed is no mistake. What the restriction covers is described in [Which other extensions and notes can an instance use](visibility.md).

`secrets` tells which secret meets a need: a name in the store, with `/` for folders, such as `archive/lab` for `.secrets/archive/lab`. The line gives no permission. A person allows the use of a secret, see [How long does the permission to use a secret hold](secret-grants.md).

A type under `types` has the fields of a type in an extension: `description` is required; `when`, `template` and `on_change` are optional. `template` is a file in the folder of the instance and must exist. `on_change` may name an operation of the extension. The name must not be one that the extension or Core already uses.

## What is refused

| Mistake | Code |
|---|---|
| `format` is missing or not the number 1; a skill, state part or need that the extension does not have; a type name in use; another value for `extensions`; a place that breaks the rules above | `invalid_instance` |
| Unknown field; `extension` missing; `description` of a type missing | `invalid_fields` |
| Blank text, a list or text where a mapping belongs, a state part that is not `true` or `false`, a wrong change rule | `invalid_value` |
| A key or the id of an extension that is no name of an extension, such as `Bad` | `invalid_name` |
| Setting that no contract declares | `unknown_setting` |
| Value that does not fit the contract of a setting | `schema_validation` |
| Replacement of a text the skill does not use, or one with `state_fields` or new names | `invalid_replacement` |
| Replacement by plain text without `text:`, or by the name of an assembly that does not exist | `invalid_assembly`, `unknown_assembly` |
| `use` with a target of another form, or an alias that is taken; a wrong target that begins with `ext:` | `invalid_use`; `invalid_address` |
| Named file does not exist (`rules`, `add`, `replace`, `template`) | `missing_file` |
| File or place outside the project without permission; the message has the command to allow it | `path_not_approved` |
| File or place in `.secrets`, file in `.flowkit`; name of a secret that leaves the store | `invalid_path` |
| Extension that `flowkit.yaml` does not declare | `extension_not_declared` |

`rules --check` goes through the whole file and lists every mistake it can find. All other commands name the first one as the reason why the instance is disabled:

<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: research
settings: {depth: deepest, colour: red}
skills:
  investigate:
    replace: {intro: {text: Коротко.}}
  report: false
```
<!-- run -->
```sh
flowkit rules robotics.manipulator --check
```
<!-- output -->
```
instance: robotics.manipulator
file: /home/you/wiki/robotics/arm/instance.yaml
valid: false
problems:
- code: invalid_instance
  message: research has no skill report.
  details:
    names:
    - report
    known:
    - frame
    - investigate
- code: schema_validation
  message: 'setting depth: ''deepest'' is not one of [''quick'', ''normal'', ''deep'']'
  details:
    label: setting depth
    pointer: ''
    constraint: enum
- code: unknown_setting
  message: No skill of research has the setting 'colour'.
  details:
    setting: colour
    known:
    - depth
- code: invalid_replacement
  message: Skill investigate does not use an assembly 'intro'.
  details:
    field: skills investigate replace
    assembly: intro
    used:
    - delivery
    - method
```
<!-- run: fails -->
```sh
flowkit open robotics.manipulator
```
<!-- output -->
```
error:
  code: broken_instance
  message: 'robotics.manipulator is disabled: research has no skill report.'
  details:
    address: robotics.manipulator
    reason:
      code: invalid_instance
      message: research has no skill report.
      details:
        names:
        - report
        known:
        - frame
        - investigate
```

To repair the file, correct the listed lines and run the check again. Nothing else has to be repeated: the file is read anew by each command. Notes and state of a disabled instance stay untouched; what still works meanwhile is described in [What happens to a project when one instance is broken](broken-instances.md).

A check says that the file fits the extension. It does not say that a secret is stored or allowed, or that the texts are good instructions. `flowkit open <address>.<skill>` shows the result as an agent gets it.
