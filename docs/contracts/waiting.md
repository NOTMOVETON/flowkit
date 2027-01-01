# What do wait and changed return?

`wait` with names returns when one of these notes changes, and gives that change. `wait` without names returns when something happens that the session is bound to, and gives all of it. `changed` does not wait: it says that a file was saved and gives at once what the session has to hear. `wait` ends by itself after 600 seconds, or after `--timeout`, with `timed_out: true`. What was told counts as told only after the answer was confirmed, so an answer that got lost comes again.

| Call | Ends with | Needs a binding | Needs a session key |
|---|---|---|---|
| `flowkit wait <instance> <note>...` | The first change of one of these notes | no | no, but only with one it knows what was told already |
| `flowkit wait <instance>` | The next event that a binding to this instance tells | yes | yes |
| `flowkit wait` | The next event of any binding | yes | yes |
| `flowkit changed <path>` | At once | no; without one it reports nothing | no; without one it reports nothing |

Which bindings there are is described in [When does a session begin and stop hearing of an instance](bindings.md).

## Waiting for named notes

Notes are named by path in the instance or by id. They have to be registered. Here somebody answers in a file with a [change rule](change-rules.md) while the agent waits; the first line plays the person who saves the file two seconds later:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
mkdir robotics/arm/решения
flowkit describe robotics.arm решения --about "Принятые решения" --on-change '{hint: "Проверь расчёты, которые опираются на это решение."}'
printf '# Бюджет задержки\n\nСколько отводим?\n' > "robotics/arm/решения/Бюджет задержки.md"
echo "# Заметки" > robotics/arm/заметки.md
flowkit register robotics.arm "решения/Бюджет задержки.md" заметки.md
-->

<!-- run -->
```sh
(sleep 2; echo "Отводим 4 мс." >> "robotics/arm/решения/Бюджет задержки.md") &
flowkit wait robotics.arm бюджет-задержки --timeout 60
```

<!-- output -->
```
`robotics.arm:бюджет-задержки` (решения/Бюджет задержки.md) changed. It is registered as edition 2.
...
 # Бюджет задержки
 
 Сколько отводим?
+Отводим 4 мс.
...
Проверь расчёты, которые опираются на это решение.
```

That is the field `text`. With `--json` the command gives all fields:

| Field | After a change | After the time ran out |
|---|---|---|
| `changed` | `true` | `false` |
| `timed_out` | `false` | `true` |
| `instance` | The instance of the note | The instance that was named |
| `path`, `id`, `edition` | The note as it is now | `null` |
| `diff` | Unified diff against the text registered before; `null` when there is none to show, empty for a move | `null` |
| `registered` | Whether the present text is in the map | `false` |
| `watched` | Whether a change rule applies to the note | `false` |
| `effects` | What the rule gave, `[]` without one | `[]` |
| `text` | The message for the agent | That nothing changed, with the time |
| `missing`, `previous_path`, `new`, `dependents` | Only when they apply, as in [the report of a note](events.md) | absent |

The end of the time is no error: `ok` is `true` and the exit code is 0. The agent calls again if it still wants to wait.

<!-- run -->
```sh
flowkit --json wait robotics.arm бюджет-задержки --timeout 1 | python3 -m json.tool --no-ensure-ascii
```

<!-- output -->
```
{
    "ok": true,
    "changed": false,
    "instance": "robotics.arm",
    "path": null,
    "id": null,
    "edition": null,
    "diff": null,
    "registered": false,
    "watched": false,
    "effects": [],
    "timed_out": true,
    "text": "None of these files changed within 1 seconds."
}
```

### What ends the wait

- The file has another text than the registered one. An edit that was there before the call ends it at once.
- Somebody registered another text or another path for the note since the wait began. This holds for the session itself too, when it does so from another process.
- Somebody else changed the note earlier, the change is [an event](events.md), and this session was not told. This goes back to the first `open`, `follow`, `watchlist`, `wait` or `changed` of the session, as long as events are kept. Several such changes come joined: `diff`, `effects` and `text` one after the other, oldest first, all other fields from the last one.
- The file is gone and lies nowhere else in the instance with the same text (`missing: true`), or it does and the move is taken into the map (`previous_path`).

So between two calls nothing is missed for a note with a rule. For a note without one there is a gap: when somebody else edits and registers it between two calls, there is no event, the file agrees with the map again, and the next `wait` does not mention it.

A save that leaves the registered text does not end the wait. With several notes the first one that changed ends the wait; when two have changed, the next call gives the other one, in the order they were named.

### A note without a rule is not registered

With a rule the edit is registered by `wait` as a new edition, as in the example. Without one it stays as it is, because nobody said that somebody else is expected to edit this file:

<!-- run -->
```sh
echo "Проверить кабель." >> robotics/arm/заметки.md
flowkit wait robotics.arm заметки --timeout 60
```

<!-- output -->
```
`robotics.arm:заметки` (заметки.md) changed. The edit is not registered. If it is yours, `register robotics.arm заметки.md`; otherwise ask the owner whether to `accept` or `revert` it.
...
+Проверить кабель.
...
```

As long as this edit is neither registered nor reverted, every further `wait` for the note returns at once with the same. So settle the edit before you wait again.

## Waiting for the next event

Without names `wait` gives every kind of event: notes, new files and works. `wait <instance>` takes only what a binding to this instance tells and leaves the rest untold for later. That includes the materials of a work in this instance that lie in another one. To hear of such a material name the instance of the work, not that of the material.

<!-- run -->
```sh
flowkit follow robotics.arm
(sleep 2; flowkit --session planner set robotics.arm works.привод title="Заказать привод") &
flowkit --json wait robotics.arm --timeout 60 | python3 -m json.tool --no-ensure-ascii
```

<!-- output -->
```
...
{
    "ok": true,
    "changed": true,
    "reports": [
        {
            "instance": "robotics.arm",
            "work": "works.привод",
            "event": "new",
            "changed": true,
            "status": "open",
            "text": "Work `works.привод` of `robotics.arm` (Заказать привод) is new.\n- status: open"
        }
    ],
    "text": "Work `works.привод` of `robotics.arm` (Заказать привод) is new.\n- status: open\n\nIf you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.",
    "timed_out": false
}
```

| Field | Value |
|---|---|
| `changed` | Whether there is at least one report |
| `reports` | All events that the session has not been told of, oldest first; [their fields](events.md) |
| `text` | The texts of the reports and, as the last paragraph, what to do about them. After the time ran out, that nothing happened |
| `timed_out` | As above |

News that is there already ends the call at once. A session that is bound to nothing there would wait for nothing, so it is refused instead:

<!-- run: fails -->
```sh
flowkit unfollow robotics.arm
flowkit wait robotics
```

<!-- output -->
```
...
error:
  code: nothing_followed
  message: This session is bound to nothing in robotics, so no event would end the wait. `follow <instance>` binds it, or name the notes to wait for.
  details:
    instance: robotics
```

If the last binding ends during the wait, for example because the work was closed, this event is told as usual. If it ends without an event, by an `unfollow` from another process, the call goes on until its time runs out.

## Saying that a file was saved

`changed <path>` is what a wrapper runs when its environment reports a saved file. An agent or a person may run it as well. The path is absolute or relative to the root of the project, not to the current folder.

It does two things. First it looks at the named file: if it is a note with a rule and has a new text, the text is registered and the rule fires, whoever asks. Then it looks at everything the session is bound to, and returns all that is new, about whatever file or work it is. The path is only a reason to look. So the answer may have reports about other files and none about this one:

<!-- run -->
```sh
echo "Запас 3 мс." >> "robotics/arm/решения/Бюджет задержки.md"
flowkit --json --session stranger changed "robotics/arm/решения/Бюджет задержки.md"
flowkit read robotics.arm бюджет-задержки
```

<!-- output -->
```
{"ok": true, "changed": false, "reports": [], "text": ""}
ref: бюджет-задержки
...
edition: 3
...
```

The session `stranger` is bound to nothing and hears nothing. The edit is registered all the same, and the sessions bound to the note are told by their own next call.

The answer has `changed`, `reports` and `text` as above, and no `timed_out`. It has `effects` only when [a step failed after an edit was registered](change-rules.md#what-stands-under-effects); `text` says so too, also when `changed` is `false`. A path that is no note, does not exist or lies outside the project is no error; the rest is still looked at.

## An answer counts only when it is confirmed

An answer that tells events has a `token` when a session asked. The unregistered edit of a note without a rule has none, because it comes again anyway. The one who hands the answer to the agent runs `flowkit ack <token>` after it was written. Only then do these reports count as seen by this session. A process that dies in between, a closed pipe or a lost connection costs nothing: the same reports come with the next call. The price is that a report can come twice if the confirmation itself is lost.

The command line and the MCP server confirm by themselves and do not show the token; who calls the kernel directly does it as in [How does FlowKit avoid telling a session the same twice](delivery.md). A token holds for a day, once, and only for the session it was given to. Any other answers `acknowledged: false` and changes nothing.

Without a session key nothing is remembered. `wait` for named notes then compares only the files with the map and what changes from now on.

## A caller can give a call up

A caller of the kernel passes a function `cancelled` to `dispatch`. `wait` asks it at every look, about three times a second, and once more before it gives an answer out. Then the command ends with the error `cancelled`. `changed` and [`open`](delivery.md) ask it once, before they give their answer out. The MCP server passes such a function, which says yes when its client [cancels a request](mcp-server.md).

Nothing counts as told by a call that was given up, whether it found something or not. If it had just registered an edit, the new edition stays, and the next `wait` or `changed` reports it. When the cancel comes after the last question, the answer is written but not confirmed, with the same effect. The call may be repeated at any time.

## Times and limits

| | Value |
|---|---|
| `--timeout` | Seconds, above 0 and at most 3600, also with a fraction; 600 by default |
| Between two looks at the files | 0.3 seconds |
| A save is taken when | The file is the same at two looks in a row |
| One MCP call | Less in some environments: [How do the commands behave as MCP tools](mcp-server.md) |

A file is read only when it has settled, so a save in several quick steps gives one change, and a file that an editor replaces does not look deleted. An editor that pauses longer between two steps gives two.

The timeout limits the waiting, not the work that follows. When the change sets off [an operation](change-rules.md), the answer comes after the operation has ended.

A waiting call holds no lock. Others read, register and set meanwhile, and any number of sessions can wait for the same note. All of them get the change; it is registered once.

## What is refused

| Code | When | What to do |
|---|---|---|
| `nothing_followed` | `wait` without names, and nothing binds the session there | `follow <instance>`, or name notes |
| `not_registered` | A named note is not in the map, or was taken out of it during the wait | Name a registered note, or `register` it |
| `unknown_instance` | No connected instance has this address | Take one from `known` |
| `broken_instance` | The named instance is disabled | [Repair it](broken-instances.md) |
| `invalid_yaml`, `invalid_map` | Notes are named, and the map of their instance cannot be read | Repair the map |
| `invalid_request` | Notes without an instance (only possible for callers that pass named arguments) | Name the instance |
| `schema_validation` | A timeout of 0 or above 3600; an empty list of notes | Correct the value |
| `invalid_session` | `wait` without names and without a key, or a malformed key | Pass `--session <key>` |
| `cancelled` | The caller gave up | Call again |
| `project_not_approved` | The project was not approved on this machine | A person runs `flowkit allow` |

After each of them nothing counts as told and the call can be repeated.

<!-- run: fails -->
```sh
flowkit wait robotics.arm черновик
```

<!-- output -->
```
error:
  code: not_registered
  message: The map has no note 'черновик'. New files need register.
...
```

## What would show that the contract is broken

- An edit made between two calls of `wait` for the same note with a rule is not in the second answer.
- The same change comes twice although the first answer was confirmed.
- After `cancelled`, or after an answer that was never confirmed, the next call does not give the change.
- `wait` for a note without a rule raises its edition.
- `wait robotics.arm` returns with an event that only a binding to another instance tells, or this event is missing in the next `wait` without an instance.
