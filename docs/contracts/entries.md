# What does an agent get when it opens the project or an instance?

`flowkit open` gives the project entry: how to work with FlowKit, what the project is, its instances, the active works and what needs attention. `flowkit open <instance>` gives the instance entry: what the instance is for, its rules, folders, skills and works, and the same kind of attention for this instance alone. Both are texts for reading, made of sections in a fixed order. An entry names things and the commands that show them; it holds no text of a note, no instructions of a skill and no closed work.

The condition is an [approved project](approvals.md) and a valid [session key](session-keys.md). Then the section that was asked for is always given, even if the session has had it before. What only precedes it, such as the project part in front of an instance, is given once for each session; [How does FlowKit avoid telling a session the same twice](delivery.md) has the rule.

## The project entry

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core . --name wiki --description "Общие заметки"
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
printf 'instructions: Пиши заметки по-русски.\n' >> flowkit.yaml
printf 'rules: У каждого числа указывай единицу измерения.\n' >> robotics/instance.yaml
printf '# Датчик тока\n\nПоказания запаздывают на 5 мс.\n' > robotics/sensor.md
printf '# Расчёт тока\n\nСм. заметку о датчике.\n' > robotics/calc.md
flowkit register robotics sensor.md calc.md
flowkit link robotics calc based_on sensor
flowkit set robotics works.arm title="Собрать руку" status=active now="Выбираю редуктор"
flowkit set robotics works.arm-sensor title="Проверить датчик" parent=arm urgent=true
printf '# Датчик тока\n\nПоказания запаздывают на 7 мс.\n' > robotics/sensor.md
flowkit register robotics sensor.md
printf '# Датчик тока\n\nПоказания запаздывают на 9 мс.\n' > robotics/sensor.md
printf '# Редуктор\n' > robotics/gear.md
-->

The project here has three instances, one active work, a note that was edited by hand and a file that nobody has registered.

<!-- run -->
```sh
flowkit open --session first
```

<!-- output -->
```
# Working with FlowKit
...
## What you decide
...
# Project

Root: `/home/you/wiki`

Личная вики

## Project instructions

Пиши заметки по-русски.

## Instances

- `wiki` — core@1.0.0 — Общие заметки
- `robotics` — core@1.0.0 — Робототехника
- `robotics.reading` — reading-list@1.0.0 — Keep a queue of things to read and turn each into a short summary

## Active works

- `robotics` · `arm` — Собрать руку — now: Выбираю редуктор — also open in another session

## Files that need attention

`check <instance>` names them. Register your own edits and new files; ask the owner about changes from outside and missing files.

- `robotics` — 1 changed outside this session, 1 new

## Notices

Notes changed that notes of these instances rely on; `notices <instance>` lists them.

- `robotics` — 1
```

The sections stand in this order. The second column is the name of a section in the field `delivered` of the result. A section with nothing to say is left out, with its heading.

| Section | Name in `delivered` | What it says |
|---|---|---|
| Working with FlowKit, What you decide, What you answer | `context:core:0`, `context:core:1` | The `entry` of the bundled Core. It names commands as in a shell; that they also exist as tools is said by the [wrapper](../architecture/wrappers.md) that offers the tools |
| Project | `context:description` | The absolute root and the `description` of [`flowkit.yaml`](flowkit-yaml.md) |
| Project instructions | `context:instructions` | The `instructions` of `flowkit.yaml`, complete |
| Instances | `context:instances` | One line for each instance in the order of `flowkit.yaml`: address, extension and version, description. `(working folder)` marks an extension used [from its folder](../concepts/working-mode.md). Broken instances follow, with `disabled:` and the reason. Without any instance the section says `None yet.` |
| Active works | `state:active` | Works with the status `active` in all instances: address, name, `urgent` if set, title, `now`. Urgent ones come first |
| Git needs a setup | `git:driver` | `.gitattributes` asks for the merge driver of FlowKit and git on this machine does not know it, as after a clone. It names [`setup-git`](merging.md) |
| Files that need attention | `storage:files` | For each instance the number of files that are changed outside this session, changed, missing and new, each only if it is not zero |
| Changes with a rule | `storage:hooks` | One line for each edited file whose [change rule](change-rules.md) gave something |
| Notices | `notices:counts` | For each instance the number of pending [notices](dependents.md) about notes that its notes rely on |

`also open in another session` behind a work means that another session has touched it within the last 12 hours. It is a hint, not a lock; [the rules of works](works.md) say more.

An open work that is not active is not in the project entry: `arm-sensor` above is missing there. It stands in the entry of its instance.

## The instance entry

<!-- run -->
```sh
flowkit open robotics --session first
```

<!-- output -->
```
# robotics

Extension: core@1.0.0
Folder: `/home/you/wiki/robotics`
Contains: `robotics.reading`. The rules of this instance do not apply there.

Робототехника

## Rules of `robotics`

У каждого числа указывай единицу измерения.

## Skills

- `robotics.use-flowkit` — The manual of FlowKit by task: find, keep notes, works, other methods, assignments, settings, repairs
- `robotics.frame` — Turn a short request into a full brief without starting the job
- `robotics.initialize` — Get to know a newly connected instance and describe what its folder already holds

## Other extensions

Open `ext:<extension>.<skill>` for a single call without an instance, with from `robotics` when it is about this one.

- `ext:reading-list` — Keep a queue of things to read and turn each into a short summary — skills: frame, read, initialize

## Works

In the order of the queue; `state robotics works.<name>` shows one completely.

- `arm` [active] — Собрать руку — now: Выбираю редуктор — also open in another session
  - `arm-sensor` [open, urgent] — Проверить датчик — also open in another session

## Files that need attention

`check <instance>` names them. Register your own edits and new files; ask the owner about changes from outside and missing files.

- `robotics` — 1 changed outside this session, 1 new

## Notices

These notes got new texts. Check whether the notes that rely on them are still right, then run `notices robotics --ack`.

- `sensor` changed, edition 1 → 2; `calc` relies on it
```

Every name in `delivered` begins with the address of the instance, for example `robotics:context:skills`.

| Section | Name behind the address | What it says |
|---|---|---|
| The address as heading | `context:description` | Extension and version, the absolute folder, the instances it lies inside and those it contains, its description |
| The texts of the extension | `context:entry:0`, `:1`, … | The [`entry`](extension-yaml.md) of the extension, one section for each part. An entry that shows state gets the state as it is now. An instance of Core has none here, because every project entry begins with it |
| Rules | `context:rules` | The `rules` of [`instance.yaml`](instance-yaml.md), complete |
| What it works on | `context:facts` | The folders of code and documentation and the rules file under `project` in `instance.yaml`. A fact that cannot be used stands here as `Not available:` with the reason |
| Repository rules | `context:repository` | The text of the file `project.rules`, unless the session works inside `project.code` (below) |
| Folders | `context:folders` | The folders that the map describes, with their descriptions |
| Skills | `context:skills` | Address and description of every skill that is not switched off |
| Other extensions | `context:extensions` | Extensions that can be called once from here with [`ext:`](../scenarios/use-method-once.md): those the project declares and those installed for the user, if they are [visible](visibility.md) from this instance. So this list depends on the machine |
| Works | `state:works`, by the name of the part | All living works in the order of the queue, children below their parent, with status, `urgent`, title, `now` and `after` |
| Files that need attention | `storage:files` | As in the project entry, for this instance |
| Changes with a rule | `storage:hooks` | As in the project entry, but with the whole difference, hint or result |
| Notices | `notices:list` | The pending notices themselves |
| Programs | `programs:list` | The names of [programs](programs.md) of the extension, which only a person starts |
| Following | `following:how` | How to hear of what happens here, under the conditions [below](#when-the-entry-proposes-to-follow) |

Before this entry the session gets, as far as it does not have them yet, the texts of Core, the project with its root and description, the project instructions and `git:driver`. It does not get the list of instances, the active works or the attention of the whole project; `flowkit open` gives these.

### When the entry proposes to follow

The last line of an instance entry may be this one:

> Nobody tells you what happens here meanwhile. `follow robotics` changes that; run it when the person wants you to work with this instance.

It stands there if something may happen in the instance while the agent does other things. One of these is enough:

- its extension has [programs](programs.md);
- a folder described in its map has a [change rule](change-rules.md);
- a registered note has a change rule, of its own, from its folder or from its type. A type with a rule that no note has yet does not count.

The line stays away once the session [follows](bindings.md) the instance. A binding to one work or one note there does not remove it. If the map cannot be read, only programs count.

### Rules do not descend

 `robotics.reading` lies inside `robotics`, and its entry says so. The rule about units of measurement is not in it:

<!-- run -->
```sh
flowkit open robotics.reading --session first
```

<!-- output -->
```
# robotics.reading

Extension: reading-list@1.0.0
Folder: `/home/you/wiki/robotics/reading`
Lies inside: `robotics`. Their rules do not apply here.

Keep a queue of things to read and turn each into a short summary

# Reading list
...
## Folders

- `sources` — Texts that were read, one note for each
- `summaries` — Summaries, one for each source and question
...
```

The instructions in `flowkit.yaml` do apply to all instances. This is the difference: the project part is given before every instance, the entry of an outer instance never.

## Repository rules are not read twice

An agent environment often reads the `AGENTS.md` or `CLAUDE.md` of the folder it works in by itself. Therefore `open` takes `--cwd <absolute folder>`, the working folder of the session. If it is `project.code` or lies inside it, the section `context:repository` is left out; the path of the file still stands under "What it works on". Symbolic links in the path are resolved first. Without `--cwd`, or with a folder outside the code, the text is given. The plugins pass `cwd` themselves. A relative path is refused with `invalid_path`.

## Opening an entry checks the files

The sections about files are not read from a stored status. An entry runs [the check](change-detection.md) of the instance that is entered, the project entry that of all instances. So opening has effects:

- Files that were moved are followed in the map: the path is corrected and the id stays.
- A change rule of an edited file is carried out. An operation runs once for one text; its result is kept until an answer that shows it was [confirmed](delivery.md#things-that-are-told-only-once).
- The first check of an instance in a session decides [which edits count as made outside this session](change-detection.md#whose-edit-it-is).

A changed file is not registered by this, and nothing is accepted or reverted. An instance whose files cannot be checked gets the line `cannot be checked:` with the reason, and the others are checked all the same.

## What is shortened

An entry stays small because lists are cut, never a text of rules or instructions.

| What | Limit | What stands for the rest |
|---|---|---|
| A description, title or `now` in a list | 200 characters, on one line | `…` at the end |
| The reason why an instance is disabled | 800 characters | `…` |
| Works, in either entry | 20 | `N more`; `flowkit state <instance>` shows them |
| Notices in the instance entry | 10 | `N more`; `flowkit notices <instance>` lists all |
| Changes with a rule | 10, and besides these every result of an operation | `N more`; `flowkit check <instance>` shows all |

The number of instances, folders, skills and other extensions is not limited, and neither is the length of `instructions` and `rules`. An ordinary project entry is meant to stay below 6,000 characters; the tests hold a small example project to that, but nothing cuts a larger one. A caller with a limit of its own uses [`--budget` or `--limit-bytes`](answer-size.md).

## The result

`open` returns the text and the names of the sections:

| Field | Value |
|---|---|
| `text` | The entry. Without `--json` the command line prints only this, and an MCP tool returns only this |
| `delivered` | The names of the sections in the text, in order |
| `omitted` | The names of sections that a budget left out; empty without a budget |
| `token` | Confirms the delivery, see [the contract about it](delivery.md). The command line and the MCP server use it themselves and do not show it |

<!-- run -->
```sh
flowkit open robotics.reading --session first --json | grep -o '"delivered".*'
```

<!-- output -->
```
"delivered": ["robotics.reading:context:description", "robotics.reading:context:entry:0", "robotics.reading:context:folders", "robotics.reading:context:skills", "robotics.reading:programs:list", "robotics.reading:following:how"], "omitted": []}
```

## Refusals

A refused `open` gives no part of the entry, and nothing counts as told to the session. What the check of the files had already done by then, such as following a moved file, stays done.

| Code | When | What to do |
|---|---|---|
| `project_not_found` | The current folder lies in no project | Go to the project or give `--root` |
| `project_not_approved` | Nobody has approved the project on this machine. No text of it is given, not even its description | A person runs `flowkit allow` |
| `invalid_session` | The key is malformed | Give a key of 1 to 256 visible characters without spaces |
| `unknown_instance` | No instance has the address; `known` lists the addresses | Take one of them |
| `unknown_skill` | The beginning of the address is an instance and the rest is no skill of it; `known` lists the skills | Correct the address |
| `broken_instance` | The instance cannot be loaded; `reason` has the code and the message | [Repair it](broken-instances.md) |
| `invalid_request` | `--inputs`, `--from` or `--work` without the address of a skill | Name the skill |
| `invalid_path` | `--cwd` is not an absolute folder | Correct it or leave it out |

A broken instance closes only itself:

<!-- run: fails -->
```sh
printf 'format: 9\n' > robotics/reading/instance.yaml
flowkit open --session first | grep 'reading'
flowkit open robotics.reading --session first
```

<!-- output -->
```
- `robotics.reading` — unknown extension — disabled: robotics/reading/instance.yaml must declare format: 1.
error:
  code: broken_instance
  message: 'robotics.reading is disabled: robotics/reading/instance.yaml must declare format: 1.'
  details:
    address: robotics.reading
    reason:
      code: invalid_instance
      message: 'robotics/reading/instance.yaml must declare format: 1.'
      details:
        field: format
```

Smaller damage does not refuse the entry. A map that cannot be read gives `The map cannot be read:` under "Folders", a damaged state file gives `Not available:` in place of the works, an extension that cannot be loaded gives `not available:` in its line. Everything else in the entry is as usual.

## How to detect a violation

The guarantee is broken if a section is missing that has something to say and is not named in `omitted`; if the entry of an inner instance holds rules of an outer one; if an unapproved project gives any of its own texts; or if a broken instance keeps the project entry from being given. Compare with `--full`, which gives every section that exists now: what is missing there does not exist.
