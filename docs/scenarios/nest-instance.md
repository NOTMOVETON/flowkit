# How do I turn a folder with notes into an instance of its own?

Run `flowkit connect core <folder>`, or ask an agent to. The notes of that folder move from the map of the outer instance into a new map in the folder, with their ids, editions and links, and links from outside are rewritten to the new address. No file moves on disk. Do it when the folder needs its own local rules, state or method; a folder that only needs a description stays a folder.

You are the owner. Your instance `robotics` has registered notes in `robotics/arm`, one note outside that links to one of them, and a work. The arm has grown into a subject of its own.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/arm
printf '# Бюджет задержки\n\nЗадержка 5 мс.\n' > robotics/arm/latency.md
printf '# Прошивка\n' > robotics/arm/firmware.md
printf '# Обзор DDS\n' > robotics/dds.md
flowkit register robotics dds.md arm
flowkit describe robotics arm --about "Всё про манипулятор"
flowkit link robotics dds based_on latency
flowkit set robotics works.motor title="Подобрать мотор"
-->

## Before

<!-- run -->
```sh
cd ~/wiki
cat robotics/map.yaml
```

<!-- output -->
```
format: 1
folders:
  arm:
    about: Всё про манипулятор
files:
  arm/firmware.md:
    id: firmware
    type: note
    edition: 1
    digest: sha256:<digest>
  arm/latency.md:
    id: latency
    type: note
    edition: 1
    digest: sha256:<digest>
  dds.md:
    id: dds
    type: note
    links:
      based_on:
      - latency
    edition: 1
    digest: sha256:<digest>
```

## Connect the folder

<!-- run -->
```sh
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
extension: core@1.0.0
reconnected: false
initialize: robotics.arm.initialize
transferred:
  from: robotics
  notes: 2
  references: 1
notices:
- code: existing_content
  message: The folder already had files. Nothing was moved; describe its folders and notes in the map.
```

`transferred` says that two notes changed their map and one reference was rewritten. The notice is about files: they are where they were.

## Check the result

<!-- run -->
```sh
cat robotics/map.yaml robotics/arm/map.yaml
```

<!-- output -->
```
format: 1
folders:
  arm:
    about: Всё про манипулятор
files:
  dds.md:
    id: dds
    type: note
    links:
      based_on:
      - robotics.arm:latency
    edition: 1
    digest: sha256:<digest>
format: 1
folders: {}
files:
  firmware.md:
    id: firmware
    type: note
    edition: 1
    digest: sha256:<digest>
  latency.md:
    id: latency
    type: note
    edition: 1
    digest: sha256:<digest>
```

The goal is reached: the new map has the notes with paths inside the folder, and the outer map links to `robotics.arm:latency`. The description of the folder `arm` itself stays with `robotics`, which still shows that folder; descriptions of folders below `arm` move with the notes. The new instance has its own empty state, no local rules, and takes none of the rules of `robotics`: rules are not inherited. The work of `robotics` stays where it was, even if it is about the arm. [What a nested instance shares with the one around it](../concepts/nested-instance.md).

The address is made of the names of the instances around the folder. An instance in the root folder of the project does not appear in it, and `--name` gives another last part than the name of the folder.

If an id is taken already in the new map, or editions of the note's id exist there, the note gets another id and the answer lists it under `renamed`. If the move cannot be done, the instance is connected all the same and `transfer_problem` says why; the notes then keep their entries in the outer map.

## When you move the folder

An instance is found by its path in `flowkit.yaml`. Move the folder with `mv` or a file manager, and FlowKit switches off that instance and says where it may be now:

<!-- run -->
```sh
mkdir hardware && mv robotics/arm hardware/arm
flowkit status
```

<!-- output -->
```
...
broken:
- address: robotics.arm
  path: robotics/arm
  extension: null
  reason:
    code: missing_file
    message: 'robotics/arm has no instance.yaml: the folder was deleted or moved. Restore it, or disconnect the instance. It may be hardware/arm now, which has the same name; then run: flowkit disconnect robotics.arm && flowkit connect core hardware/arm'
...
```

The folder took its notes, map, state and rules with it. What this machine remembers about the instance, such as the sessions that [follow it](../contracts/bindings.md), its notices and the edits from outside that were noticed there, comes along when you connect the folder at its new place. Run the command of the message:

<!-- run -->
```sh
flowkit disconnect robotics.arm && flowkit connect core hardware/arm
flowkit problems --all
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
connected: false
address: arm
path: hardware/arm
extension: core@1.0.0
reconnected: true
initialize: arm.initialize
addresses_changed:
  robotics.arm: arm
stale_references:
  robotics.arm: 1
instances:
- instance: robotics
  lost_addresses:
  - address: robotics.arm
    links: 1
    relink: relink robotics.arm arm
  dangling_links:
  - note: dds
    relation: based_on
    target: robotics.arm:latency
    reason: unknown_instance
...
```

The folder is no longer inside `robotics`, so its address is now `arm`. `addresses_changed` tells that FlowKit [recognized the moved folder](../contracts/connecting.md#connecting-a-folder-that-was-moved) by its notes. It does not rewrite references by itself. `problems` names them under `lost_addresses` with the command:

<!-- run -->
```sh
flowkit relink robotics.arm arm
```

<!-- output -->
```
from: robotics.arm
to: arm
references: 1
changed:
- instance: robotics
  kind: links
  file: /home/you/wiki/robotics/map.yaml
  references: 1
```

The new place is a guess: FlowKit looks for a folder with an `instance.yaml` that is not connected. Check that it is the right one before you run the command, above all when you deleted the folder and did not move it. If several could be the missing one, the message names them; if none is found, it offers to restore the folder or to disconnect the instance.

The address may also stay the same after a move, for example with `--name` or when a folder in the root of the project goes into a plain folder. Then there is nothing to relink. [What a new address changes](../contracts/changed-addresses.md).

## When an instance appears around it

An address also changes when the instance gets another name, or when an instance around it is connected or disconnected:

<!-- run -->
```sh
flowkit connect core hardware
```

<!-- output -->
```
address: hardware
path: hardware
extension: core@1.0.0
reconnected: false
initialize: hardware.initialize
addresses_changed:
  arm: hardware.arm
stale_references:
  arm: 1
```

`stale_references` counts the references that still name the old address. Correct them the same way:

<!-- run -->
```sh
flowkit relink arm hardware.arm
flowkit links robotics dds
```

<!-- output -->
```
...
instance: robotics
note: dds
outgoing:
- relation: based_on
  note: hardware.arm:latency
  type: note
  path: hardware/arm/latency.md
incoming: []
```

`relink` works only for an address that no instance has any more; otherwise it refuses with `invalid_request` and changes nothing. What it corrects, and what it cannot reach, such as an address written in the text of a note: [when an address changes](../contracts/changed-addresses.md).

To fold the folder back into the outer instance, [disconnect it with `--merge-into-parent`](disconnect-instance.md). Arguments: [`connect`](../reference/commands/extensions.md#connect), [`relink`](../reference/commands/notes.md#relink).
