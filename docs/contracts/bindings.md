# When does a session begin and stop hearing of an instance?

A session hears of an instance from the moment it follows the instance, carries a work in it, or registers a text of a note that has a change rule. It stops with `unfollow`, with the end of the work, or when it is forgotten after 30 days of absence. Nothing else binds a session, and a session that is bound to nothing is told nothing by itself. What it then hears of is listed in [Which events are there, and who is told](events.md); why it works this way in [What makes a session hear of a change](../concepts/binding.md).

## Three things bind a session

| `why` | Begins | Hears of | Ends |
|---|---|---|---|
| `follow` | `flowkit follow <instance>` | In this instance: notes with a change rule, new files in folders with a change rule, all works | `unfollow` |
| `work` | The session makes a work `active` | Changes of this work, and of the notes among its `materials`, with or without a rule, also in other instances | The work closes or is no longer `active`; another session makes it `active`; `unfollow` |
| `wrote` | The session registers a text of a note | Changes of this note while a [change rule](change-rules.md) applies to it | `unfollow` |

"Told by itself" means what reaches the agent without a question about this instance: the wake-up of an environment that watches files, the answers of [`changed` and of `wait` without names](waiting.md), and the files that [`watchlist`](watchlist.md) names. `wait` for named notes needs no binding.

One session can have many bindings, also several to one instance. An event that fits two of them is told once.

"Changes" are always those that somebody else made: another session, a program, or a person with an editor.

`open`, `read`, `search`, `map`, `state`, `check`, `notices`, `describe`, `link` and creating a work that is not `active` bind to nothing. They show what is there to anybody who asks.

## A session lists its own bindings

`follow` without an instance changes nothing and lists them. Here the session writes a note into a folder with a rule, begins a work and follows a second instance:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
mkdir robotics/arm/решения
flowkit describe robotics.arm решения --about "Принятые решения" --on-change notify
-->

<!-- run -->
```sh
echo "# Бюджет задержки" > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.arm "решения/Бюджет задержки.md"
flowkit set robotics.arm works.расчёт title="Расчёт задержки" status=active materials+=бюджет-задержки
flowkit follow robotics.reading
```

<!-- output -->
```
...
bound:
- instance: robotics.arm
  why: work
  work: works.расчёт
- instance: robotics.arm
  why: wrote
  note: бюджет-задержки
  path: решения/Бюджет задержки.md
- instance: robotics.reading
  why: follow
```

| Field of an entry in `bound` | Present for | Value |
|---|---|---|
| `instance` | all | The address the instance has now |
| `why` | all | `follow`, `work` or `wrote` |
| `work` | `work` | `<part>.<name>` |
| `note`, `path` | `wrote` | The id and the path the note has now |

The list has only what can tell something now. A binding that is kept but silent is left out: a note the session wrote that has no rule at the moment, or an instance that is disconnected or cannot be loaded.

`unfollow` takes the address, ends all three kinds for this instance and answers with what is left. `changed` tells whether there was anything to end, also when it was a silent binding:

<!-- run -->
```sh
flowkit unfollow robotics.arm
```

<!-- output -->
```
changed: true
bound:
- instance: robotics.reading
  why: follow
```

The work stays `active` and the note stays as it is. Only this session does not hear of them any more. A second `unfollow` answers `changed: false`.

## What was there before is no news

A binding counts from the moment it begins. Of what happened earlier the session is not told, however recent it is; it finds that in [the entry of the instance](entries.md).

- `follow` first takes note of the works and the new files as they are now. Then it begins.
- `follow` of an instance that the session follows already changes nothing. What has happened since the first call and was not told yet is still told.
- After `unfollow` and a new `follow` the time between them is lost for this session.
- When a folder gets its rule, the files that lie there are known. Only later ones are new.
- A note that the session wrote before it got a rule is bound since it was written, but a change that somebody made while there was no rule is not told afterwards.

## The session that made a work active last carries it

These actions make a session a carrier:

| Action | Other carriers of this work |
|---|---|
| `flowkit set <instance> works.<name> status=active`, also when the work is `active` already | Released |
| An operation that the session calls sets the work to `active` | Released |
| `flowkit open <instance>.<skill> --work <name>`, when the work is `active` afterwards | Stay |

A work that is made `active` by an edit of the state file has no new carrier, because nobody knows who made it. `reopen` gives a work the status `open`, so it binds nobody either.

The materials are read when an event is looked at. A note added to `materials` later is covered from the time the session took the work up: a change of it that became an event since then, because the note has a rule or is a material of another carried work, is told now. A note taken out is not covered any more. For the same reason nothing about the materials is told once the session does not carry the work any more, not even a change that was made before and had not reached the session yet.

How a carrier learns that it is over:

| End | Is the former carrier told? |
|---|---|
| Another session closes the work, or gives it another status than `active` | Yes, this change is the last thing it hears of the work |
| Somebody does the same in the state file | Yes |
| It closes or pauses the work itself | No, it knows |
| Another session makes the `active` work `active` once more and so takes it over | No. Neither this nor what the same `set` changed besides is told. The work is missing in its next `follow` |

The last row in an example. The first session takes the work up again after its `unfollow`; then the session `second` makes the `active` work `active` once more:

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт status=active
flowkit --session second state robotics.arm works.расчёт
flowkit --session second set robotics.arm works.расчёт status=active
flowkit --session second follow
flowkit follow
```

<!-- output -->
```
...
bound:
- instance: robotics.arm
  why: work
  work: works.расчёт
bound:
- instance: robotics.reading
  why: follow
```

A session that wants to know of a work in any case, whoever carries it, follows the instance.

## The writer of a note hears of the answer

`register` and `accept` bind the session to the note, a new one or an edited one. So does the plugin that registers an edit for the agent. This is the binding that makes [an answer in a file](../scenarios/answer-in-file.md) reach the one who asked.

The note does not need a rule at that moment. Without one the binding is silent; as soon as a rule applies to the note, by its file, folder or type, the session hears of it. An environment that watches files learns of a rule at once when `describe` sets it. A rule that somebody writes into `map.yaml` or `instance.yaml` by hand changes nothing until the session's [list of files](watchlist.md) is asked for again; `changed` and `wait` use it at their next call.

Registering a file that only moved, or registering the same text again, binds nobody. `wait` and `changed` [register edits](change-rules.md) of other people and do not bind the session that ran them. What [an operation of a rule](change-rules.md) writes binds nobody.

## What a binding is attached to

A binding is attached to the folder of the instance, not to its address, and `wrote` to the id of the note as well. So it survives a new name. It also survives a move of the folder if FlowKit [recognizes the move](connecting.md#connecting-a-folder-that-was-moved); if not, it is lost and no command says so. A list from `follow` shows what is left.

| What changes | `follow` and `work` | `wrote` |
|---|---|---|
| The instance gets another `name`, so its address changes | Stay | Stays |
| The id of the note changes, or its file moves inside the instance | | Follows the note |
| The note goes over to another instance, also because a nested instance was connected around it | | Follows the note and is a binding to the new instance |
| The folder of the instance is moved and connected at the new place, and the move is recognized | Stay | Stays |
| The same, but the move is not recognized | Lost: run `follow` again, make the work `active` again | Lost until the session registers a new text of the note |
| The instance is disconnected | Silent. Back when the same folder is connected again | The same |
| `map.yaml` or `instance.yaml` is damaged | Silent until it is repaired | The same |
| The instance switches off the part with the works | `work` is silent | Stays |
| The history of the conversation is lost, [`reset`](delivery.md) | Stay | Stays |
| `.flowkit/` is deleted | Lost | Lost |

`unfollow` also works for an instance that is disabled because it cannot be loaded.

## A session that stays away is forgotten

A session was there when it ran `open`, `follow`, `watchlist`, `wait` or `changed`, or when it got a new binding by a note or a work. If the last time is more than 30 days ago, its bindings and [its signal file](watchlist.md) are deleted. This happens when another session is there the next time, not on the day itself. A session that comes back before any other one has all its bindings.

A forgotten session starts with nothing bound. It is not told that it was forgotten; `follow` shows an empty list.

## A subagent is a session of its own

What a subagent writes, follows or carries binds the subagent and not the agent that started it, and the other way round. Both have different keys: see [Which key does a session have](session-keys.md). An agent that wants to hear of a note its subagent wrote follows the instance.

A program that sets a key of its own in `FLOWKIT_SESSION` is a session like any other.

## What is refused

| Code | When | What to do |
|---|---|---|
| `invalid_session` | `follow` or `unfollow` without a session key | Pass `--session <key>` |
| `unknown_instance` | No connected instance has this address | Take one from `known` in the error |
| `broken_instance` | `follow` of an instance that is disabled | Repair it; `unfollow` works |
| `invalid_yaml`, `invalid_map` | `follow` of an instance whose map cannot be read | Repair the map |
| `project_not_approved` | The project was not approved on this machine | A person runs `flowkit allow` |

After a refusal the bindings are as they were, and the call may be repeated.

<!-- run: fails -->
```sh
flowkit follow robotics.hand
```

<!-- output -->
```
error:
  code: unknown_instance
  message: No instance has the address 'robotics.hand'.
...
```

## What would show that the contract is broken

- A session that only opened and read an instance is told of a change there.
- `follow` without an instance shows nothing for `robotics.arm`, and the session is still told of changes there that happened after `unfollow`.
- Two sessions made a work `active` one after the other with `set`, and both list it.
- A note was renamed, and the session that wrote it no longer hears of it although a rule applies.
