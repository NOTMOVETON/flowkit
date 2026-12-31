# What belongs into the state, and what into a note?

The state is an instance's memory of how its work goes: what has been started, where it stopped and what comes next. Texts belong into notes, and the state points to them. A finding, a decision, a comparison or any long text is a note. "I am comparing the two estimates", "answer the question about QoS next" and "third item in the queue" are state.

## Where the line is

The same work produces both. While an agent estimates a latency budget, this goes into the state:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit set robotics works.расчёт title="Расчёт задержки" question="Укладываемся ли в 10 мс?" now="Сравниваю две оценки"
```

And this goes into a note: the two estimates, where each number comes from and why one is preferred.

<!-- run -->
```sh
printf '# Бюджет задержки\n\nПо замерам обмен занимает 3 мс, по расчёту 7 мс. Берём расчёт: замер сделан без нагрузки.\n' > robotics/бюджет.md
flowkit register robotics бюджет.md
flowkit set robotics works.расчёт materials+=бюджет now="Жду замер под нагрузкой"
cat robotics/state/works.yaml
```

<!-- output -->
```
...
format: 1
works:
  расчёт:
    title: Расчёт задержки
    status: open
    question: Укладываемся ли в 10 мс?
    now: Жду замер под нагрузкой
    materials:
    - бюджет
...
```

The work says what is being done and names the note. It does not repeat what the note says. The test is what the next session needs it for: to continue the work, it reads the state; to know what was found, it follows the links of the state to the notes. `now` is overwritten all the time, and nothing is lost by that, because what must not be lost is in a note or, at the end, in the `outcome` of the closed work.

## What the state looks like

The state lies in the folder of the instance as ordinary YAML files, in git with the notes. Agents change it with one short command, [`set`](../contracts/set-state.md), and never by editing the file. `set` changes the named field only, so two sessions that work on different things do not overwrite each other.

It consists of parts that the extension declares. Core declares one, the [works](work.md), and other extensions may include it and add parts of their own, such as a queue of things to read or one document of current settings of a process. The kinds of parts and what each can do are in [state parts](../contracts/state-parts.md). An extension may declare no state at all, and an instance may switch a part off (`state: {queue: false}` in [`instance.yaml`](../contracts/instance-yaml.md)).

The current state holds only what is alive. A work that is done or cancelled leaves it for `archive/` of the instance, where `search --archive` finds it and nobody has to read it on entry.

## What is not state

| It looks like memory | Where it is |
|---|---|
| what a note says about the subject | the note |
| the names, types and links of notes | the [map](note.md) |
| local rules and settings of the instance | `instance.yaml` |
| which texts a [session](session.md) has received, what it is [bound to](binding.md), [assignments](assignment.md) | `.flowkit/`, on this machine only |

The last row matters when a project moves to another machine: works and queues travel with git, the memory of sessions and the assignments do not.
