# FlowKit

FlowKit gives coding agents the methods, notes and state of a project through commands. A method is written once, as an extension, and applied in any number of folders. Each folder keeps its own notes, a map of them, the works in progress and its local rules, all in ordinary files that go into git. FlowKit is a local Python program without a server or a background process. It works with Claude Code, with Codex and with any agent that has a shell.

```
 you               install extensions, approve, decide, talk to the agent
  │
 agent             Claude Code, Codex, or any agent with a shell
  │
 wrapper           plugin (tools and hooks) or the command line
  │
 kernel            commands, storage, search, checks
  │
 extensions        methods: skills, instructions, note types, operations
  │
 instances         folders of your project: notes, map, state, local rules
```

## Five minutes

You need Linux or another POSIX system, Python 3.10 or later, git and [uv](https://docs.astral.sh/uv/getting-started/installation/).

**1. Install the program.** The script installs `flowkit` for your user and prints the commands for the plugins.

```sh
git clone https://github.com/NOTMOVETON/flowkit.git ~/flowkit
~/flowkit/scripts/install.sh
```

**2. Add the plugin** to your environment, here Claude Code. There is a plugin [for Codex](docs/scenarios/install-in-codex.md) too, and an agent can [work without one](docs/scenarios/work-without-plugin.md).

```sh
claude plugin marketplace add ~/flowkit
claude plugin install flowkit@flowkit
```

**3. Create a project.** `init` and `install` show what you are about to allow and wait until you type `yes`.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики" --agents-file
flowkit connect core robotics --description "Робототехника"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect reading-list reading --description "Что прочитать"
```

The project now has two instances. `robotics` uses Core, the extension that comes with FlowKit: notes and works without a particular method. `reading` uses the example extension.

**4. See what the agent sees.** With the plugin a new session in `~/wiki` begins with this text. Without it the agent runs the same command.

<!-- run -->
```sh
flowkit open
```

<!-- output -->
```
# Working with FlowKit
...
1. `flowkit open` lists the instances. `flowkit open <instance>` gives its rules, folders, skills and works.
...
## Instances

- `robotics` — core@1.0.0 — Робототехника
- `reading` — reading-list@1.0.0 — Что прочитать
```

**5. Keep two notes and link them.** From here on the agent does the work; you ask for it in your own words. These are the files it writes and the commands it runs. You can type them too.

<!-- file: robotics/обзоры/Обзор DDS.md -->
```markdown
# Обзор DDS

DDS передаёт сообщения без брокера. Задержка зависит от настроек QoS.
```

<!-- file: robotics/решения/Бюджет задержки.md -->
```markdown
# Бюджет задержки

На обмен сообщениями отводим 4 мс, см. [обзор](<../обзоры/Обзор DDS.md>).
```

<!-- run -->
```sh
flowkit register robotics "обзоры/Обзор DDS.md" --about "От чего зависит задержка в DDS"
flowkit register robotics "решения/Бюджет задержки.md" --about "Сколько времени отводим на обмен"
flowkit link robotics бюджет-задержки based_on обзор-dds
```

<!-- output -->
```
note: бюджет-задержки
path: решения/Бюджет задержки.md
added:
- обзор-dds
```

The notes stay clean: names, types, links and editions are in `robotics/map.yaml`. When the review changes, FlowKit tells the next agent that the decision relies on it.

**6. Do a piece of work and close it.**

<!-- run -->
```sh
flowkit set robotics works.расчёт title="Расчёт задержки" question="Укладываемся ли в 10 мс?" materials+=бюджет-задержки
flowkit set robotics works.расчёт status=active now="Сравниваю две оценки"
flowkit set robotics works.расчёт status=done outcome="Укладываемся: 7 мс из 10"
```

<!-- output -->
```
status: closed
...
  materials:
  - бюджет-задержки@1
  outcome: 'Укладываемся: 7 мс из 10'
```

While the work was active, every new session saw it and where it stopped. Closed, it lies in `robotics/archive/works.yaml` with the editions of the notes it used.

## Documents

The documentation consists of small notes, each of which answers one question. [docs/index.md](docs/index.md) lists them by reader: people who use FlowKit, authors of extensions, and developers of FlowKit itself. Good places to begin:

| You want to | Read |
|---|---|
| understand the two main words | [What is the difference between an extension and an instance?](docs/concepts/extension-and-instance.md) |
| go on after these five minutes | [How does a session go from its start to a finished work?](docs/scenarios/work-session.md) |
| know what you allow and what an agent decides | [What does an agent decide itself, what does it ask, and what is only for a person?](docs/concepts/who-decides.md) |
| write a method of your own | [How do I write the smallest extension?](docs/scenarios/write-smallest-extension.md) |
| look up a command | [Which commands does FlowKit have?](docs/reference/commands/index.md) |
| repair something | [How do I find out what is broken and repair it?](docs/scenarios/repair-project.md) |

Agents that work on this repository begin with [AGENTS.md](AGENTS.md).

## Status

Developed on Linux. `flowkit --version` shows the version. The plugins are tested against the documented hook and MCP messages of Claude Code and Codex. The main paths were also checked in a running Claude Code; Codex has not been checked live. [What works by itself in Claude Code, in Codex and in a shell?](docs/contracts/environments.md) says exactly what.
