# What is a change rule, and what is it not?

A change rule (`on_change`) says what happens when a certain file changes: the agent gets the difference, the agent gets a piece of advice, or an operation of the extension runs. It is set on a type of notes by an extension or by the instance, and on a folder or a single note in the map. It is not something that watches in the background: it takes effect when FlowKit notices the change.

| Rule | What happens |
|---|---|
| `notify` | the agent gets the difference |
| `{hint: <text>}` | the agent gets this advice. A report of [`wait` or `changed`](../contracts/waiting.md), which is also what wakes an idle agent, has the difference beside it; the answers of `check`, `register`, `accept` and `open` have the advice alone |
| `{operation: <name>}` | the operation runs; a person must have approved the extension's code |

A hint or an operation can also say `urgent: true`: an agent that is told of the change is to handle it now. Without it, it says so in one line and goes on with what it was doing.

## Which rule applies

The one closest to the file: the rule of the file itself, else of the nearest folder around it, else of its type.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir robotics/вопросы
flowkit describe robotics вопросы --about "Открытые вопросы к владельцу" --on-change '{hint: "Проверь, не меняет ли ответ расчёт"}'
printf '# Задержка\n\nСколько мс мы готовы ждать?\n' > robotics/вопросы/задержка.md
flowkit register robotics вопросы/задержка.md
printf '\nОтвет: не больше 10 мс.\n' >> robotics/вопросы/задержка.md
flowkit register robotics вопросы/задержка.md
```

<!-- output -->
```
...
- status: changed
...
effects:
- instance: robotics
  path: вопросы/задержка.md
  id: задержка
  event: changed
  edition: 2
  action: hint
  hint: Проверь, не меняет ли ответ расчёт
```

The command that noticed the change carries the effect of the rule in its answer. The note got the rule from its folder; a new note put into `вопросы` gets it too.

## When a rule fires

- when a note is registered or accepted;
- when a check finds an edit, which happens on entering the project or the instance, on reading the note and on [`check`](../reference/commands/notes.md#check);
- while somebody [waits](../contracts/waiting.md) for the file, or when a plugin reports that it changed.

If nothing of this happens, nothing happens. A plugin makes it happen sooner, in a session that is [bound](binding.md) to the file; it does not add a process that runs on its own. What an operation of a rule changes itself fires no further rules.

## What it is not

**Not a notice to those who rely on the note.** What decides is whose turn it is to act. A rule is about the changed file itself: what to do with the new text. A notice is about the other notes that link to it, which may be wrong now; it comes from the [links](link.md) without any rule. The budget that is based on a measurement learns of the new measurement through its link; the rule on the measurement says what to do with the measurement. See [dependents](../contracts/dependents.md).

**Not a subscription.** A rule does not say who hears of the change. The session that noticed it gets the effect; others only if they are bound to the file.

**Not a protection.** It stops nobody from editing. It even relaxes one caution: normally an edit that was made before a session first looked has to be decided by the owner (`changed_outside`), but a file with a rule is expected to be edited from outside, such as a page where you answer questions, and is taken as it is.

The exact precedence, the inputs of an operation and what is registered automatically are in [change rules](../contracts/change-rules.md). Using a rule to get answers in a file is in [answer in a file](../scenarios/answer-in-file.md); reacting with code, in [react to a changed note](../scenarios/react-to-changed-note.md).
