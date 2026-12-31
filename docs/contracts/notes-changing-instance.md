# What does a note keep when it moves to another instance?

It keeps its type, description, own change rule, edition, checksum, links, the copy of its registered text and its archived editions, and the references to it that the project stores are rewritten to its new name; [references that cannot be read](#references-that-cannot-be-corrected) are the exception. The id stays too, unless the new instance already uses it; then a number is added. What it does not keep is what it had only because of its former place: a change rule inherited from a folder or from a type that the new instance does not know.

Four things hand notes over:

| What happens | Which notes | Shown as |
|---|---|---|
| `connect` makes a folder with registered notes an instance | All notes of the enclosing instance in this folder, with the descriptions of inner folders | `transferred: {from, notes, references, renamed}` |
| `disconnect <address> --merge-into-parent` | All notes of the instance, with its folder descriptions, to the enclosing instance | `transferred: {to, notes, references, renamed}` |
| A check or `register` finds an unchanged file in another instance | That note | `crossed: [{from, to, path}]` |
| `register <instance> <path> --moved-from <address>:<id>` | That note, also when the file was edited | `crossed: [{from, to, path}]` |

FlowKit moves no file. The files lie where somebody put them; what changes is which map has them.

## A folder becomes an instance

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/arm/расчёты
echo "Мотор держит 2 А." > robotics/arm/мотор.md
echo "Запас по моменту 20 %." > robotics/arm/расчёты/момент.md
echo "Обзор стенда." > robotics/обзор.md
flowkit describe robotics arm --about "Манипулятор"
flowkit describe robotics arm/расчёты --about "Расчёты"
flowkit register robotics .
flowkit link robotics обзор about мотор@1 момент
flowkit link robotics момент based_on мотор обзор
echo "После замены: 3 А." >> robotics/arm/мотор.md
flowkit register robotics arm/мотор.md
flowkit connect core robotics/arm --description "Прошивка и расчёты"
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
  references: 3
...
```

`references` counts the references to the two notes that were corrected. The links of the note that stayed now have an address; those between the two notes that moved together stay local; the link back to the outer instance got one:

<!-- run -->
```sh
cat robotics/map.yaml robotics/arm/map.yaml
```

<!-- output -->
```
format: 1
folders:
  arm:
    about: Манипулятор
files:
  обзор.md:
    id: обзор
    type: note
    links:
      about:
      - robotics.arm:мотор@1
      - robotics.arm:момент
...
folders:
  расчёты:
    about: Расчёты
files:
  мотор.md:
    id: мотор
    type: note
    edition: 2
...
  расчёты/момент.md:
    id: момент
    type: note
    links:
      based_on:
      - мотор
      - robotics:обзор
...
```

The description of the folder itself (`arm`) stays with the outer instance, because it says what this folder is for the outer one; those of folders inside it go along. If the new map has a description for such a folder already, for example from the `layout` of the extension, the new map's description stays.

Files in the folder that were not registered stay unregistered and are `new` for the new instance. Notes in the state or archive place of the new instance are not handed over, because no note may lie there. If `connect` finds no instance around the folder, or none with notes in it, `transferred` is absent.

## Back to the instance around it

`disconnect` alone hands nothing over. The notes keep their entries in `map.yaml` of the folder, which nobody reads any more; for the enclosing instance the files are unregistered, and references to them lead nowhere. The answer says so in `notes_left`, and connecting the folder again brings everything back as it was.

<!-- run -->
```sh
flowkit disconnect robotics.arm
flowkit connect core robotics/arm
flowkit disconnect robotics.arm --merge-into-parent
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
connected: false
notes_left:
  count: 2
  now_unregistered_in: robotics
  hint: The notes keep their entries only in map.yaml of the folder. Connect it again to use them, or connect and then disconnect with merge_into_parent.
...
connected: false
transferred:
  to: robotics
  notes: 2
  references: 3
```

With `--merge-into-parent` the map of `robotics` is as it was before `connect`, with the same ids, editions and links. Only notes and folder descriptions are merged. Works, records, closed works, rules and settings of the instance stay in its folder and are not read while it is disconnected; finish or copy its works first. References to notes in them are corrected all the same.

The option needs a working instance around the folder; without one it is `invalid_request` and the instance stays connected.

## One file crosses the border

If a file is moved into the folder of another instance and nothing else about it changes, the next check of either instance recognizes it by its checksum, as it does within one instance. `register` of the file does the same.

<!-- run -->
```sh
flowkit connect core reading --description "Чтение"
mv robotics/arm/мотор.md reading/мотор.md
flowkit check reading
```

<!-- output -->
```
  crossed:
  - from: robotics:мотор
    to: reading:мотор
    path: reading/мотор.md
```

`path` is relative to the project. Conditions for a file to be recognized:

- exactly one note in all working instances has lost its file and had this checksum;
- exactly one unregistered file in all working instances has this checksum now;
- every map of the project can be read. Otherwise the lost note might be in the unreadable one, and FlowKit waits.

If you copy the file into two instances and delete the original, nothing is guessed: the note stays `missing` where it was, and both files are unregistered. Then, and whenever the file was **edited** as well, name the note:

<!-- run -->
```sh
mv reading/мотор.md robotics/двигатель.md
echo "Заменили на шаговый." >> robotics/двигатель.md
flowkit register robotics двигатель.md --moved-from reading:мотор
```

<!-- output -->
```
instance: robotics
crossed:
- from: reading:мотор
  to: robotics:мотор
  path: robotics/двигатель.md
notes:
- status: changed
  path: двигатель.md
  id: мотор
  type: note
  edition: 3
...
```

The note is handed over first, with its edition 2, and then the edit is registered as edition 3. Registering the file without `--moved-from` would have made a new note with edition 1, and `reading:мотор` would still be missing. This can be repaired: the same command with `--moved-from` joins the two entries.

| Error of `--moved-from <address>:<id>` | Condition |
|---|---|
| `invalid_request` | The file of the named note is still at its place, so it was not moved |
| `not_registered` | The instance has no such note |
| `broken_instance` | The instance is disabled |
| `changed_outside` | The text was edited by somebody else before the move; nothing is handed over until `accept <instance> <path> --moved-from <address>:<id>` |

<!-- run: fails -->
```sh
flowkit register robotics двигатель.md --moved-from robotics.arm:мотор
flowkit register robotics обзор.md --moved-from reading:мотор
```

<!-- output -->
```
error:
  code: not_registered
...
```

An address that no instance has is not taken for one: the whole text counts as a former path that was never a note and is ignored, as the first call shows. So read the status in the answer.

## What is kept, in detail

| Part of the note | After the move |
|---|---|
| `id` | The same. If the new instance has a note with this id, or keeps old editions under it, `-2`, `-3` and so on is added; `renamed` or `crossed` shows it |
| `type` | The same name, also when the new instance does not know the type. Such a note works, but its type gives it no rule and no template |
| `about`, `edition`, `digest` | The same |
| `on_change` of the note | The same. A rule that names an operation of the former extension fails with `unknown_operation` when it fires; give the note another one with `describe` |
| `on_change` of a folder around it | Comes along only with the description of an inner folder, by `connect` or `--merge-into-parent` |
| Links from the note | Kept; addresses are added or left out as the new place requires |
| Links to the note, in all maps that can be read | Rewritten, pinned editions stay pinned |
| `materials` of works and closed works in the project | Rewritten, but for the living works of a broken instance |
| Archived editions | Moved to the archive of the new instance |
| The copy for `revert`, pending [notices](dependents.md), marks of [edits from outside](change-detection.md), bindings of sessions that wrote it | Follow the note |
| Links in texts | Not touched. A relative path that is wrong now shows as `broken_prose` in [`problems`](problems.md) |
| Attached skills (`use`) and addresses written in texts | Not touched; they name instances, not notes |

A relation that only the former extension defines stays as a link too. It is shown and followed, but the same link could not be added anew unless one of the two sides knows the relation.

## When both maps have the note

This happens when an instance was disconnected, the instance around it registered the files meanwhile, and the folder is connected again; or after a merge in git. The two entries are joined: the id and the type of the instance that owns the file stay, the later edition gives the edition and the checksum, the links of both are kept, and `about` and the rule of the other entry count only where the owner has none. References to the other id are rewritten.

There is one case that FlowKit cannot join: both instances keep an old edition with the same number and different texts. A pinned link would then mean two texts. The error is `version_conflict`.

- `--merge-into-parent` and `register --moved-from` fail with it and change nothing.
- `connect` connects the instance all the same and answers with `transfer_problem`, `{code, message, details}`, instead of `transferred`. The notes stay in the outer map and are listed under `claimed_twice` with the command that joins them. It succeeds as soon as one of the two old editions is no longer named: remove the pinned links to it with `unlink`.

## All or nothing

All maps, state files and editions are prepared under the lock of the project before the first is written, and if a write fails, what was written is put back. So a note is never in no map.

### References that cannot be corrected

| What cannot be read | What happens to the handover |
|---|---|
| The file of works of a working instance, or of closed works of any instance | It fails with `invalid_state`, and nothing is changed. `connect` connects the instance and shows this under `transfer_problem` |
| The map of a third instance | A file that was only moved is not recognized until the map is repaired. `register --moved-from`, `connect` and `--merge-into-parent` go on and leave the links in that map as they are, **without saying so** |
| The living works of a broken instance | The handover goes on, and their materials keep the old name, without saying so |

In the last two cases the references lead nowhere once the file is repaired, and [`problems`](problems.md) lists them as `dangling_links` and `dead_materials`. So look with `flowkit problems` whether something is broken before you hand notes over.

### When the registration after the handover is refused

The order within `register` matters in one case: the file is handed over first and registered after that. If the registration is then refused, for example because of an unknown `--type`, the note belongs to the new instance already, with its old edition. Correct the call and repeat it.

The guarantee is broken if a reference in a file that could be read worked before the move and leads to another text or nowhere after it, or if an edition number stands for two texts. When a whole instance gets another address and its notes stay in it, nothing is handed over, and references are corrected only by `relink`: [What happens to references when the address of an instance changes](changed-addresses.md). When to make a folder an instance is in [When does a folder become an instance of its own](../concepts/nested-instance.md), the steps in [How do I turn a folder with notes into an instance of its own](../scenarios/nest-instance.md).
