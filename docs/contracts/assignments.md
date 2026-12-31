# What does an assignment guarantee to its owner and its executor?

An assignment is a stored record that ties one skill, one brief and two sessions together: the **owner**, who created it and gets the result, and the **executor**, who does the work. FlowKit guarantees that the brief fits the input contract before anybody starts, that at most one session executes it, that the result fits the output contract before the owner sees it as `completed`, and that neither side carries on with a skill that has changed since. FlowKit starts no agent and does not judge whether the content of a result is good.

Why one would use an assignment at all is in [How does an assignment differ from opening a skill?](../concepts/assignment.md), the way through a whole one in [How do I hand a part of the work to a subagent?](../scenarios/hand-work-to-subagent.md). Which texts the executor gets has [a note of its own](delegated-context.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
flowkit set robotics.reading works.kalman title="Прочитать про фильтр Калмана"
-->

## Creating

<!-- run -->
```sh
flowkit assignments.create robotics.reading.read --delegate --work kalman --request-id read-kalman \
  --inputs '{source: "https://example.org/kalman", question: "Когда фильтр расходится?"}' \
  --instructions "Не больше страницы."
```

<!-- output -->
```
...
address: robotics.reading.read
instance: robotics.reading
extension: reading-list@1.0.0
work: kalman
instructions: Не больше страницы.
owner_session: reader
session: null
parent_id: null
delegated: true
claimed: false
inputs:
  source: https://example.org/kalman
  question: Когда фильтр расходится?
status: open
revision: 1
```

<!-- setup
flowkit assignments.resume | sed -n 's/^- id: //p' > ~/id
-->

The `id` in the first line is left out here; the examples below keep it in the file `~/id`.

The arguments:

| Argument | Meaning |
|---|---|
| the address | A skill, `<instance>.<skill>`, a route behind it, or `ext:<extension>.<skill>` |
| `--inputs`, required | The brief. It is checked completely now, with settings and system fields: `schema_validation`, `system_input`, `unknown_note` |
| `--request-id`, required | A key of the request, as for an [operation](operation-conflicts.md): repeated, it gives the same assignment with `replayed: true` instead of a second one |
| `--delegate` | The executor is whoever opens it first (next section) |
| `--child-session <key>` | The executor is the session with this key, when it is known in advance. Not together with `--delegate` (`invalid_request`) |
| `--work <name>` | A living work of the instance of the skill. It is checked now (`unknown_work`, `work_closed`) and becomes `active` when the executor opens the assignment |
| `--instructions` | Text for this assignment only; it stands above all other texts of the skill |
| `--from <instance>` | The instance for which the skill is called; it must see the extension (`not_visible`) |
| `--parent-id <id>` | The assignment that this session executes itself and for which it needs the result |

Without `--delegate` and `--child-session` the assignment belongs to this session on both sides. That is useful when the session wants the check of the result and a record that survives a lost context.

When anything is refused, nothing is stored, and the request key stays free.

The record that `create` returns, and that all other commands show:

| Field | Meaning |
|---|---|
| `id` | 32 hexadecimal digits, random |
| `address`, `instance`, `extension` | The skill as it was addressed; `instance` is `null` for `ext:` |
| `from`, `work`, `instructions` | As given; absent when not given |
| `owner_session`, `session` | The keys of the owner and the executor; `session` is `null` until somebody claims it |
| `parent_id` | The assignment above, or `null` |
| `delegated` | Whether the executor is another session |
| `claimed` | Only after `--delegate`: whether there is an executor |
| `inputs` | The brief as it was given |
| `status`, `revision` | See below. `revision` starts at 1 and grows by 1 with each change of the status |
| `attachments` | Files that were handed over, if there are any |
| `outputs`, `problem` | The result, or what somebody complained about, when present |

## Who may execute it

The id is the permission. It is random and only its owner knows it, so the owner gives it to the subagent as a part of its task, and nobody else can take the assignment by accident.

**Claiming.** With `--delegate`, the first session **other than the owner** that runs `flowkit open --assignment <id>` becomes the executor. Every later session is refused:

<!-- run: fails -->
```sh
flowkit --session worker open --assignment $(cat ~/id) > /dev/null
flowkit --session late open --assignment $(cat ~/id)
```

<!-- output -->
```
error:
  code: assignment_claimed
  message: Another session has opened this assignment and executes it; its status is open. An assignment has one executor. Its owner can create another one.
...
```

An assignment is claimed only when the executor really gets the texts. If `open` fails because the work is [blocked](works.md), a limit of size leaves nothing useful, or the call is cancelled, it stays free for the next one. `open --assignment` takes the address, the inputs, the caller and the work from the record; giving one of them too is `invalid_request`.

There is no way to take a claimed assignment away from its executor, and no time after which it becomes free. If the subagent died, create a new assignment. If the executor lost its context but kept its session key, `open --assignment <id> --full` gives all texts again.

| Session | `get`, `resume <id>`, `attachment` | `open` | `complete` | `problem` | `correct` |
|---|---|---|---|---|---|
| Owner | Yes | Only if it is also the executor | Only if it is also the executor | About a result | Yes |
| Executor | Yes | Yes | Yes | About a brief | No |
| Another | No | Claims a free one | No | No | No |

The refusals: `assignment_unclaimed` while there is no executor, `assignment_claimed` when another session has it, `assignment_forbidden` when the session has a part in it but not this one (`actor` names whose turn it would be) or has no part in an assignment without `--delegate`, `assignment_not_found` for an unknown id.

Sessions are told apart only by their [keys](session-keys.md). That keeps agents from getting in each other's way; it is no protection against a program of the same user that passes a foreign key.

## The states

| Status | Whose turn | Next step |
|---|---|---|
| `open` | Executor | `complete` with a result → `completed`; `problem` about the brief → `needs_input` |
| `needs_input` | Owner | `correct` with a new brief → `open` |
| `completed` | Nobody, or the owner | `problem` about the result → `needs_output` |
| `needs_output` | Executor | `complete` with a corrected result → `completed` |

Any other step gives `invalid_transition` with `status` and `operation`, and changes nothing. There is no state for "cancelled": an assignment that nobody needs any more is left alone.

Each step takes a `--request-id`, and a repetition with the same content returns the first answer.

**When the brief is no good.** The executor says so with exactly four texts; each is required, and none is empty:

<!-- run -->
```sh
flowkit --session worker assignments.problem $(cat ~/id) --request-id no-access --problem '{
  field: source,
  expected: "Текст, который можно прочитать",
  actual: "Страница требует входа",
  request: "Дайте файл или другой источник"}' | grep -A 6 '^status'
flowkit assignments.correct $(cat ~/id) --request-id other-source \
  --inputs '{source: "Глава 5 учебника", question: "Когда фильтр расходится?"}' | grep -A 4 '^inputs'
```

<!-- output -->
```
status: needs_input
revision: 2
problem:
  field: source
  expected: Текст, который можно прочитать
  actual: Страница требует входа
  request: Дайте файл или другой источник
inputs:
  source: Глава 5 учебника
  question: Когда фильтр расходится?
status: open
revision: 3
```

`correct` replaces the **whole** brief, not single fields, and checks it as `create` does. It cannot change the skill, the work or the instructions; for that create another assignment. The problem disappears from the record.

**The result.** `complete` checks `--outputs` against the output contract of the skill:

<!-- run: fails -->
```sh
flowkit --session worker assignments.complete $(cat ~/id) --request-id answer --outputs '{answer: "Когда шум занижен."}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'robotics.reading.read outputs: ''summary'' is a required property'
  details:
    label: robotics.reading.read outputs
    pointer: ''
    constraint: required
```

A result that does not fit is not stored, the status stays, and the executor corrects it and sends it again. Three fields may always be added, whatever the contract says: `brief`, the brief as it was really understood; `assumptions` and `open_questions`, lists of texts.

<!-- run -->
```sh
flowkit --session worker assignments.complete $(cat ~/id) --request-id answer --outputs '{
  summary: kalman-divergence,
  answer: "Фильтр расходится, когда шум процесса занижен.",
  assumptions: ["Речь о линейном фильтре"]}' > /dev/null
flowkit assignments.get $(cat ~/id) | grep -A 8 '^status'
```

<!-- output -->
```
status: completed
revision: 4
outputs:
  summary: kalman-divergence
  answer: Фильтр расходится, когда шум процесса занижен.
  assumptions:
  - Речь о линейном фильтре
```

FlowKit checks the **form** only. Whether the answer is true, whether the note `kalman-divergence` exists and is any good, is for the owner to judge. When it is not good enough, the owner uses `problem` in the same form; `outputs` are taken out of the record, and the executor sees the complaint with the next `open`, `get` or `resume`.

Completing an assignment closes no work. The work named in `--work` stays `active`, and whoever is responsible for it closes it with [`set`](works.md).

## Who hears of a step

Nobody is woken by an assignment. The owner learns of a result from its environment, which reports that the subagent ended, or by asking with `get` or `resume`. The executor learns of a correction only when it asks again; an environment that lets the owner write to a running subagent can be used for that.

`flowkit assignments.resume` without an id lists what the session owns or executes, the oldest first, in [pages](command-answers.md), each with id, address, work, parent, sessions, status and revision. This is the way back after a lost context. With an id it returns the whole record; the executor of that assignment also gets `children`, the assignments it has created with `--parent-id`, with their results and problems.

## When the skill changes meanwhile

An assignment fixes what was asked. If afterwards something changes that shapes the task, `open`, `complete`, `problem`, `correct` and the creation of a child are refused with `assignment_changed`:

- the version or the content of the extension, of its instance or of the caller;
- any field of `instance.yaml` of either, such as a setting, a local rule or the description;
- the route in the address, or the visibility of the extension;
- the skill was switched off, or the instance is gone.

For an extension in working mode only its declarations and contracts are compared, not its texts, because an author edits them all the time. A local rule that stands in a file of its own is compared by the path of that file: the executor gets its text as it is when it opens the assignment, and an edit of it is no change of the assignment. The same holds for the rules of the repository.

The record itself stays readable: `get`, `resume` and repeated requests go on working, so a finished result is not lost. Everything else in the project, such as notes, works and other instances, may change freely.

The way out is a new assignment with the same brief. The old one cannot be brought back, except by undoing the change: the comparison is with the state of that time, so the same version and the same rules make it valid again.

## Files with a brief

A field of the input contract may ask for a file: an object with exactly one field, `file` or `path`, whose value is a path from the root of the project ([How is the input or output of a skill described?](contract-files.md)).

| | `file` | `path` |
|---|---|---|
| Content | Copied when the assignment is created or corrected | Read each time somebody asks |
| Fits | A draft that must not change under the executor | A file that both should see as it is now |

The executor reads it with `flowkit assignments.attachment <id> <pointer>`, where the pointer stands in `attachments` of the record, for example `/draft`. A long file comes in pieces: `--offset` from 0, `--limit` from 1 to 65,536 characters, by default 8,192. The answer has `content` and `next_offset`, which is `null` at the end.

| Condition | Otherwise |
|---|---|
| A regular file inside the project, without symbolic links on the way and without a second hard link | `invalid_path` |
| Not in `.git`, `.flowkit` or `.secrets` | `invalid_attachment` |
| UTF-8 text of at most 8 MiB | `invalid_utf8`, `file_too_large` |
| It exists | `missing_file` |
| The pointer names an attachment | `attachment_not_found` |

For `path` the conditions hold again with every reading. When a file is refused in `create` or `correct`, the whole command is refused, and earlier copies stay.

## Where it is stored

Assignments, their files and the receipts of their requests lie in `.flowkit/store.sqlite3` of the project, on this machine only, without a time limit. They are not in git, and deleting `.flowkit/` deletes them. What must last belongs into a note or a work; the assignment is only the way there.
