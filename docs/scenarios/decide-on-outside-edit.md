# What happens when I edit a note myself?

Edit it with any editor; nothing is blocked and nothing is overwritten. The next session that looks at the instance sees that the text is not the registered one, and that it did not make the change itself. It does not take your text into the map on its own: it shows you the difference and you choose. **Accept** registers your text as the next edition, **revert** puts the registered text back, and you can also **leave** it as it is. When you accept, the instances whose notes rely on this one get a notice.

The participants are the owner and the agent of a later session. The starting state: a decision in `robotics.arm` rests on edition 1 of a survey in `robotics`, the link is pinned as `robotics:обзор-dds@1`. It was made as in [writing and linking notes](write-and-link-notes.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
mkdir -p robotics/обзоры robotics/arm/решения
printf '# Обзор DDS\n\nDDS передаёт сообщения без брокера. Задержка зависит от настроек QoS.\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Бюджет задержки\n\nНа обмен сообщениями отводим 4 мс.\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics обзоры
flowkit register robotics.arm решения
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds@1
-->

## You edit, the next session notices

You add a line to the survey and close the editor. Later a new session starts. Here `tomorrow` is the key of that session.

<!-- run -->
```sh
echo "Проверено на CycloneDDS." >> "robotics/обзоры/Обзор DDS.md"
flowkit open --session tomorrow
```

<!-- output -->
```
...
## Files that need attention

`check <instance>` names them. Register your own edits and new files; ask the owner about changes from outside and missing files.

- `robotics` — 1 changed outside this session
```

The agent finds out which file:

<!-- run -->
```sh
flowkit check robotics --session tomorrow
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 0
  changed:
  - path: обзоры/Обзор DDS.md
    id: обзор-dds
    outside: true
```

`outside: true` marks an edit that somebody else made. Trying to register it is refused, and the refusal carries the difference and the three answers, so the agent can put them in front of you:

<!-- run: fails -->
```sh
flowkit register robotics "обзоры/Обзор DDS.md" --session tomorrow
```

<!-- output -->
```
error:
  code: changed_outside
  message: 'Not registered, because the text was already changed when you came to it: обзоры/Обзор DDS.md. Show the owner the difference and ask: `accept robotics обзор-dds` keeps the text as it is now, `revert robotics обзор-dds` restores the registered text and drops every edit since, or leave it unregistered. If you made the change yourself, for example with a shell command, accept it.'
  details:
    notes:
    - path: обзоры/Обзор DDS.md
      id: обзор-dds
      added: 1
      removed: 0
...
```

Up to 40 lines of the difference are shown; `diff_lines_not_shown` counts the rest.

## Accept

You answer "оставь как есть у меня, это правда". The agent runs:

<!-- run -->
```sh
flowkit accept robotics обзор-dds --session tomorrow
```

<!-- output -->
```
instance: robotics
notes:
- status: accepted
  path: обзоры/Обзор DDS.md
  id: обзор-dds
  type: note
  edition: 2
  dependents:
  - note: robotics.arm:бюджет-задержки
    relation: based_on
    pinned: 1
```

The note has a new edition. Its id and its links stay. `dependents` names the notes that link to it, with the edition each pinned: the decision still relies on edition 1.

## The notice for those who rely on it

`robotics.arm` now has a notice. It is shown to every session that enters the instance, and counted in the project entry, until somebody has checked the relying note and confirmed it.

<!-- run -->
```sh
flowkit open robotics.arm --session tomorrow
```

<!-- output -->
```
...
## Notices

These notes got new texts. Check whether the notes that rely on them are still right, then run `notices robotics.arm --ack`.

- `robotics:обзор-dds` changed, edition 1 → 2; `бюджет-задержки` relies on it
...
```

The agent reads both texts. `flowkit read robotics.arm robotics:обзор-dds@1` gives the file of the edition that the decision relied on, `flowkit read robotics.arm robotics:обзор-dds` the current one. If the decision still holds, the pin is moved to the edition it was checked against; if it does not, the decision is revised. Then the notice is confirmed.

<!-- run -->
```sh
flowkit unlink robotics.arm бюджет-задержки based_on robotics:обзор-dds@1
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds@2
flowkit notices robotics.arm --ack
```

<!-- output -->
```
...
notices:
- target: robotics:обзор-dds
  from: 1
  to: 2
  notes:
  - note: бюджет-задержки
    relation: based_on
    pinned: 1
  text: '`robotics:обзор-dds` changed, edition 1 → 2; `бюджет-задержки` relies on it'
acknowledged: true
```

The goal is reached: the map holds your text as edition 2, the decision was checked against it, and `flowkit notices robotics.arm` lists nothing. Several changes before the confirmation make one notice, from the first edition to the last. `--ack` confirms all notices of the instance at once, for every session. Who is told and how notices follow renamed notes is [in the contract](../contracts/dependents.md).

## If you want it back instead

The same start, but you say the line was a mistake. `revert` restores the registered text and drops every change since, so it is run only after you agreed. Here you add one more line, and a session that has not seen this instance yet reverts it:

<!-- run -->
```sh
echo "Черновая строка." >> "robotics/обзоры/Обзор DDS.md"
flowkit check robotics --session friday
flowkit revert robotics обзор-dds --session friday
cat "robotics/обзоры/Обзор DDS.md"
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 0
  changed:
  - path: обзоры/Обзор DDS.md
    id: обзор-dds
    outside: true
instance: robotics
notes:
- path: обзоры/Обзор DDS.md
  status: reverted
# Обзор DDS

DDS передаёт сообщения без брокера. Задержка зависит от настроек QoS.
Проверено на CycloneDDS.
```

The line accepted before stays: it is part of the registered text. No edition is made and no notice. `revert` also restores a file that was deleted. It needs the copy of the registered text that FlowKit keeps in `.flowkit/` on this machine; without one, for example after a clone, it refuses with `no_shadow` and changes nothing. Then take the text from git, or accept the current one.

If you choose to leave the file as it is, nothing happens: the map stays at the registered text, search on this machine keeps finding that text, and the next session asks again.

## Which edits count as yours

A session takes a text for somebody else's when it already differs at the first time the session looks at the instance, for example when its project entry is given, when it registers the file without having looked, or right before the agent edits the file. What the session finds changed later it takes for its own work, and so it does with notes that it registered, or that the plugin saw unedited, before. So:

- An edit you made before the session got the project entry is asked about. The plugins give that entry at the start. Without a plugin, a session that registers a note by name before it has looked at anything is asked too, even if the edit was its own, so its first command should be `flowkit open`.
- An edit you make while the session is running is caught when the agent is about to edit that note: the plugin stops the edit once and shows the difference (seen live in Claude Code; Codex has not been checked live). Without a plugin, and for files the agent does not edit, a later `register` of that file by the running session takes your text without asking.
- A file with a [change rule](../concepts/change-rule.md) is the exception: there your edit is expected, and FlowKit [takes it in](answer-in-file.md).

The marks of outside edits are kept in `.flowkit/` of the project on this machine; they are not in git. When the plugin stops the first edit of a changed note, the agent asks you in the conversation and, after your answer, accepts or reverts and repeats the edit. An agent that repeats the edit without asking gets `changed_outside` at the registration that follows. The exact rules of statuses and marks are [in the contract of change detection](../contracts/change-detection.md), what `accept` and `revert` refuse [in the contract of registration](../contracts/registration.md).

A note that you moved after editing it is accepted under its new path with `flowkit accept <instance> <new path> --moved-from <old path>` ([moving notes](move-or-delete-note.md)).
