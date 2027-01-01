# How does a session go from its start to a finished work?

A session enters in three steps: it gets the project, then the instance it is about to work in, then the skill that gives the result it needs, with a filled brief. Then the agent does the job with ordinary files, records its notes with `register` and `link`, keeps the work current with `set` and closes it with an outcome. Nothing of this lives only in the conversation, so a session that breaks off is picked up by the next one.

The participants are a person and their agent. In the example the person asks the agent to read the DDS specification for one question and keep a summary. The starting state: a project `~/wiki` with the instance `robotics` of Core and, inside it, `robotics.reading` of the example extension `reading-list`. The commands below are what the agent runs; a person can run them too and see the same texts.

## The path

```
session starts ──► project entry        instances, active works, what needs attention
       │
 you ask for something
       │
 instance entry                          rules, facts about code, folders, skills, works, notices
       │
 skill + brief ───► instructions         extension text + local rules + form of the result
       │
 the agent works                         reads and edits notes as files,
       │                                 registers and links them,
       │                                 keeps the work current with `set`,
       │                                 runs code of the extension with `call`
       │
 result ──► work closed                  the record and the editions go to the archive
```

## 1. The session starts

With a plugin this step happens by itself: the start of a session puts the project entry in front of the agent. Without a plugin a line in `AGENTS.md` tells the agent to run it ([how](work-without-plugin.md)).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
-->

<!-- run -->
```sh
flowkit open
```

<!-- output -->
```
# Working with FlowKit

FlowKit gives you the methods, notes and state of this project through commands. An extension is a method made of skills; an instance is an extension applied in one folder, with its own notes, map, state and rules.
...
## What you decide
...
# Project

Root: `/home/you/wiki`

Личная вики

## Instances

- `robotics` — core@1.0.0 — Робототехника
- `robotics.reading` — reading-list@1.0.0 — Что прочитать по робототехнике
```

The entry has the rules of work with FlowKit, what the agent may decide alone and what it asks about ([who decides](../concepts/who-decides.md)), the description and instructions of the project, its instances, and, when there are any, active works and what needs attention. The exact parts and their limits are [in the contract of entries](../contracts/entries.md).

## 2. The agent enters the instance

The person says: "прочитай спецификацию DDS и сделай конспект: от чего зависит задержка". The agent picks the instance whose description fits.

<!-- run -->
```sh
flowkit open robotics.reading
```

<!-- output -->
```
# robotics.reading

Extension: reading-list@1.0.0
Folder: `/home/you/wiki/robotics/reading`
Lies inside: `robotics`. Their rules do not apply here.
...
## Folders

- `sources` — Texts that were read, one note for each
- `summaries` — Summaries, one for each source and question

## Skills

- `robotics.reading.frame` — Turn a request such as "read this for me" into a full reading brief
- `robotics.reading.read` — Read one source for a question and keep a summary of it
- `robotics.reading.initialize` — Set up a new reading list from the files and links that already exist
...
```

This answer did not repeat the project entry: the session has it already. The rule is precise: the entry you ask for is given in full, and the levels above it that the session has received are left out; a level whose text changed since then is given again. [How delivery works](../contracts/delivery.md) has the details.

## 3. A work, then the skill

The job takes more than one step and may outlive the session, so the agent first makes a [work](../concepts/work.md) for it. A new work needs only a title.

<!-- run -->
```sh
flowkit set robotics.reading works.dds title="Разобраться с задержками DDS" question="От чего зависит задержка DDS?"
```

<!-- output -->
```
instance: robotics.reading
target: works.dds
status: created
fields:
  title: Разобраться с задержками DDS
  status: open
  question: От чего зависит задержка DDS?
...
```

Then it opens the skill that gives the result, with the brief in `--inputs` and the work in `--work`.

<!-- run -->
```sh
flowkit open robotics.reading.read --work dds --inputs '{source: "https://www.omg.org/spec/DDS/", question: "От чего зависит задержка?"}'
```

<!-- output -->
```
## Works
...
- `dds` [open] — Разобраться с задержками DDS

# robotics.reading.read

Read one source for a question and keep a summary of it

## Brief

From the caller:

```yaml
source: https://www.omg.org/spec/DDS/
question: От чего зависит задержка?
```

Filled by FlowKit:

```yaml
folder: /home/you/wiki/robotics/reading
mode: human
```

Default settings of the extension:

```yaml
length: normal
```

## Inputs
...
## Outputs
...
## Instructions

When these texts disagree, the later one wins: the instructions of the extension, then those of the calling skill, then the rules of the instance and of its repository, then the instructions of the assignment.

### From the extension `reading-list`
...
## operation.next · `call robotics.reading next`
...
## Work `dds`

```yaml
title: Разобраться с задержками DDS
status: active
skill: read
question: От чего зависит задержка DDS?
...
```

The answer begins with the part of the instance entry that changed, the new work. Then comes the skill: who fills which field of the [brief](../concepts/brief.md), what comes back, the instructions of the extension together with your local rules, the operations it may call, and the record of the work. Opening it with `--work` made the work `active`, wrote `skill: read` into it and made this session the one that [carries](../concepts/binding.md) it. The whole order of a skill text is [in its contract](../contracts/skill-text.md).

To call a skill, a person asks for it in words; the agent chooses. With a plugin a person can also name it: `/flowkit:flowkit robotics.reading.read` in Claude Code, `$flowkit robotics.reading.read` in Codex (Codex has not been checked live).

A brief without a required field is refused, and nothing changes:

<!-- run: fails -->
```sh
flowkit open robotics.reading.read --inputs '{question: "От чего зависит задержка?"}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'robotics.reading.read inputs: ''source'' is a required property'
...
```

## 4. The agent works

The agent reads the source and writes two notes with its ordinary editing tools. Then it records them: `register` puts a file into the map, `link` says what a link between two notes means ([writing and linking notes](write-and-link-notes.md)). It keeps `now` of the work current and names the notes it relies on in `materials`.

<!-- run -->
```sh
mkdir -p robotics/reading/summaries robotics/reading/sources
printf '# Спецификация DDS\n\nOMG, https://www.omg.org/spec/DDS/.\n' > robotics/reading/sources/dds.md
printf '# Задержка DDS\n\nЗадержка зависит от настроек QoS, см. [спецификацию](../sources/dds.md).\n' > robotics/reading/summaries/zaderzhka.md
flowkit register robotics.reading sources/dds.md --type source --about "Спецификация DDS" > /dev/null
flowkit register robotics.reading summaries/zaderzhka.md --type summary --about "От чего зависит задержка DDS" > /dev/null
flowkit link robotics.reading zaderzhka summarises dds@1 > /dev/null
flowkit set robotics.reading works.dds now="Конспект готов, проверяю цифры" materials+=zaderzhka
```

<!-- output -->
```
instance: robotics.reading
target: works.dds
status: changed
fields:
  now: Конспект готов, проверяю цифры
  materials:
  - zaderzhka
```

## 5. The result, and the work is closed

The agent gives the person what the output contract of the skill asks for: here the id of the summary note and the answer in one to three sentences. In a direct conversation FlowKit does not check that form; it checks it only when the job was handed over as an [assignment](hand-work-to-subagent.md). Then the agent closes the work. Closing a finished work is its own decision; cancelling one needs your agreement.

<!-- run -->
```sh
flowkit set robotics.reading works.dds status=done outcome="Задержка задаётся настройками QoS"
```

<!-- output -->
```
instance: robotics.reading
target: works.dds
status: closed
fields:
  title: Разобраться с задержками DDS
  status: done
  skill: read
  question: От чего зависит задержка DDS?
  now: Конспект готов, проверяю цифры
  materials:
  - zaderzhka@1
  outcome: Задержка задаётся настройками QoS
...
file: /home/you/wiki/robotics/reading/archive/works.yaml
```

The goal is reached when these are true: the summary and the source are registered and linked, and the work is in the archive with its outcome and with the editions of its materials (`zaderzhka@1`). `flowkit state robotics.reading works.dds` still shows it. The rules of closing are [in the contract of works](../contracts/works.md).

## Reading what the agent reads

A person can see exactly what an agent gets by running the same command. Your terminal has its own [session](../concepts/session.md), so texts that it was shown before are left out in the levels above the one you ask for; `--full` includes them.

```sh
flowkit open robotics.reading --full
```

Texts for every session of the project, such as its language, go into `instructions` in `flowkit.yaml` ([all its fields](../contracts/flowkit-yaml.md)). If an instance works on code that lies elsewhere, name that folder and the rules file of the repository under `project` in its [`instance.yaml`](../contracts/instance-yaml.md). A text is never cut to make it fit a size limit: a section is given whole or named as left out ([when an answer is too large](../contracts/answer-size.md)).

## If the session breaks in the middle

Take the same start, but the session ends in the middle of a work, here `queue`, after the agent edited the summary once more without registering the edit: the window was closed, or the history of the conversation was lost. The next session, here with another session key, sees the work and what was going on.

<!-- run -->
```sh
flowkit set robotics.reading works.queue title="Очередь чтения" > /dev/null
flowkit set robotics.reading works.queue status=active now="Читаю раздел про QoS" open+="Что даёт deadline?" > /dev/null
echo "Уточнить цифры по Reliability." >> robotics/reading/summaries/zaderzhka.md
flowkit open --session next-day
```

<!-- output -->
```
...
## Active works

- `robotics.reading` · `queue` — Очередь чтения — now: Читаю раздел про QoS — also open in another session

## Files that need attention

`check <instance>` names them. Register your own edits and new files; ask the owner about changes from outside and missing files.

- `robotics.reading` — 1 changed outside this session
```

What is kept: every registered note and link, the record of the work with `question`, `now`, `open` and `materials`, and the unregistered edit in the file itself. What does not happen: FlowKit does not register that edit for the new session, because the new session did not make it. It treats it like an edit of yours and asks what to do with it ([deciding about an outside edit](decide-on-outside-edit.md)). With a plugin this case is rare, since edits made with the editing tools are registered at once; it happens to files changed with shell commands or without a plugin.

"Also open in another session" is a mark, not a lock: another session touched the work within the last 12 hours. The new session reads the record and goes on:

<!-- run -->
```sh
flowkit state robotics.reading works.queue --session next-day
```

<!-- output -->
```
instance: robotics.reading
state:
  works.queue:
    title: Очередь чтения
    status: active
    open:
    - Что даёт deadline?
    now: Читаю раздел про QoS
...
open_in_another_session:
- works.queue
```

It then opens the skill with `--work queue`, and from then on it carries the work too: it hears of changes of it and of its materials. To take the work over from the old session entirely, it sets `status=active` itself; that ends the carrying of all other sessions ([bindings](../contracts/bindings.md)).

Inside one conversation the harmful case is different: the history is shortened, and the texts the session received are gone from its context while FlowKit still counts them as delivered. `flowkit reset` forgets what the session was told, and the next `open` gives everything again. The Claude Code plugin does this itself after `/clear`, a resume and a compaction. Without a plugin the agent has to run it.
