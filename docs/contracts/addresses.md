# How are instances and notes named?

An instance has an address made of names joined by dots, such as `robotics.arm`: the names of the connected folders around it, from the outside in, and its own name at the end. A skill adds its name, `robotics.arm.investigate`. A note is named by the address of its instance and its id, `robotics:обзор-dds`, and inside its own instance by the id alone. A skill of an extension without an instance is `ext:<extension>.<skill>`. All of these hold inside one project; there is no name that leads into another project.

## The name of an instance

| Path of the folder | Name |
|---|---|
| any folder | the last part of its path |
| `.`, the root of the project | the id of its extension, for example `core`. While its `instance.yaml` cannot be read and it has no `name`, it is listed as `.` |

`name` in [`flowkit.yaml`](flowkit-yaml.md), or `connect --name`, gives another one. A name starts with a letter of any alphabet or a digit and goes on with letters, digits, `_` and `-`. Capitals count: `Arm` and `arm` are two names. A folder called `мои заметки` or `v1.2` therefore needs a `name`; the refusal `invalid_name` suggests one.

## The address of an instance

Only *connected* folders count. A folder in between that is no instance does not show in the address:

| Folder | Connected | Address |
|---|---|---|
| `robotics` | yes | `robotics` |
| `robotics/parts` | no | |
| `robotics/parts/arm` | yes, as `manipulator` | `robotics.manipulator` |
| `robotics/parts/arm/grip` | yes | `robotics.manipulator.grip` |
| `deep/tools` (`deep` is not connected) | yes | `tools` |
| `.` | yes, extension `core` | `core` |

The last line has a consequence: an instance in the root of the project stands beside the others and not around them. Its folder contains `robotics`, but the address is not `core.robotics`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
mkdir -p robotics/parts/arm/grip deep/tools
flowkit connect core robotics
flowkit connect core robotics/parts/arm --name manipulator
flowkit connect core robotics/parts/arm/grip
flowkit connect core deep/tools
flowkit connect core .
echo "# Обзор DDS" > "robotics/Обзор DDS.md"
echo "# Бюджет задержки" > "robotics/parts/arm/Бюджет задержки.md"
flowkit register robotics "Обзор DDS.md"
flowkit register robotics.manipulator "Бюджет задержки.md"
-->
<!-- run -->
```sh
flowkit status | grep -A 1 'address:'
```
<!-- output -->
```
- address: robotics
  path: robotics
--
- address: robotics.manipulator
  path: robotics/parts/arm
--
- address: robotics.manipulator.grip
  path: robotics/parts/arm/grip
--
- address: tools
  path: deep/tools
--
- address: core
  path: .
```

An address is unique in the project. Two folders that would get the same one are refused, by `connect` before it writes anything and by every command if `flowkit.yaml` was edited by hand:

<!-- run: fails -->
```sh
flowkit connect core shared/tools
```
<!-- output -->
```
error:
  code: invalid_project
  message: Two instances have the address tools. Give one a name.
  details:
    address: tools
```

`flowkit connect core shared/tools --name shared-tools` settles it.

An address follows from the paths and names. It changes when the folder is connected under another name or path, and when a folder around it is connected or disconnected: connecting `robotics/parts` above would turn `robotics.manipulator` into `robotics.parts.manipulator`. What FlowKit does with the references to the old address is described in [What happens to references when the address of an instance changes](changed-addresses.md).

## Skills

`<address>.<skill>` names a skill of an instance, `ext:<extension>.<skill>` one of an extension used without an instance. An extension used this way has to be Core, declared in the project or installed, see [How do I use an extension without connecting it](../scenarios/use-method-once.md).

A route of a skill can be opened by its alias, `robotics.manipulator.investigate.prepare`. A route that the extension declares leads to the called skill with the instructions of this route, one that an instance [has added](instance-yaml.md) to the skill as it is. Further aliases may follow.

An address of a skill has the same form as that of an instance, so one text can mean both. FlowKit takes the longest part that is the address of a connected instance, and reads the rest as skill and aliases. If `robotics` has a skill `check` and a nested instance is called `check` too, `robotics.check` is the instance, and the skill cannot be reached by this address. Connect the inner folder under another name.

Operations are not addressed with a dot: [`call`](../reference/commands/work.md#call) takes the instance and the name of the operation as two values, or `ext:<extension>` for the first.

## Notes

`[<address>:]<id>[@<edition>]`

| Written | Means |
|---|---|
| `обзор-dds` | the note of the same instance, in its current edition |
| `robotics:обзор-dds` | the note of the instance `robotics` |
| `robotics:обзор-dds@2` | its edition 2, whatever is current |
| `обзор-dds@2` | edition 2 of a note of the same instance |

"The same instance" is the one whose map, work or command the reference stands in. Before it is written to a file, FlowKit leaves out an address that is the instance's own. The other forms mean the same and are shortened: in `robotics`, `robotics:обзор-dds` becomes `обзор-dds`.

The id is the permanent name that the [map](map-yaml.md) gives a note, and not its path or title. The edition is a whole number from 1 without leading zeros. When a link should name one is explained in [What is an edition](../concepts/edition.md).

Some commands take a path as well as an id where they ask for a note of a given instance, for example [`link`](../reference/commands/notes.md#link) for its first note. [`read`](../reference/commands/notes.md#read) does not. A target of a link and a reference in a file are always written with the id.

<!-- run -->
```sh
flowkit link robotics.manipulator бюджет-задержки based_on robotics:обзор-dds@1
flowkit read robotics.manipulator robotics:обзор-dds
```
<!-- output -->
```
instance: robotics.manipulator
note: бюджет-задержки
path: Бюджет задержки.md
added:
- robotics:обзор-dds@1
links:
  based_on:
  - robotics:обзор-dds@1
archived_editions:
- robotics:обзор-dds@1
ref: robotics:обзор-dds
instance: robotics
path: Обзор DDS.md
status: unchanged
id: обзор-dds
type: note
edition: 1
file: /home/you/wiki/robotics/Обзор DDS.md
```

## Works and other state

A command names a part of the state or a record in it by `<part>` and `<part>.<record>`, always together with the address of the instance: `flowkit set robotics works.обзор …`. Inside the state a work is named by its name alone, because `parent` and `after` stay in one instance. `<address>` and `works.<name>` are two values and never one text with dots.

## What is refused

| Written | Code | Why |
|---|---|---|
| `robotics/arm`, `a..b`, `robotics.` | `invalid_address` | An address has names and dots, no slashes and no empty names |
| `ext:research` for a skill, `ext:Research.x` | `invalid_address` | The form is `ext:<extension>.<skill>` with names of an extension |
| `nowhere` | `unknown_instance`, with the `known` ones | No connected instance has the address |
| `robotics.nothing` | `unknown_skill`, with the `known` ones | The instance has no such skill |
| `:dds`, `a b`, `a:b:c`, `dds@0`, `dds@01`, `dds@1.0`, `dds@` | `invalid_note_reference` | Not of the form above |
| `robotics:nothing` | `unknown_note` | The instance is there, the note is not in its map |
| an edition above the current one, or one whose text is not kept | `edition_unavailable` when a link is made | Only the current edition can be pinned, or an older one that is still kept |

An address that exists may still be of no use at the moment: `broken_instance` says that the instance is [disabled](broken-instances.md), `skill_disabled` that its owner switched the skill off, `not_visible` that the instance you work in [may not use it](visibility.md).

<!-- run: fails -->
```sh
flowkit open robotics.arm
```
<!-- output -->
```
error:
  code: unknown_skill
  message: robotics has no skill 'arm'.
  details:
    address: robotics.arm
    known:
    - use-flowkit
    - frame
    - initialize
```

The folder is called `arm`, but the instance was connected as `manipulator`. For the message `robotics` is the instance and `arm` a skill that it does not have. `flowkit status` lists all addresses.
