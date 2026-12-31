# Which other extensions and notes can an instance use?

By default all of the project. The field `extensions` in `instance.yaml` narrows this: it names the extensions that the instance sees. What it does not see it cannot read, link, search or call. The rule goes by extension, not by instance, it works in one direction, and it limits what an instance uses, not what a person or an agent may open.

## The setting

| Value of `extensions` | The instance sees |
|---|---|
| `all`, or no field | every extension |
| `none` | only its own extension and Core |
| `{only: [reading-list, wiki]}` | its own extension, Core and those named |
| `{except: [reading-list]}` | all but those named |

Its own extension and Core are always visible, also if `except` names them. So all instances of Core in a project see each other. Any other value disables the instance with `invalid_instance`. An extension that is named but not used in the project is no error.

In this example `arm` holds notes about the arm of a robot, and its owner does not want the reading list to appear there:

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect core arm >/dev/null
flowkit connect reading-list reading >/dev/null
echo "# Привод и DDS" > arm/drive.md
echo "# DDS" > reading/dds.md
flowkit register arm . >/dev/null
flowkit register reading . >/dev/null
-->
<!-- file: arm/instance.yaml -->
```yaml
format: 1
extension: core
extensions: {except: [reading-list]}
```

`flowkit rules` shows the rule and what it comes to. `visible` lists what is left, without Core, of the extensions that the project declares or that are installed for the user. So this list depends on the machine:

<!-- run -->
```sh
flowkit rules arm
```

<!-- output -->
```
...
extensions:
  rule:
    except:
    - reading-list
  from: instance.yaml
  visible: []
...
```

## Notes of other instances

A command that acts for an instance refuses a note of an instance that it does not see:

<!-- run: fails -->
```sh
flowkit read arm reading:dds
```

<!-- output -->
```
error:
  code: not_visible
  message: The extension reading-list of reading is not visible from arm.
  details:
    address: reading
    extension: reading-list
    acting: arm
```

`acting` is the instance whose rule counts: the first argument of `read`, `link` and `links`. The commands behave as follows.

| Command | With a note of an instance that is not visible |
|---|---|
| `read`, `link` | `not_visible`; no link is recorded |
| `links` for such a note | `not_visible` |
| `links` for an own note | the link is listed with `problem: not_visible` instead of type and path |
| `problems` | the link is listed under `dangling_links` with the reason `not_visible` |
| `search` with this instance in `--in` | `not_visible` |
| `search` with `--project` or `--tree` | the instance is left out without an error; `searched` names those that were looked at |
| `search`, links beside a hit | links to it are not shown and not counted |

<!-- run -->
```sh
flowkit search arm DDS --project
```

<!-- output -->
```
instance: arm
searched:
- arm
results:
- ref: drive
...
```

A link that was recorded before the rule changed stays in the map. It is shown as a problem until it is removed or the extension is visible again.

An ordinary Markdown link in the prose to such a note is no error. It is only not proposed for recording.

## Skills and operations of other extensions

An instance uses other methods in three ways. Each of them follows the same rule.

| Way | If the extension is not visible |
|---|---|
| one call without an instance: `open`, `brief`, `call` or `assignments.create` with `ext:<extension>.<skill>` or another address and `--from <instance>` | `not_visible` |
| a route of a skill, from the extension or attached with [`use`](local-rules.md) | the skill opens, and the route stands there as not available; opening the route itself answers `not_visible` |
| the list "Other extensions" in the entry of the instance | the extension does not appear |

<!-- run: fails -->
```sh
flowkit open ext:reading-list.read --from arm
```

<!-- output -->
```
error:
  code: not_visible
  message: 'ext:reading-list.read cannot be used from arm: its instance file does not make reading-list visible.'
  details:
    address: ext:reading-list.read
    caller: arm
    extension: reading-list
```

The same call without `--from` is about no instance, so no rule applies to it, and it succeeds.

### What an extension without an instance can do

`ext:<extension>.<skill>` opens a skill of an installed extension that has no folder for this call:

- It uses the version that the project declares, otherwise the newest one installed.
- Its settings have their defaults, and there are no local rules.
- It has no map, no state and no secrets. A call cannot carry a work: `--work` is refused with `invalid_request`.
- Values about the caller, such as its folder, are there only with `--from`.

`--from` is therefore worth giving whenever the call is about an instance: it fills these values, and the visibility of the instance is respected. [How do I use an extension without connecting it?](../scenarios/use-method-once.md) has examples.

## One direction

The rule belongs to the instance that has it. `arm` does not see `reading`, but `reading` still sees `arm`:

<!-- run -->
```sh
flowkit link reading dds about arm:drive
flowkit links arm drive
```

<!-- output -->
```
instance: reading
note: dds
path: dds.md
added:
- arm:drive
links:
  about:
  - arm:drive
instance: arm
note: drive
outgoing: []
incoming:
- relation: about
  note: reading:dds
  problem: not_visible
```

The incoming link is listed, because it leads to an own note. Only its other end stays closed. If neither side should use the other, both need the setting.

## What visibility does not do

- **It protects nothing.** It keeps the work of an instance free from foreign methods and notes. An agent can still open the other instance by its address, search the whole project without naming an instance, or read the files. For texts that an agent must not get, use another project without approval or the permissions of the agent environment.
- **It does not go by instance.** Two instances of the same extension are both visible or both hidden.
- **It ends at the project.** Notes of another project cannot be read or linked at all, whatever the setting says; see [What is a project, and what does its border decide?](../concepts/project.md)
- **It installs nothing.** A visible extension that is not installed answers `extension_not_installed`, and an address without an instance `unknown_instance`.

## Changing it

The setting is a local rule, so an agent asks the owner before it changes it. The new value counts from the next command on; nothing in maps or state is rewritten. `flowkit rules <address> --check` finds a wrong value, and it names every attached route that leads to a hidden extension; such a route makes the file `valid: false`, although the instance itself keeps working. A list with `only` is safer than one with `except` if new extensions should stay out by themselves.
