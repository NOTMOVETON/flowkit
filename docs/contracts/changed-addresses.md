# What happens to references when the address of an instance changes?

Nothing by itself. Links, materials of works and attached routes keep the old address and lead nowhere until somebody runs `flowkit relink <old> <new>`, which rewrites all of them in the whole project in one step. The commands that change addresses, `connect` and `disconnect`, name every change and count the references concerned; `flowkit problems` finds them later and gives the command. References *inside* the instance are written without an address and are never affected.

An address is made of the names of the connected instances around a folder, see [How are instances and notes named](addresses.md). It therefore changes when

- an instance is connected or disconnected in a folder around it (`robotics.arm` becomes `arm` and back);
- the instance or one around it gets another `name` in `flowkit.yaml`;
- its folder is moved and connected at the new place.

An instance in the root folder of the project does not appear in the addresses of others, so connecting it changes none.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
flowkit connect core reading --description "Чтение"
echo "Мотор держит 2 А." > robotics/arm/мотор.md
echo "Редуктор 1:50." > robotics/arm/редуктор.md
echo "Что купить для стенда." > reading/план.md
flowkit register robotics.arm .
flowkit register reading .
flowkit link reading план about robotics.arm:мотор@1 robotics.arm:редуктор
flowkit set reading works.стенд title="Собрать стенд" materials+=robotics.arm:мотор
flowkit disconnect robotics
```

<!-- output -->
```
connected: false
addresses_changed:
  robotics.arm: arm
stale_references:
  robotics.arm: 3
```

| Field | Value |
|---|---|
| `addresses_changed` | `{old: new}` for every other instance whose folder is connected before and after the command and has another address now, and for an instance that `connect` recognizes at a new place. Absent when there is none |
| `stale_references` | `{old: count}`: links, materials and lost routes that still use the old address. A count of 0 means that there is nothing to correct, unless `not_checked` names something |
| `not_checked` | `[{instance, problem: {code, message}}]`: damaged files and broken instances whose references could not be counted. Absent when there are none |

No reference was rewritten, on purpose: whoever connects the folder again makes the old addresses right once more. `connect core robotics` at this point would answer with `{arm: robotics.arm}`, and the three references would work without any correction.

Until then a reference with the old address fails with `unknown_instance`. `problems` groups them:

<!-- run -->
```sh
flowkit problems reading
```

<!-- output -->
```
  lost_addresses:
  - address: robotics.arm
    links: 2
    materials: 1
    relink: relink robotics.arm arm
```

After a rename in `flowkit.yaml` no command has reported the change of the address, so this is the only place where it shows. When an instance was disconnected at one place and connected at another, `connect` reports it only if it [recognizes the move](connecting.md#connecting-a-folder-that-was-moved). When `relink` is given and when it is left out is in [What does flowkit problems report](problems.md).

## What `relink` rewrites

<!-- run -->
```sh
flowkit relink robotics.arm arm
```

<!-- output -->
```
from: robotics.arm
to: arm
references: 3
changed:
- instance: reading
  kind: links
  file: /home/you/wiki/reading/map.yaml
  references: 2
- instance: reading
  kind: works
  file: /home/you/wiki/reading/state/works.yaml
  references: 1
copies_moved: 2
```

| What | Where | `kind` |
|---|---|---|
| Links to notes of the instance | `map.yaml` of every connected instance, also of broken ones whose map can be read | `links` |
| Materials of live works | The state of every working instance, also of parts that are switched off | The name of the part, such as `works` |
| Materials of closed works | The archive of every connected instance, also of broken ones | `closed works` |
| Routes that an instance attached with `skills.<skill>.use` | `instance.yaml` of every working instance | `routes` |

- The number of an edition stays: `robotics.arm:мотор@1` is `arm:мотор@1` now, and its kept text is the same file.
- A reference that stands in the instance itself with its old address becomes a local one. Two references that are the same after the correction become one.
- A route is rewritten only if it leads nowhere now. One that leads to a skill as it is stays, even if its beginning looks like the old address. Comments and order in `instance.yaml` are kept.
- The copies of the registered texts on this machine go to the new address (`copies_moved`), and pending [notices](dependents.md) name it. Marks of edits from outside and bindings of sessions belong to the folder of the instance and need no correction; what happens to them when the folder itself is moved is told in [connecting](connecting.md#connecting-a-folder-that-was-moved). Before `relink` the copies lie under the old address, so `revert` in the instance fails with `no_shadow` for a note that has been edited since; for an unchanged note the next check makes a new copy.
- Addresses in prose, in briefs, in rules written as text and in commands of your scripts are not touched. A path in a text link does not contain an address and stays right, because no file moved.

Everything is prepared before the first file is written, under the lock of the project. If a write fails, for example because the disk is full, the files that were written get their old content back, and the call fails with `file_error`.

| Field | Value |
|---|---|
| `from`, `to`, `references` | The two addresses, and how many references were corrected |
| `changed` | `{instance, kind, file, references}` for each file that was written |
| `unresolved` | `{reference, reason}`: references with the new address that still name no note or no kept edition, for example because the note was forgotten |
| `copies_moved` | The number of copies that changed their place; absent when none did |
| `not_checked` | Broken instances, `{instance, problem: {code, message}}` each. Their live state and their routes could not be read; repair them, then run the same `relink` again |

Running the same command again is safe: it finds nothing and answers `references: 0`. `relink` corrects one address at a time. When several instances changed theirs, as after disconnecting `robotics` with two instances inside, run it once for each pair in `addresses_changed`.

## What `relink` refuses

| Error | Condition |
|---|---|
| `invalid_address` | `<old>` is not made of dotted names |
| `invalid_request` | `<old>` still is the address of an instance, so references to it are not lost |
| `unknown_instance` | `<new>` is no address of the project |
| `invalid_map`, `invalid_state` and other errors of reading | A map or a file of works that may hold references cannot be read; the message names it, and `not_checked` in the details lists all. Repair it first; correcting only a part would hide the rest |

<!-- run: fails -->
```sh
flowkit relink arm reading
```

<!-- output -->
```
error:
  code: invalid_request
  message: arm still is the address of an instance, so references to it are not lost.
  details:
    address: arm
```

After a refusal nothing is changed. The accepted call above differs from this one in one condition: nobody had the old address any more. So `relink` cannot send references from one living instance to another. That would be a decision about each link: use `unlink` and `link`.

FlowKit does **not** check that the instance at `<new>` is the one that had the old address. It writes what you name, and `unresolved` shows afterwards which references found no note. If you named the wrong instance, the old address is gone from the references, and git has the files as they were.

## The same address, another instance

If another instance takes the old address before `relink` was run, the references are no longer lost for FlowKit: they lead into the new instance. Those whose ids do not occur there are reported one by one as `unknown_note`. **An id that does occur there leads silently to another note**, and no command can tell. `relink` then refuses. So correct the references before you give the name away. An address that is free and that references still use can be seen with `problems --all`.

The guarantee is broken if a reference changes without `relink`, if `relink` changes one that does not begin with the old address, or if a failed call leaves some files corrected and others not. For notes that go to another instance without a change of addresses, FlowKit corrects the references itself: [What does a note keep when it moves to another instance](notes-changing-instance.md). The whole way with folders is in [How do I turn a folder with notes into an instance of its own](../scenarios/nest-instance.md).
