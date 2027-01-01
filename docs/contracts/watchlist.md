# Which files does a wrapper have to watch for a session?

Exactly those that `flowkit watchlist` names for the session: the files and folders under `paths`, which tell of what the session is bound to, and the files under `declared_in`, whose change can change this list. For a session that is bound to nothing this is one file, its signal file. A wrapper asks with `--all`, watches the union of both lists, asks again when a file of `declared_in` changes, and runs [`changed <path>`](waiting.md) when any of the files does. It decides nothing else: which change matters to whom is the business of the kernel.

This contract is for those who connect an environment that can watch files and wake an agent. An environment that cannot does not need the list; its agents call [`wait`](waiting.md).

## The two lists

A session follows `robotics.arm`, where the folder `решения` has a rule, and carries a work in `robotics` with a material of `robotics.arm`:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
mkdir robotics/arm/решения
flowkit describe robotics.arm решения --about "Принятые решения" --on-change notify
echo "# Бюджет задержки" > "robotics/arm/решения/Бюджет задержки.md"
echo "# Заметки" > robotics/arm/заметки.md
flowkit --session owner register robotics.arm "решения/Бюджет задержки.md" заметки.md
-->

<!-- run -->
```sh
flowkit --session planner follow robotics.arm
flowkit --session planner set robotics works.расчёт title="Расчёт задержки" status=active materials+=robotics.arm:заметки
flowkit --session planner watchlist --all
```

<!-- output -->
```
...
paths:
- path: /home/you/wiki/robotics/arm/state/works.yaml
  instance: robotics.arm
  why: follow
- path: /home/you/wiki/robotics/arm/заметки.md
  instance: robotics.arm
  why: work
  id: заметки
- path: /home/you/wiki/robotics/arm/решения
  instance: robotics.arm
  why: follow
  folder: true
- path: /home/you/wiki/robotics/arm/решения/Бюджет задержки.md
  instance: robotics.arm
  why: follow
  id: бюджет-задержки
  on_change: notify
- path: /home/you/wiki/robotics/state/works.yaml
  instance: robotics
  why: work
declared_in:
- /home/you/wiki/.flowkit/signals/244b8435061420f6b2887681bbe2d24b
- /home/you/wiki/flowkit.yaml
- /home/you/wiki/robotics/arm/instance.yaml
- /home/you/wiki/robotics/arm/map.yaml
- /home/you/wiki/robotics/state/works.yaml
```

All paths are absolute.

| Field of an entry in `paths` | Value |
|---|---|
| `path` | A file, or a folder with `folder: true`. Each path is there once |
| `instance` | The instance the file belongs to |
| `why` | The [binding](bindings.md) that names it: `follow`, `work` or `wrote`. With several, one of them |
| `id` | For a note |
| `on_change` | The [change rule](change-rules.md) that applies to the note; absent for a material without one |
| `folder` | `true` for a folder in which new files are news |

What a binding puts on the lists:

| Binding | `paths` | `declared_in` |
|---|---|---|
| any session, bound or not | | Its signal file |
| `follow` | Every note with a rule; every existing folder with a rule; the state files with works | `flowkit.yaml`, and `instance.yaml` and `map.yaml` of the instance |
| `work` | The state file with the work; the notes among its materials | The same state file, because the materials stand in it |
| `wrote` | The note, while a rule applies to it | |

A file is listed whether it exists or not: the state file before the first work, a note whose file is gone. A folder with a rule is listed only when it exists.

Without `--all` the command gives a page of 100 `paths` (`--limit`, `--offset`) and the number of all under `total`. `declared_in` is always complete. A wrapper that forgets `--all` watches only a part in a project with many covered notes.

## The signal file changes with every news

The signal file is `.flowkit/signals/<name>` in the project; the name is made of the session key: the first 32 hexadecimal digits of its SHA-256. `watchlist` creates it when it is missing, because many environments can only watch a file that is there. The content is a point in time and says nothing: what happened is told by `changed`. A wrapper takes the path from `declared_in` and never builds it.

It changes

- when [an event](events.md) is written down that the session has to hear;
- when a binding of the session begins or ends: `follow`, `unfollow`, taking up a work or losing it, the first text of a note with a rule;
- when `describe` changes a rule or a type in an instance the session has any binding to, because a note that it wrote may be covered now.

It does not change when the session registers a further text of its note or changes its own work, and not by anything that concerns only other sessions.

So the signal file does three things that the files under `paths` cannot. It brings news that touch none of them, such as a note that a program registers in a new folder. It tells a session that was bound to nothing that its list is another one now. And it keeps everybody else quiet: work in other parts of the project causes no event for this session at all.

<!-- run -->
```sh
flowkit --json watchlist | python3 -c 'import json, sys; a = json.load(sys.stdin); print(a["paths"], len(a["declared_in"]))'
SIGNAL=$(flowkit --json watchlist | python3 -c 'import json, sys; print(json.load(sys.stdin)["declared_in"][0])')
cp "$SIGNAL" ~/before
flowkit --session planner note-status robotics/arm/заметки.md --before-edit > /dev/null
echo "Новое." >> robotics/arm/заметки.md
flowkit --session planner register robotics.arm заметки.md > /dev/null
cmp "$SIGNAL" ~/before && echo "no signal"
flowkit follow robotics > /dev/null
cmp -s "$SIGNAL" ~/before || echo "signal"
```

<!-- output -->
```
[] 1
no signal
signal
```

The first line is the whole list of a session that is bound to nothing. The registration by `planner` does not concern it. Its own `follow` does, so the wrapper learns that it has to ask for a new list.

### Rules that come without a command are noticed late

A session that is bound to a note only because it wrote it watches neither `map.yaml` nor `instance.yaml`. When somebody gives this note a rule by editing one of these files, or a new version of the extension brings a rule for its type, no file of `declared_in` changes. The note is on the list from the next time the wrapper asks. `describe --on-change` has no such delay, and neither has a session that follows the instance, for the two files.

## What a wrapper has to do

1. At the start of a session run `watchlist --all` with the key of this session and watch the files of both lists.
2. When a file changes that is under `declared_in`, run `watchlist --all` again and replace what is watched. After a change of another file there is no need to ask.
3. When any of the files changes, run `changed <path>` with the key of the session. If `changed` is `true`, give `text` to the agent and confirm with `ack <token>` after it was written.
4. If `changed` is `false`, do nothing. This is the usual case: a map changes often, and the session's own edits touch its files too.
5. Do not run two of these for one session at the same time. Both would get the same events before either of them is confirmed, and the agent would be told twice.

A wrapper must not look into the files, compare them with the list to guess what happened, or keep back a report because the path seems unimportant. It may wait a moment before step 3, so that an editor has finished saving.

Nothing is lost when a step fails. An event that was not told waits until it is [a day old](events.md), and the next `changed` for any path brings it. A list that is out of date costs time, not news, as long as the signal file is watched.

## What the plugin for Claude Code does

The entry for the start of a session and every answer to the hook `FileChanged` can give Claude Code a new list, `watchPaths`. The plugin fills it as in steps 1 and 2. A second handler of `FileChanged` runs in the background with `asyncRewake`: it waits 1.5 seconds, takes a turn, so that several handlers of one session run one after the other, runs `changed`, and wakes the agent with the text. How the parts work together is described in [How does a change reach a session that is asleep](../architecture/events.md).

One thing is open. The documentation of Claude Code does not say whether a folder in `watchPaths` is watched, and nobody has tried it. If it is not, a file that is only saved into a folder with a rule wakes nobody. It is found by the next `changed` for another reason or by the next `wait` of a session that follows the instance. A new file that somebody registers does not depend on this, because the signal file changes.

Codex has no hook for changed files, so its plugin does not ask for the list. What works in which environment is compared in [What works by itself in Claude Code, in Codex and in a shell](environments.md).

## What is refused

| Code | When |
|---|---|
| `invalid_session` | No session key, or a malformed one |
| `project_not_approved` | The project was not approved on this machine |
| `schema_validation` | `--limit` outside 1 to 1000, or a negative `--offset` |

An instance that cannot be loaded, or whose map cannot be read, is no reason to refuse. What binds the session to it is missing from the lists until it is repaired. A wrapper that gets an error keeps watching what it watched.

## What would show that the contract is broken

- A session bound to nothing gets a list with more than its signal file.
- An event for the session is written, and its signal file stays as it was.
- `describe --on-change` covers a note that the session wrote, or somebody takes its work over, and its signal file stays as it was.
- A note with a rule in a followed instance is edited, and neither its path nor its folder was on the list.
