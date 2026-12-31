# When does a folder become an instance of its own?

When it needs something of its own that a description cannot give: its own rules, its own works, its own settings or another method. Until then it is a folder of the instance around it, with one line in that instance's map saying what belongs there. Connecting it makes it an instance with its own map, state and rules, and nothing is inherited from the one around it.

## Where the line is

`robotics` is an instance. Its folder `arm` holds notes about a manipulator.

While the manipulator is only a subject, `arm` stays a folder:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
printf 'rules: Писать заметки по-русски.\n' >> robotics/instance.yaml
mkdir robotics/arm
printf '# Приводы\n' > robotics/arm/приводы.md
flowkit describe robotics arm --about "Манипулятор"
flowkit register robotics arm/приводы.md
```

The rules of `robotics` apply to these notes, they are found by a search in `robotics`, and a work about them is a work of `robotics`. A description is all the folder has: a folder cannot have rules, works or settings. (A folder, like a single file, can have a [change rule](change-rule.md).)

Now one thing has to hold here and not in the rest of `robotics`: the notes about the firmware are to be in English. A folder has no place for that rule, so connect it. A queue of works of its own, a setting or another extension for this folder would be the same reason. Many files, or a subject of its own, are none:

<!-- run -->
```sh
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
flowkit status
```

<!-- output -->
```
...
address: robotics.arm
path: robotics/arm
extension: core@1.0.0
...
transferred:
  from: robotics
  notes: 1
...
- address: robotics.arm
  path: robotics/arm
  extension: core@1.0.0
  description: 'Манипулятор: прошивка и расчёты'
...
```

The note moved from the map of `robotics` to the map of `robotics.arm` without the file moving. What it keeps on the way is in [notes that change their instance](../contracts/notes-changing-instance.md). The steps and what you see after each are in [nest an instance](../scenarios/nest-instance.md).

## What a nested instance does not get

The rule about the language was a rule of `robotics`. It does not hold in `robotics.arm`:

<!-- run -->
```sh
flowkit open robotics.arm
```

<!-- output -->
```
...
# robotics.arm
...
Lies inside: `robotics`. Their rules do not apply here.
...
```

The same is true of settings, of which other extensions are visible, of own note types, of switched-off skills and of change rules on the folders around it. A rule that has to hold everywhere belongs into `instructions` of [`flowkit.yaml`](../contracts/flowkit-yaml.md); one that both instances need is written into both.

The separation goes the other way too:

- `robotics` no longer sees the files of `robotics.arm`. Registering one of them there is refused:

<!-- run: fails -->
```sh
flowkit register robotics arm/приводы.md
```

<!-- output -->
```
error:
  code: ignored_path
  message: arm/приводы.md belongs to the instance robotics.arm.
...
```

- A work of one instance cannot have a parent or a prerequisite in the other.
- [Following](binding.md) `robotics` does not tell of changes in `robotics.arm`.

What does cross the border: a link may lead from a note of one to a note of the other, and a search can take in the instances below (`--tree robotics`).

## The address

The address of an instance is made of the names of the connected folders around it and its own name: `robotics.arm`. A folder in between that is not connected adds nothing. An instance whose folder is the root of the project, here `wiki`, does not appear in the addresses of the others. A name is the folder name unless you choose one with `--name`.

So connecting or disconnecting a folder in the middle changes the addresses of the instances below it. FlowKit reports which ones and which stored references still use the old address; see [changed addresses](../contracts/changed-addresses.md). The exact rules of names are in [addresses](../contracts/addresses.md).

Going back is possible: [disconnect](../scenarios/disconnect-instance.md) the instance, and with `--merge-into-parent` its notes return to the map around it.
