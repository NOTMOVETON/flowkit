# Which events are there, and who is told?

There are three kinds of events: something happened to a note, a new file appeared in a folder with a change rule, or a work was created, changed or closed. Each event is told once to every session that is [bound to it](bindings.md), except to the session that caused it. FlowKit keeps an event for a day and never more than the last 500. A session that is bound to nothing is told nothing; it sees the present state when it [enters the instance](entries.md).

## What becomes an event

| Kind | Event | Needs | Not an event |
|---|---|---|---|
| Note | Registered as new, registered or accepted with a new text, moved | A [change rule](change-rules.md) applies to the note, or it is a material of a work that some session carries | The same change of any other note; `describe`, `link`, `forget`, `revert`; a note that went over to another instance |
| Note | Edited, but not registered, when it has no rule | It is a material of a carried work | An unregistered edit of any other note |
| Note | Its file is gone | As in the first row | The file came back with the registered text |
| File | New in a folder with a rule, and not registered | A session that follows the instance looks | A file outside such folders; one in a folder whose name begins with a dot; an ignored file; a file that belongs to a nested instance |
| Work | `new`, `changed`, `closed`, `gone` | Some session follows the instance or carries a work in it | Another order of works (`move`); a new value of `updated` alone; records and documents of the state, which are no works |

Whether a rule applies is decided when the event happens. A rule that is removed afterwards does not take the event back, and one that is added afterwards does not make an event of an earlier change.

FlowKit notices an event while a command runs. What was registered or set by a command is written down by this command. What somebody did with an editor or another program is found by the next command that looks:

- the edit or loss of a note's file by `changed` or `wait` of a session that hears of the note; for a note with a rule also by `changed` with its path and by `wait` for this note, whoever asks;
- a new file by `changed` or `wait` of a session that follows the instance, by `follow`, which takes it for known, and by `describe` when it changes a rule in the instance;
- an edit of a state file by the next command that changes the state of the instance, or by `changed`, `wait` or `follow` of a bound session. The works are compared with what they were when somebody last looked, so several edits in between are one event with all fields.

## The author is not told

The author of an event is the session whose command registered the text or changed the work. A program that sets a key of its own in `FLOWKIT_SESSION` is an author like any other session. Its events reach the agents, and it is not told of its own.

An event has no author when nobody can tell who it was: a file or a state file was saved outside of a command, or the command had [no session key](session-keys.md). Then every bound session is told, also the one whose `changed` or `wait` found it and registered the edit. A session that edits a note with a rule and lets somebody else register it is told of its own edit too. The plugins prevent this: they register the edits of an agent at once under its key.

Two sessions bound to the same thing both hear of it, each once. There is no way to take an event for oneself so that others do not get it.

In the example the reader follows the inbox. The session `mail` registers a letter and creates a work, and a third letter is only saved.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir robotics/входящие
flowkit describe robotics входящие --about "Письма" --on-change '{hint: "Ответь отправителю."}'
-->

<!-- run -->
```sh
flowkit follow robotics
echo "Когда приедет привод?" > robotics/входящие/привод.md
flowkit --session mail register robotics входящие/привод.md
flowkit --session mail set robotics works.привод title="Узнать срок привода" question="Когда он приедет?"
echo "Нужен счёт." > robotics/входящие/счёт.md
flowkit changed robotics/входящие/счёт.md
```

<!-- output -->
```
...
`robotics:привод` (входящие/привод.md) is new and registered. Read the file.

Ответь отправителю.

Work `works.привод` of `robotics` (Узнать срок привода) is new.
- status: open
- question: Когда он приедет?

входящие/счёт.md is new in `robotics` and not registered. Read the file; `register robotics входящие/счёт.md` makes it a note.

Ответь отправителю.

If you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.
```

`mail` followed nothing, so it hears nothing, neither of its own changes nor of the third letter. And the reader is told once:

<!-- run -->
```sh
flowkit --json --session mail changed robotics/входящие/счёт.md
flowkit --json changed robotics/входящие/счёт.md
```

<!-- output -->
```
{"ok": true, "changed": false, "reports": [], "text": ""}
{"ok": true, "changed": false, "reports": [], "text": ""}
```

## The report of a note

An event carries a report, the same for every session. All reports have `instance`, `changed: true` and `text`, the message for the agent in words. `urgent: true` is added when the rule has it or the work is urgent.

| Field of a note | Value |
|---|---|
| `id`, `path` | The note, with its path after the event |
| `edition` | The registered edition after the event |
| `registered` | `false` for an edit that is not in the map and for a file that is gone |
| `diff` | Unified diff against the text registered before. `null` for a new or missing file, a file above 16 MB, one that is not UTF-8, one that was saved again meanwhile, or when this machine has no copy of the former text. Empty for a move |
| `effects` | What the change rule gave, [in the form of the change rules](change-rules.md); `[]` when none fired |
| `watched` | `true` when a rule applies to the note. Also `true` for a material without a rule whose new text a command registered |
| `new` | `true` for a note that was registered for the first time |
| `previous_path` | The former path, for a move without an edit |
| `missing` | `true` when the file is gone |
| `dependents` | The notes that link to it: `note`, `relation`, and `pinned` with the edition of a pinned link |

A move without an edit is told although no rule fires for it. When the file was edited too, the event looks like a change, with the `event` `moved` in its effect.

## The report of a new file

| Field | Value |
|---|---|
| `path` | Relative to the folder of the instance |
| `new` | `true` |
| `registered` | `false` |

It has no `id`, because it is no note yet. Its text ends with the hint of the folder. An operation in the rule of the folder does not run now; it runs when somebody registers the file.

Such a file is told once, by its path. Another text in it before it is registered is not news, and registering it is not news either, whoever does that. When the file is deleted and later one with the same name appears, it is told again, provided somebody looked in between.

## The report of a work

| Field | Value |
|---|---|
| `work` | `<part>.<name>`, for example `works.привод` |
| `event` | `new`, `changed`, `closed` or `gone` |
| `status` | The status after the event; for `closed` it is `done` or `cancelled`, for `gone` the last one |
| `fields` | For `changed`: every field that differs, with its new value; `null` for one that was cleared |

`closed` means that the work is in [the archive](works.md) now, and its text gives the outcome. `gone` means that the record vanished without that, for example because somebody deleted it from the file. A work that is reopened is `new` again.

<!-- run -->
```sh
flowkit --session mail set robotics works.привод now="Жду ответа поставщика"
flowkit --session mail set robotics works.привод status=done outcome="Приедет 12 января"
flowkit --json changed robotics/state/works.yaml | python3 -m json.tool --no-ensure-ascii
```

<!-- output -->
```
...
    "reports": [
        {
            "instance": "robotics",
            "work": "works.привод",
            "event": "changed",
            "changed": true,
            "status": "open",
            "fields": {
                "now": "Жду ответа поставщика"
            },
            "text": "Work `works.привод` of `robotics` (Узнать срок привода) changed.\n- now: Жду ответа поставщика"
        },
        {
            "instance": "robotics",
            "work": "works.привод",
            "event": "closed",
            "changed": true,
            "status": "done",
            "text": "Work `works.привод` of `robotics` (Узнать срок привода) is done: Приедет 12 января"
        }
    ],
...
```

## An unregistered state of a file is told once

A material without a rule may be edited by hand, and the file of a note may vanish. Nobody registers that, so the same state is there at every look. FlowKit remembers the last text it has told of, and stays silent until the file has another one. Three cases follow:

- The edit was told, and now somebody registers exactly this text: no second event. If the text was changed again before, the registration is one.
- A file that is gone was told, came back unchanged and vanished again: no second event.
- What was told is remembered for 180 days.

An edit of a note with a rule does not stay unregistered, because the command that finds it [registers it](change-rules.md).

An unregistered edit or a missing file is told and nothing more. The agent asks the owner whether to `accept`, `revert` or `forget`, as [in any other case](change-detection.md).

## The message ends with what to do about it

The answer that delivers events has the texts of all reports, oldest first, and then a paragraph of its own:

> If you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.

When at least one report is urgent, this paragraph is another one, and the second sentence stands there only if some reports are not urgent:

> This is urgent, handle it now: `robotics:авария`. Tell the person about the rest in one line.

Urgent is what a change rule with `urgent: true` covers, and a work that has [`urgent: true`](works.md). Nothing else changes: an urgent event is not delivered sooner, not kept longer and not repeated.

<!-- run -->
```sh
flowkit --session mail set robotics works.авария title="Рука не останавливается" urgent=true
flowkit --session mail set robotics works.смазка title="Заказать смазку"
flowkit changed robotics/state/works.yaml
```

<!-- output -->
```
Work `works.авария` of `robotics` (Рука не останавливается) is new.
- status: open
- urgent: true

Work `works.смазка` of `robotics` (Заказать смазку) is new.
- status: open

This is urgent, handle it now: `works.авария` of `robotics`. Tell the person about the rest in one line.
```

A wrapper that has to shorten a message keeps this last paragraph. A diff in a text has at most 80 lines, followed by the number of those that were left out; the outcome, a field of a work and similar values have at most 1,000 characters. `diff` and `fields` in the report are complete.

## Events are kept for a day, at most 500

Old events are deleted whenever a new one is written: those older than 24 hours, and all but the last 500 of the project. The limit counts all instances together. A bound session that asked for nothing during this time does not get the lost ones later and is not told that some are missing. The changes themselves are not lost: files, map and state hold them, and [the entry of the instance](entries.md) shows what still needs attention.

Until then an event waits for the session, also when the session is not running. It counts as told only after the wrapper has [confirmed the answer](waiting.md).

## What would show that the contract is broken

- A session gets its own `register` or `set` back as news.
- One of two followers gets an event and the other does not, although both asked within a day.
- The same report comes a second time after the first answer was confirmed.
- A note without a rule is changed, no carried work names it, and somebody is told.
- A message with an urgent report ends with "go on with your current task".
