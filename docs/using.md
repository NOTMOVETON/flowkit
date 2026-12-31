# Using FlowKit

This guide is for the owner of a project: the person who creates it, installs methods, approves things and talks to the agents. Each section is one task. You type the commands marked "in your terminal"; the others are what an agent runs when you ask for something in your own words, and you can run them too.

The example is one wiki used throughout: a project with a section on robotics and, inside it, the project of a robot arm. The words are explained in [Concepts](concepts.md), every argument in [Commands](reference/commands.md).

- [Start a project](#start-a-project)
- [What you approve](#what-you-approve)
- [Extensions](#extensions)
- [Secrets](#secrets)
- [Programs of extensions](#programs-of-extensions)
- [Instances inside instances](#instances-inside-instances)
- [What an agent sees](#what-an-agent-sees)
- [Notes](#notes)
- [Works](#works)
- [Search](#search)
- [React to changes and answer in a file](#react-to-changes-and-answer-in-a-file)
- [Which session hears of what](#which-session-hears-of-what)
- [Settings and local rules](#settings-and-local-rules)
- [Use a method once](#use-a-method-once)
- [Subagents](#subagents)
- [Several sessions and git branches](#several-sessions-and-git-branches)
- [When something is broken](#when-something-is-broken)

## Start a project

In your terminal:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики" --agents-file
```

<!-- output -->
```
Create a FlowKit project and let agents read its texts:
  project: /home/you/wiki
  description: Личная вики
  git: FlowKit will merge its own files: .gitattributes and the local git configuration name its driver
  rules files: a line about FlowKit is added to AGENTS.md

Type yes to go on: yes
```

This creates `flowkit.yaml` and approves the project on this machine. In a git repository it also puts `.flowkit/` into `.gitignore` and lets git merge FlowKit's files ([below](#several-sessions-and-git-branches)). `--agents-file` adds the line that leads agents without a plugin to FlowKit; leave the option out if every agent you use has the plugin.

Then connect an instance for each thing you want to keep notes or works about. An instance needs an extension. Core is always there and is enough for notes and works:

<!-- run -->
```sh
flowkit connect core . --name wiki --description "Общие заметки"
flowkit connect core robotics --description "Робототехника"
```

`connect` creates the folder if it is missing and never moves or overwrites what is there. If the folder already has files of yours, the answer says so; ask the agent to get to know it with the skill named under `initialize`.

A project that came from somewhere else, such as a clone or a new git worktree, is not approved yet, and agents get nothing from it. Look at it, then run in your terminal, in its folder:

```sh
flowkit allow
flowkit sync
```

`sync` installs the extensions the project names. Their code stays unapproved until you run `flowkit approve <id>`.

## What you approve

Five things need a person. Such a command works only in an interactive terminal, shows exactly what it is about to allow, and goes on when you type `yes`. An agent that needs one of them tells you the command.

| You approve | With | It means | Withdraw with |
|---|---|---|---|
| a project | `init`, `allow` | Agents may read the texts of this folder through FlowKit, on this machine | `revoke` |
| code | `install`, `approve <id>`, `approve --path <folder>` | Agents may run the operations of this extension as programs on your computer, with your rights, and you may start its [programs](#programs-of-extensions) | `unapprove` |
| an outside path | `allow-path <path>` | This project may use a folder or file outside it | `revoke-path <path>` |
| a [secret](#secrets) for code | `allow-secret <instance> <need>` | The code of this instance may use one key or file | `revoke-secret <instance> <need>` |
| an external service | `config search.external true` | Texts of your notes may be sent to the embedding service you configured | `config search.external false` |

`set-secret`, `config`, `sync`, `upgrade`, `uninstall` and `fetch-model`, which downloads the models for [search by meaning](install.md#semantic-search), work only in your terminal too. So do `run`, `service-enable` and `service-disable`, but these ask nothing: starting a program by hand is your consent.

An approval holds for one user on one machine and is never stored in the project. Code approval belongs to the exact files that were installed. A working folder is approved once, and later changes in it run without another question.

Everything else is a matter between you and the agent. By default it does what can be undone inside an instance by itself and asks before the rest; [local rules](#settings-and-local-rules) shift this line for an instance.

## Extensions

**Install** in your terminal, once for all your projects. The source is a folder, `git+<url>[@ref][#folder]`, or `bundled:<id>` for one that comes with FlowKit.

<!-- run -->
```sh
flowkit install ~/flowkit/examples/extensions/reading-list
```

<!-- output -->
```
Install this extension for all your projects and let agents run its operations as programs on this computer:
  extension: reading-list@1.0.0
  description: Keep a queue of things to read and turn each into a short summary
  source: /home/you/flowkit/examples/extensions/reading-list
  digest: 8b3d1a0599bb3c30113a0741754fb74492ab1e44da125791ebda6592fc738a4d
  operations:
    next (operations/next.py): Return the item that is being read, or start the next waiting one, by priority and then in order
  programs, which only you start:
    board (python3 programs/board.py): A page in the browser with the works and the queue

Type yes to go on: yes
```

**Connect** it to a folder of the project. An agent may do this after you agreed.

<!-- run -->
```sh
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
```

<!-- output -->
```
address: robotics.reading
path: robotics/reading
extension: reading-list@1.0.0
reconnected: false
initialize: robotics.reading.initialize
```

`flowkit.yaml` now names the version and its source, so that `sync` can restore it elsewhere. For that a folder has to be found from the project: one inside it, or one that you gave to `install` as a relative path, is recorded relative to the project. Any other folder is recorded as an absolute path and exists only on your machine; `status` and `sync` then name the extension under `source_hint`. Install from git what you want to share.

**Disconnect** removes the instance from the project. The folder with notes, map, state and rules stays, and connecting it again picks everything up.

**Upgrade** in your terminal. Install the new version first; projects stay on theirs until you switch them.

<!-- run -->
```sh
cp -r ~/flowkit/examples/extensions/reading-list ~/reading-list
sed -i 's/^version: .*/version: 1.1.0/' ~/reading-list/extension.yaml
flowkit install ~/reading-list
flowkit upgrade reading-list
```

<!-- output -->
```
extension: reading-list
from: 1.0.0
to: 1.1.0
status: upgraded
instances:
- instance: robotics.reading
  migrated: false
replacements_to_review: []
code_approved: true
```

If the new version has to convert the state, it does so now, for all instances of the project or for none. `replacements_to_review` in the answer names the texts that you replaced locally and that changed in the new version. `flowkit upgrade reading-list --to 1.0.0` goes back to a version that is still installed.

`flowkit extensions` lists what is installed, what this project uses and what comes with FlowKit. `flowkit uninstall <id>@<version>` removes a version for all projects.

**Try an extension from a folder** without installing it. This is working mode: FlowKit reads the folder as it is at any moment, so every edit counts at once.

<!-- run -->
```sh
cp -r ~/flowkit/examples/extensions/minimal naming
flowkit connect ./naming names
```

<!-- output -->
```
address: names
path: names
extension: minimal@1.0.0
reconnected: false
working: true
```

A folder outside the project, and any folder with operations, first needs `flowkit approve --path <folder>` in your terminal. To switch a project between an installed version and a folder, edit the entry of the extension in [`flowkit.yaml`](reference/formats.md#flowkityaml).

<!-- run -->
```sh
flowkit disconnect names
```

<!-- output -->
```
address: names
path: names
connected: false
extension_removed: minimal
```

## Secrets

A secret is a file with a name: an API key, a password, an SSH key, a login file. FlowKit looks for it in two folders, in this order:

| Folder | For |
|---|---|
| `.secrets/` in the root of the project | This project |
| `~/.config/flowkit/secrets/` | All your projects |

If you already have a `.secrets/` folder, FlowKit uses it as it is, whether git follows it or not. If FlowKit creates it, it also adds it to `.gitignore`. Nothing in it becomes a note, is searched or shown to an agent.

An extension says which secrets its operations and programs need. The example signs texts with a key:

<!-- run -->
```sh
flowkit install ~/flowkit/examples/extensions/signature
flowkit connect signature signature
flowkit secrets signature
```

<!-- output -->
```
needs:
- instance: signature
  need: signing-key
  description: The key that the service gave for checking signatures
  as: value
  required: true
  secret: signing-key
  store: missing
  granted: false
  operations:
  - sign
  problem: unbound
  command: flowkit set-secret signing-key && flowkit allow-secret signature signing-key
```

Run the two commands in your terminal. The first asks for the value and does not show what you type; `--from-file <path>` copies a file instead, `--user` stores it for all your projects.

```sh
flowkit set-secret signing-key
```

<!-- setup
printf 'made-up-key' > ~/key
flowkit set-secret signing-key --from-file ~/key
-->

<!-- run -->
```sh
flowkit allow-secret signature signing-key
```

<!-- output -->
```
Give a secret to the code of an extension:
  project: /home/you/wiki
  instance: signature (signature)
  extension: signature@1.0.0
...
  need: signing-key: The key that the service gave for checking signatures
  secret: signing-key
  store: project (/home/you/wiki/.secrets/signing-key)
  given as: its text, in FLOWKIT_SECRET_SIGNING_KEY
  operations that receive it:
    sign: Return the HMAC-SHA256 signature of a text

Type yes to go on: yes
```

Now an agent can call the operation, and only the program of this operation gets the key:

<!-- run -->
```sh
flowkit call signature sign '{text: "Оплачено"}' --request-id first
```

<!-- output -->
```
signature: 88a65ab1ef9168761fe41184a7cceb643460bc19f8ab8036deea06734aa06432
```

**Another name.** Without an entry the secret has the name of the need. If yours is called differently, or two instances use different accounts, write the name into `instance.yaml`: `secrets: {signing-key: service/second-account}`. An agent may do that; it allows nothing by itself.

**When you are asked again.** What you allowed holds on this machine for this instance until the name, the folder it is found in, the extension or the list of operations and programs that get the secret changes. A new value under the same name and a new version with the same list need no new answer.

**Other programs.** `flowkit secrets --path <name>` gives an agent the path of a file, so that it can run `ssh -i <path>` without reading the key. Notes name a secret and never contain it.

**What this does not protect from.** FlowKit replaces the exact text of a secret in the answer of an operation by `[secret]`. It cannot stop code you allowed from writing the secret into a file or sending it away, and any program that runs with your rights, a shell of an agent too, can read the files. Allow a secret only for code you trust.

<!-- setup
flowkit disconnect signature
-->

## Programs of extensions

An extension can bring a program that keeps running, such as a page that shows your tasks. You start it yourself; agents only see that it exists. The reading list has one:

<!-- run -->
```sh
flowkit programs robotics.reading
```

<!-- output -->
```
programs:
- instance: robotics.reading
  program: board
  description: A page in the browser with the works and the queue
  url: http://127.0.0.1:8321/
  running: []
  service: false
  start: flowkit run robotics.reading board
```

In your terminal:

```sh
flowkit run robotics.reading board
flowkit run robotics.reading board -- --port 9000    # what follows -- goes to the program
```

It runs until you press Ctrl-C. Meanwhile `programs` shows since when it runs, and a second start is refused unless the extension allows several.

**Keep it running.** `flowkit service-enable robotics.reading board` hands it to the service manager of your system, which starts it now and with each of your sessions, and again after a crash. The answer names the unit and the command that shows its log. `flowkit service-disable robotics.reading board` ends that. FlowKit knows systemd; elsewhere the command says so, and you use `flowkit run`. The unit holds no secret: the program gets it at each start.

**What it does in the project** goes through the same commands as the work of an agent, under a name of its own, `program:robotics.reading.board`. So its notes are registered, its changes are merged field by field, and [the sessions bound to them](#which-session-hears-of-what) hear of them.

**Schedules** are not part of extensions. Code that you run on a schedule of your own uses the `flowkit` command like an agent without a plugin, with a `--session` key of its own.

## Instances inside instances

An instance may lie inside another. Its address is made of the names around it:

<!-- run -->
```sh
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
flowkit status
```

<!-- output -->
```
- address: robotics.arm
  path: robotics/arm
  extension: core@1.0.0
  description: 'Манипулятор: прошивка и расчёты'
```

- A nested instance has its own map, state and rules. Rules are not inherited.
- An instance in the root folder of the project, here `wiki`, does not appear in the addresses of the others.
- `--name` gives another name than the folder has.
- Make a folder an instance when it needs its own rules, state or method. Otherwise a described folder in the map of its parent is enough.

When a folder with registered notes becomes an instance, its notes move to the new map with their names, editions and links. `flowkit disconnect <address> --merge-into-parent` gives them back.

An address changes when the instance gets another name or when an instance around it is connected or disconnected. References to the old address then lead nowhere. `flowkit problems --all` names them under `lost_addresses` with the command that corrects links, works and routes in the whole project: `flowkit relink <old> <new>`. After you moved the folder of an instance, `flowkit status` gives the commands that connect it at its new place.

## What an agent sees

A session gets texts in three steps, each only once, so nothing is repeated in a long conversation.

| Step | What it gets |
|---|---|
| `flowkit open` | How to work with FlowKit, what to decide alone and what to ask, the description and instructions of the project, its instances, active works, and what needs attention |
| `flowkit open robotics.arm` | The description and rules of the instance, facts about the code it works on, its folders, skills, works and notices |
| `flowkit open robotics.reading.read` | The instructions of one skill together with your local rules, the brief, the form of the result and the operations it may call |

With a plugin the first step happens by itself when a session starts. You can read exactly what an agent gets by running the same command; `--full` includes the texts your terminal has already been shown.

<!-- run -->
```sh
flowkit open robotics.arm --full
```

<!-- output -->
```
# robotics.arm

Extension: core@1.0.0
Folder: `/home/you/wiki/robotics/arm`
Lies inside: `robotics`. Their rules do not apply here.

Манипулятор: прошивка и расчёты
...
- `robotics.arm.frame` — Turn a short request into a full brief without starting the job
```

To call a skill, ask for it in words: "прочитай спецификацию DDS и сделай конспект". With a plugin you can also name it: `/flowkit:flowkit robotics.reading.read` in Claude Code, `$flowkit robotics.reading.read` in Codex.

Texts for every session of the project, such as its language, go into `instructions` in `flowkit.yaml`. If an instance works on code that lies elsewhere, name the folder and the rules file of the repository under `project` in its [`instance.yaml`](reference/formats.md#instanceyaml).

## Notes

A note is an ordinary file, usually Markdown, in an ordinary folder. It has no header. What FlowKit knows about it is in `map.yaml` of the instance: a permanent name (`id`), a type, one line about its content, links, the edition and a checksum.

<!-- file: robotics/обзоры/Обзор DDS.md -->
```markdown
# Обзор DDS

DDS передаёт сообщения без брокера. Задержка зависит от настроек QoS.
```

<!-- file: robotics/arm/решения/Бюджет задержки.md -->
```markdown
# Бюджет задержки

На обмен сообщениями отводим 4 мс, см. [обзор](<../../обзоры/Обзор DDS.md>).
```

<!-- run -->
```sh
flowkit describe robotics обзоры --about "Обзоры технологий"
flowkit describe robotics.arm решения --about "Принятые решения и их причины"
flowkit register robotics "обзоры/Обзор DDS.md" --about "От чего зависит задержка в DDS"
flowkit register robotics.arm "решения/Бюджет задержки.md" --about "Сколько времени отводим на обмен"
```

<!-- output -->
```
  id: бюджет-задержки
  type: note
  about: Сколько времени отводим на обмен
  edition: 1
  unlinked_prose:
  - target: robotics:обзор-dds
    link: ../../обзоры/Обзор DDS.md
    line: 3
```

A folder can be registered at once, for example when you bring in notes you already have: `flowkit register robotics обзоры` takes every file below it that nothing ignores, `flowkit register robotics .` the whole instance. The answer counts them and names only those that need attention. Notes that somebody else has edited are counted, not accepted.

With a plugin the edits an agent makes with its editing tools are registered by themselves, in folders where notes are kept.

**Links.** The prose has an ordinary link to the file. The map records what the link means. FlowKit never invents a meaning; it only points out links that have none, as above.

<!-- run -->
```sh
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds@1
```

A note is named `id` inside its instance and `address:id` from another one, anywhere in the same project. `flowkit types robotics.arm` lists the relations and note types with their meanings. `flowkit links robotics обзор-dds` shows both directions.

**Editions.** Every registered change raises the edition of a note. A link follows the current edition unless it names one, as `@1` does here. FlowKit keeps the text of an old edition in `archive/` while something names it. Other history is the business of git.

**Your own edits.** Edit notes with any editor. The next session that enters the instance sees the change, shows you the difference and asks: accept it, revert it, or leave it as it is. Files with a [change rule](#react-to-changes-and-answer-in-a-file) are the exception: there your edit is expected.

<!-- run -->
```sh
echo "Проверено на CycloneDDS." >> "robotics/обзоры/Обзор DDS.md"
flowkit check robotics --session tomorrow
flowkit accept robotics обзор-dds --session tomorrow
```

<!-- output -->
```
- instance: robotics
  unchanged: 0
  changed:
  - path: обзоры/Обзор DDS.md
    id: обзор-dds
    outside: true
...
- status: accepted
  path: обзоры/Обзор DDS.md
  id: обзор-dds
...
  edition: 2
  dependents:
  - note: robotics.arm:бюджет-задержки
    relation: based_on
    pinned: 1
```

The decision relied on the first edition, so `robotics.arm` gets a notice. Every session that enters it sees the notice until somebody has checked the note and confirmed it with `--ack`.

<!-- run -->
```sh
flowkit notices robotics.arm
flowkit notices robotics.arm --ack
```

<!-- output -->
```
  text: '`robotics:обзор-dds` changed, edition 1 → 2; `бюджет-задержки` relies on it'
```

**Moving and deleting.** Move or rename files as you like, into another instance too. A file moved without other changes keeps its id, edition and links. A missing file is reported and the agent asks you; `revert` restores the last registered text, `forget` drops the note from the map and refuses while something refers to it.

**Order.** `flowkit problems --all` lists links that lead nowhere, notes without any link, files that are not registered and folders without a description. `flowkit ignore <instance> --add "build/**"` keeps files that are no notes out of these lists.

## Works

A work is a record of something started that has to be finished: a discussion, a calculation, a feature. It says what the question is, what is going on now, what is open and what came out, so that another session can continue.

<!-- run -->
```sh
flowkit set robotics.arm works.контур title="Контур управления за 10 мс"
flowkit set robotics.arm works.часы title="Проверить часы" parent=контур
flowkit set robotics.arm works.расчёт title="Расчёт задержки" parent=контур after=[часы] materials+=бюджет-задержки
```

`parent` puts a work under another one. `after` makes it wait. Beyond that the order in the list is the queue, `flowkit move` changes it, and `urgent=true` puts a work ahead.

<!-- run: fails -->
```sh
flowkit set robotics.arm works.расчёт status=active
```

<!-- output -->
```
error:
  code: blocked
  message: расчёт has to wait for часы.
```

A work is `open`, `active` or `paused` and ends as `done` or `cancelled`. An agent closes a finished work itself, and asks you before it cancels one.

<!-- run -->
```sh
flowkit set robotics.arm works.часы status=done outcome="Часы монотонны"
flowkit set robotics.arm works.расчёт status=active now="Сравниваю две оценки"
flowkit state robotics.arm
```

<!-- output -->
```
state:
  works:
    контур:
      title: Контур управления за 10 мс
      status: open
      done:
        часы: Часы монотонны
      updated: '2026-12-31'
    расчёт:
      title: Расчёт задержки
      parent: контур
      after:
      - часы
      status: active
      now: Сравниваю две оценки
      materials:
      - бюджет-задержки
      updated: '2026-12-31'
```

A closed work moves to `archive/works.yaml` with the editions of its materials, and its parent keeps one line about it. `flowkit reopen robotics.arm works.часы` brings it back. An extension may have other kinds of state next to works, such as the reading queue of the example.

## Search

<!-- run -->
```sh
flowkit search robotics.arm "задержки сообщений" --project
```

<!-- output -->
```
- ref: robotics:обзор-dds
  edition: 2
  path: robotics/обзоры/Обзор DDS.md
```

Search by words always works, for Russian and English word forms. Search by meaning is [an optional part](install.md#semantic-search). Matches in words count more the more of your query they cover; a rare name or identifier always counts fully. With an instance only its notes are searched, without one, as in `flowkit search "задержки сообщений"`, those of the whole project. `--tree robotics` adds the instances inside it, `--project` takes all that the instance may see, `--type` and `--folder` narrow it, `--depth 1` adds notes one link away, `--archive` adds closed works.

One question may be asked in several ways at once. Notes that several of them find rise, and `formulations` tells which ones found a note. This helps more than anything else when you do not remember the words of a note, so agents are told to do it always:

```sh
flowkit search robotics.arm "почему рука дёргается" --also "джиттер управления" "control loop jitter"
```

The first five results show their `links`: which notes they rest on or are used by, and what each is about. The answer is often there. `--careful` reads the best results once more with [a model of its own](install.md#semantic-search), which takes seconds.

## React to changes and answer in a file

A change rule says what happens when a file changes. Set it for a folder or a note; an extension can set it for a type of notes. The rule closest to the file wins.

| Rule | Effect |
|---|---|
| `notify` | The agent gets the difference |
| `{hint: <text>}` | The agent gets the difference and this advice |
| `{operation: <name>}` | An operation of the extension runs |

A hint or an operation can also have `urgent: true`. The agent is then told to handle the change now; without it, to tell you in a line and go on with its task.

<!-- run -->
```sh
flowkit describe robotics.arm решения --on-change '{hint: "Проверь расчёты, которые опираются на это решение."}'
```

You can use this to answer an agent in a file: it writes questions into a note with a rule, you write your answers under them and save. In Claude Code this wakes the agent while its session is open. In any environment an agent can wait by itself:

```sh
flowkit wait robotics.arm бюджет-задержки --timeout 600
```

It returns when the file is saved:

````
`robotics.arm:бюджет-задержки` (решения/Бюджет задержки.md) changed. It is registered as edition 2.

```diff
--- registered/решения/Бюджет задержки.md
+++ current/решения/Бюджет задержки.md
@@ -1,3 +1,4 @@
 # Бюджет задержки
 
 На обмен сообщениями отводим 4 мс, см. [обзор](<../../обзоры/Обзор DDS.md>).
+Запас 3 мс.
```

Проверь расчёты, которые опираются на это решение.
````

Without an open session nothing happens until the next one enters the instance; it then sees the change. FlowKit has no process in the background.

## Which session hears of what

You can work on several subjects in one project at the same time. A session is told nothing by itself; opening an instance, reading and searching do not change that. Only three things bind it:

| Bound by | It hears of |
|---|---|
| `follow <instance>`. Say "work with my mail" and the agent runs it | Changes of files with a change rule, new files in folders with one, and works that somebody else creates, changes or closes |
| Carrying a work: it was the last to make it `active` | Changes of this work and of the notes among its materials |
| Having written a note with a change rule | Your answer in it |

The answer of `follow` shows all three:

<!-- run -->
```sh
flowkit follow robotics.reading
```

<!-- output -->
```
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

"Somebody else" is you, a program or another session, never the session itself. Two sessions bound to the same thing both hear of it, each once.

`flowkit follow` without an instance shows what a session is bound to. `unfollow <instance>` ends all of it for that instance. Carrying a work ends when the work closes or is no longer active, or when another session makes it active. A session that was not used for 30 days is forgotten.

What nobody is bound to is not lost: the entry of the instance shows changed and new files, notices and works to whoever opens it. Reports for bound sessions are kept for a day.

How the news arrives depends on [the environment](install.md#what-each-environment-can-do). Where nothing can wake the agent, it calls `flowkit wait <instance>` for the next event there, or `flowkit wait` for any it is bound to.

## Settings and local rules

A setting is a choice the author of an extension left to you:

<!-- run -->
```sh
flowkit settings robotics.reading
flowkit settings robotics.reading length short
```

<!-- output -->
```
settings:
  length:
    defaults:
      read: normal
```

Everything else is in `instance.yaml`. You can add rules for all skills or for one, replace a named part of a skill, switch a skill or a part of the state off, attach a skill of another extension, add note types of your own, and choose which other extensions are visible.

<!-- file: robotics/reading/instance.yaml -->
```yaml
format: 1
extension: reading-list
description: Что прочитать по робототехнике
rules: Пиши конспекты по-русски.
settings:
  length: short
skills:
  read:
    add: Указывай страницу для каждой цифры.
    replace:
      summary_form: {text: "Три предложения: ответ, основание, чего не хватает."}
  frame: false
```

<!-- run -->
```sh
flowkit rules robotics.reading --check
flowkit rules robotics.reading
```

<!-- output -->
```
valid: true
problems: []
...
skills:
  frame:
    enabled: false
    from: instance.yaml
```

`--check` lists everything wrong in the file. Without it `rules` shows what is in effect and where each part comes from. An agent changes this file only after you agreed.

When texts disagree, the later one wins: the instructions of the extension, then the rules of the instance and of its repository, then the instructions given with one assignment. What a skill takes and returns, the meaning of types and relations, and the code of operations cannot be changed here. That is what makes a skill the same for everyone who calls it. All fields: [`instance.yaml`](reference/formats.md#instanceyaml).

Rules can also move the line between what an agent decides and what it asks, for example `rules: Закрывать работы только после моего согласия.` They cannot give away what only a person may approve.

## Use a method once

Every installed extension can be used without connecting it. Ask for it in words, or name it:

<!-- run -->
```sh
flowkit open ext:reading-list.read --from robotics.arm --inputs '{source: "https://www.omg.org/spec/DDS/", question: "От чего зависит задержка?"}'
```

<!-- output -->
```
# ext:reading-list.read
```

There is no folder, map or state behind such a call, and settings have the defaults of the extension. The agent keeps the result where it works. `--from` names the instance it works in.

## Subagents

Ask the agent to give a part of the work to a subagent. It then creates an assignment: a skill and a filled brief. FlowKit gives the executor the texts it needs and checks the form of the result.

<!-- run -->
```sh
flowkit assignments.create robotics.reading.read \
  --inputs '{source: "https://www.omg.org/spec/DDS/", question: "От чего зависит задержка?"}' \
  --instructions "Только раздел про QoS." --delegate --request-id read-dds
```

<!-- output -->
```
address: robotics.reading.read
instance: robotics.reading
extension: reading-list@1.1.0
instructions: Только раздел про QoS.
...
status: open
```

The agent puts the id from the answer into the task of the subagent. The first other session that opens the assignment, with `flowkit open --assignment <id>`, becomes its executor; a later one is refused with `assignment_claimed`. The id is a secret between the two. An environment that knows the session key of the executor in advance can name it with `--child-session` instead.

The executor works and sends the result with `assignments.complete`; `assignments.get` shows it to the one who asked. If the brief is unusable the executor says so with `assignments.problem` instead of guessing. FlowKit starts no agents itself: that is up to the environment.

## Several sessions and git branches

Several agents, in different environments too, can work in one project at the same time. Changes are made field by field, so different works and different fields never collide. When a session sets a field that another one has changed meanwhile, it gets `field_changed` with the current value and decides again. A work that is open elsewhere is marked "also open in another session"; nothing is locked. What one session does reaches another only if that one is [bound to it](#which-session-hears-of-what).

Every session has a key by which FlowKit knows what it has already been told. The plugins take care of it. On the command line agents pass `--session <key>`; [Commands](reference/commands.md#session-keys) has the details.

A git branch or worktree carries its own notes, maps and state. When branches are merged, git lets FlowKit merge maps and state by entry and field:

<!-- run -->
```sh
git add -A && git commit -qm "Start"
git switch -qc idea
flowkit set robotics.arm works.расчёт now="Считаю худший случай"
flowkit set robotics.arm works.запас title="Нужен ли запас?"
git commit -qam "Idea"
git switch -q main 2>/dev/null || git switch -q master
flowkit set robotics.arm works.расчёт question="Укладываемся ли в 10 мс?"
git commit -qam "Question"
git merge -q idea -m "Merge idea"
flowkit state robotics.arm
```

<!-- output -->
```
    расчёт:
      title: Расчёт задержки
      parent: контур
      after:
      - часы
      status: active
      question: Укладываемся ли в 10 мс?
      now: Считаю худший случай
```

If both sides changed the same field, git reports a conflict in the file and FlowKit names the field with both values. The file is complete and has our value. Set the field to what is right with `flowkit set`, then `git add` the file and commit.

`init` sets this up. In a clone, run `flowkit setup-git` once: git does not copy such settings, and `status` reminds you. The driver runs `flowkit`, so the program must be on `PATH` where you merge.

## When something is broken

Start with `flowkit status`. A broken instance is switched off alone, with the reason; the others keep working.

<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: core
description: "Манипулятор: прошивка и расчёты"
rules: {file: rules.md}
skils: {frame: false}
```

<!-- run -->
```sh
flowkit status
flowkit rules robotics.arm --check
```

<!-- output -->
```
broken:
- address: robotics.arm
...
valid: false
problems:
- code: invalid_fields
  message: 'Invalid fields in robotics/arm/instance.yaml: unknown skils.'
...
- code: missing_file
```

| What you see | What to do |
|---|---|
| `project_not_approved` | Look at the project, then run `flowkit allow` in its folder |
| `code_not_approved` | Run the `flowkit approve` command from the message |
| `sync` fails for a `source_hint` | The project names a folder of another machine. Write a path relative to the project or a `git+` address into `flowkit.yaml` |
| `secret_missing`, `secret_not_granted` | Run the command from the message, see [Secrets](#secrets) |
| `extension_not_installed` | `flowkit sync`, or `flowkit install <source>` when the project does not name the source |
| `path_not_approved` | Run the `flowkit allow-path` command from the message, or correct the path |
| A broken instance with `invalid_…` or `missing_file` | `flowkit rules <address> --check` lists everything to correct |
| `unresolved_merge` | A map or state file has conflict markers of git. The message names the two ways to finish the merge |
| Links or works point to an old address | `flowkit problems --all`, then the `relink` command it names |
| Files listed under `claimed_twice` | Two maps have the same file. The entry names the command that settles it |
| A note is not found, or a search says that chunks are waiting | `flowkit index sync`, then `flowkit index rebuild` |
| An agent does not know what it was told before | Start a new session, or tell it to run `flowkit reset` and `flowkit open` |

`.flowkit/` holds only what this machine remembers: which texts sessions received, assignments, notices, copies for `revert` and the search index. Do not delete it while a session is working. Without it notes, maps and state are intact, but sessions get all texts again, assignments and notices are lost, and a note that was edited before the next `flowkit check` cannot be reverted.
