# How do I take an instance out of a project without losing its data?

Run `flowkit disconnect <address>`, or ask an agent to. It removes the instance from `flowkit.yaml` and deletes no file: the folder keeps its notes, map, state, archive and rules, and connecting it again brings everything back. A program of the instance that systemd keeps running is not stopped; the answer then has the command for you. When it lies inside another instance and you want the outer one to keep its notes, add `--merge-into-parent`.

You are the owner. Your wiki has the instance `robotics` and inside it `robotics.arm`, with a note on latency, a work and a link from the outer instance to that note. You no longer want the arm to be kept apart.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
mkdir -p robotics/arm/расчёты
printf '# Задержка\n\nЗадержка контура не больше 5 мс.\n' > robotics/arm/расчёты/latency.md
flowkit describe robotics.arm расчёты --about "Расчёты манипулятора"
flowkit register robotics.arm расчёты/latency.md
printf '# Выбор шины\n' > robotics/bus.md
flowkit register robotics bus.md
flowkit link robotics bus based_on robotics.arm:latency
flowkit set robotics.arm works.tune title="Настроить контур"
-->

## Disconnect

<!-- run -->
```sh
cd ~/wiki
flowkit disconnect robotics.arm
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
connected: false
notes_left:
  count: 1
  now_unregistered_in: robotics
  hint: The notes keep their entries only in map.yaml of the folder. Connect it again to use them, or connect and then disconnect with merge_into_parent.
```

The folder is as it was:

<!-- run -->
```sh
find robotics/arm -type f | sort
```

<!-- output -->
```
robotics/arm/instance.yaml
robotics/arm/map.yaml
robotics/arm/state/works.yaml
robotics/arm/расчёты/latency.md
```

What changes is what the project sees. `robotics` now has the file `arm/расчёты/latency.md` in its folder without a map entry, so it is not a note there, and search does not find it. A link that pointed into the disconnected instance leads nowhere:

<!-- run -->
```sh
flowkit problems --all
```

<!-- output -->
```
instances:
- instance: robotics
  other_unregistered: 1
  lost_addresses:
  - address: robotics.arm
    links: 1
  dangling_links:
  - note: bus
    relation: based_on
    target: robotics.arm:latency
    reason: unknown_instance
```

Its works and other state cannot be read with commands until it is connected again; they wait in the folder `state/`. When nothing else in the project uses its extension, the answer says `extension_removed` and `flowkit.yaml` no longer names that extension. The extension stays installed on your machine.

## A program that keeps running

`disconnect` does not stop a program of the instance that you handed to systemd with [`service-enable`](keep-program-running.md). The service stays enabled: a running program goes on, and each later start fails with `unknown_instance`. An agent cannot end it, so the answer of `disconnect` lists such programs under `services_left`, each with a command that you run in your terminal, here for the program `board` of an instance that lay in `robotics/reading`:

```sh
flowkit service-disable robotics/reading board
```

The command names the folder, and the address that the instance had works as well. `changed: true` tells that the service was removed. [What happens when a program is handed to the service manager?](../contracts/services.md#taking-it-back) has the rest.

## Connect it again

<!-- run -->
```sh
flowkit connect core robotics/arm
flowkit state robotics.arm works.tune
flowkit problems --all
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
extension: core@1.0.0
reconnected: true
initialize: robotics.arm.initialize
instance: robotics.arm
state:
  works.tune:
    title: Настроить контур
    status: open
    updated: '<date>'
instances: []
```

`reconnected: true` means that the existing `instance.yaml` was taken as it is: description, local rules and settings included. The goal of getting the instance back is reached when `problems` no longer names its address. To get the same address, connect the same folder; a name once given with `--name` was kept in `flowkit.yaml` and left with the entry, so give it again. If the address changed, `flowkit relink <old> <new>` corrects the references.

## Give the notes to the outer instance

<!-- run -->
```sh
flowkit disconnect robotics.arm --merge-into-parent
flowkit links robotics bus
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
connected: false
transferred:
  to: robotics
  notes: 1
  references: 1
instance: robotics
note: bus
outgoing:
- relation: based_on
  note: latency
  type: note
  path: robotics/arm/расчёты/latency.md
incoming: []
```

The note now has its entry in the map of `robotics`, with the path `arm/расчёты/latency.md`, the same id, editions and links, and the link from `bus` was rewritten from `robotics.arm:latency` to `latency`. Folder descriptions below `arm` move along. No file is moved on disk.

Only notes move. Works, other state, local rules and settings of the disconnected instance stay in its folder, unused. Close or recreate the works that must go on in the outer instance.

The way back is the same `connect`:

<!-- run -->
```sh
flowkit connect core robotics/arm
```

<!-- output -->
```
...
reconnected: true
initialize: robotics.arm.initialize
transferred:
  from: robotics
  notes: 1
  references: 1
```

## When there is no outer instance

`--merge-into-parent` needs a working instance around the folder:

<!-- run: fails -->
```sh
flowkit disconnect robotics --merge-into-parent
```

<!-- output -->
```
error:
  code: invalid_request
  message: No working instance encloses robotics, so there is none to merge its notes into.
  details:
    address: robotics
```

Nothing was changed. Leave the option out. The notes then stay in the map of the folder and are used again when you connect it.

Disconnecting an outer instance has one more effect: the instances inside it stay connected, and their addresses get shorter.

<!-- run -->
```sh
flowkit disconnect robotics
```

<!-- output -->
```
address: robotics
path: robotics
connected: false
addresses_changed:
  robotics.arm: arm
stale_references:
  robotics.arm: 0
```

`stale_references` counts the references of the remaining instances that still name the old address; correct them with `flowkit relink`. [When an address changes](../contracts/changed-addresses.md) tells how. A program that systemd keeps running for an instance with a new address needs `flowkit service-enable` once more, because the service names the old one.

To delete the data, delete the folder yourself after disconnecting it. Arguments: [`disconnect`](../reference/commands/extensions.md#disconnect).
