# What stands in works.yaml and in the archive of works?

`state/works.yaml` holds the live works of an instance and `archive/works.yaml` the closed ones, both in the same form: `format: 1` and a mapping `works` from the name of a work to its fields. A live work has the status `open`, `active` or `paused`; a closed one `done` or `cancelled`. The order of the live file is the queue. Both files lie in the folder of the instance unless its [`instance.yaml`](instance-yaml.md) names other places, and both belong into git.

Commands write them: [`set`, `move`, `reopen`](../reference/commands/state.md) and [`open --work`](../reference/commands/context.md#open), and operations of the extension through their answer. The files exist from the first write on. A missing or empty file means that there are no works. What the fields do to each other, for example why a parent closes last, is described in [What rules does a work follow](works.md); here is only what the files hold.

## A complete example

The extension `planning` of this example has a part `works` with one field of its own, `estimate`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
mkdir -p extensions/planning robotics/arm/решения
cat > extensions/planning/extension.yaml <<'Y'
format: 2
id: planning
version: 1.0.0
description: Plan works with their size
skills:
  plan: {description: Split a goal into works, instructions: [core.frame]}
state:
  works: {include: core.works, fields: {estimate: Hours of work}}
Y
flowkit connect core robotics
flowkit connect ./extensions/planning robotics/arm --name manipulator
echo "# Бюджет задержки" > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.manipulator "решения/Бюджет задержки.md"
-->
<!-- run -->
```sh
flowkit set robotics.manipulator works.контур title="Контур управления за 10 мс"
flowkit set robotics.manipulator works.часы title="Проверить часы" parent=контур materials+=бюджет-задержки
flowkit set robotics.manipulator works.часы status=done outcome="Часы монотонны"
flowkit set robotics.manipulator works.расчёт title="Расчёт задержки" parent=контур after=[часы] status=active \
  urgent=true estimate=6 question="Укладываемся ли в 10 мс?" open+="Какой худший случай?" \
  now="Сравниваю две оценки" materials+=бюджет-задержки
cat robotics/arm/state/works.yaml
```
<!-- output -->
```yaml
...
format: 1
works:
  контур:
    title: Контур управления за 10 мс
    status: open
    done:
      часы: Часы монотонны
    updated: '2026-12-31'
  расчёт:
    title: Расчёт задержки
    parent: контур
    after:
    - часы
    status: active
    urgent: true
    question: Укладываемся ли в 10 мс?
    open:
    - Какой худший случай?
    now: Сравниваю две оценки
    materials:
    - бюджет-задержки
    updated: '2026-12-31'
    estimate: 6
```
<!-- run -->
```sh
cat robotics/arm/archive/works.yaml
```
<!-- output -->
```yaml
format: 1
works:
  часы:
    title: Проверить часы
    parent: контур
    status: done
    materials:
    - бюджет-задержки@1
    outcome: Часы монотонны
    updated: '2026-12-31'
    closed: '2026-12-31'
```

The closed work names its material with an edition, `@1`, and the live one without: a live work follows the note, a closed one says on which text it was decided.

## The fields of a work

| Field | Value | Filled by | Meaning |
|---|---|---|---|
| `title` | text, one line, required | you | What the work is |
| `parent` | name of a work | you | The work it belongs to |
| `after` | list of names of works | you | What has to be closed before it can start |
| `status` | `open`, `active`, `paused`, `done`, `cancelled`; required | you; `open` in a new work | Where the work stands. `done` and `cancelled` close it |
| `urgent` | `true` | you | Keeps its place in the queue. The entry of the project lists it first among the active works, and sessions that hear of it are told to handle it now |
| `skill` | text: the name of a skill, without the address | `open --work`, or you | The skill that was last opened for the work |
| `question` | text | you | What has to be found out |
| `open` | list of texts | you | Questions that are left |
| `now` | text | you | What is going on at the moment |
| `materials` | list of [references](addresses.md) | you | Notes the work relies on |
| `outcome` | text | you | What came out; `done` needs it. For a cancelled work the reason |
| `done` | mapping: name of a work to a line | FlowKit | The outcome of each closed child. For a cancelled one `cancelled` and its reason |
| `updated` | date | FlowKit | Day of the last change |
| `closed` | date | FlowKit | Day on which it was closed; only in the archive |
| any other | any value | you | Fields that the extension declares under `fields` in its [`extension.yaml`](extension-yaml.md) |

The fields that FlowKit fills cannot be set by a command:

<!-- run: fails -->
```sh
flowkit set robotics.manipulator works.расчёт closed=2026-12-30
```
<!-- output -->
```
error:
  code: system_input
  message: FlowKit fills closed; do not set it.
  details:
    fields:
    - closed
```

They are written in the order of the table. Empty values are not written: an absent list is an empty list, and `urgent: false` is the same as no `urgent`. Dates are the day in the time zone of the machine, as `YYYY-MM-DD` in quotes.

A name of a work starts with a letter of any alphabet or a digit and goes on with letters, digits, `_` and `-`. It is unique among the live works and among those of the archive, so a new work cannot take the name of a closed one.

## Two files, one list

The names in `parent`, `after` and `done` may lead into the other file: above, `расчёт` waits for `часы`, which is in the archive. Look there before you call a name wrong.

Closing moves the record from one file to the other, `reopen` moves it back to the end of the queue and removes the editions from `materials`. The file that receives the record is written first. If the machine stops between the two writes, the work stands in both files and is not lost. It then counts as living, and no copy has to be removed by hand: the next closing [replaces the one in the archive](works.md).

The order in `state/works.yaml` means something: works are done from the top, and `move` changes the order. In `archive/works.yaml` the works stand in the order in which they were closed.

## What reading checks

A file that breaks the form gives `invalid_state`, with the path and the reason, to every command for this part, until it is corrected. These are refused:

| Mistake | Example |
|---|---|
| `format` that is not the number 1, or another field beside `format` and `works` | `format: 2` |
| A record without `title` or `status`, or a title of several lines | |
| A status that belongs to the other file | `status: done` in the state |
| A field that neither FlowKit nor the extension has, in the live file | `priority: high` |
| A value of another kind; texts that look like a number or a truth value need quotes | `question: 42` |
| An entry in `after` that is no name of a work, or one in `materials` that is no reference | `after: [a.b]` |
| Text that is no valid YAML; `reason` then has the code `invalid_yaml` | a key that stands twice |

<!-- run: fails -->
```sh
sed -i 's/status: active/status: done/' robotics/arm/state/works.yaml
flowkit state robotics.manipulator works
```
<!-- output -->
```
error:
  code: invalid_state
  message: '/home/you/wiki/robotics/arm/state/works.yaml: work расчёт cannot have the status done here.'
  details:
    path: /home/you/wiki/robotics/arm/state/works.yaml
    reason:
      code: invalid_value
      message: work расчёт cannot have the status done here.
      details:
        field: work расчёт
```

The same entry twice in a list is not refused; `set` never writes it twice. The archive accepts one thing more: fields that the extension does not declare. An extension may drop a field in a new version, and closed works keep what they had, until [`reopen`](works.md#bringing-a-work-back) brings them back.

Reading checks no work against another. A `parent` that does not exist, two works that wait for each other or a material whose note is gone make no file unreadable. The commands refuse to write such a thing in the first place, with `unknown_work`, `work_cycle` or a code of the reference. After an edit by hand or a [merge of two branches](merging.md) ask [`flowkit problems`](problems.md):

- `unknown_works` lists names in `parent` and `after` that no work has. One in `after` keeps the work from starting: `set … status=active` answers `blocked`, with the status `unknown` for that name. A work with such a `parent` stands in the entry of the instance at the top level;
- `work_circles` lists works that wait for each other. Works that are each other's parent are listed in the entry one below the other, beginning with the first in the file;
- `dead_materials` lists the materials that lead to no note.

While the file is damaged, notes can still be read, linked and registered. Commands that have to know which notes the works name fail with `invalid_state`, and in the whole project: `forget` without `--force`, `describe --id`, `relink`, and any command that hands a note over to another instance. `problems` goes on and names the file in `not_checked`. More about this is in [state parts](state-parts.md). The entry of the instance opens and says in place of the works that they are not available. `flowkit status` lists the file under `damaged`.

## Other parts of the state

Works are one kind of state. An extension may declare others, and each has a file `<part>.yaml`, or the name given in `file`, in the same folder:

- **records** are a mapping of names to records;
- a **document** is one mapping.

These two have no `format` and no list around them, and nothing of them goes into the archive. Their fields are those of the [contract](contract-files.md) that the extension names. A record has them in the order of the contract, a document in the order in which they were set. The contract is checked when a command changes the record or the document, not when the file is read, so a record that an older version left behind stays readable. What every kind can do is described in [Which kinds of state are there](state-parts.md).

The file of works is always called `works.yaml`, whatever the part is named, so an extension can have one part of works only.
