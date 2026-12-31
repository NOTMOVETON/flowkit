# Concepts

FlowKit keeps apart two things that usually end up in one prompt: how a kind of work is done, and what is known and going on in one particular case.

- An **extension** is a method. It holds skills, instructions, descriptions of note types and, if needed, code. It holds nothing about you.
- An **instance** is an extension applied to one case. It is a folder of your project with notes, a map, state and local rules. It holds all the data.

One extension can have many instances, and an instance keeps its data when the method gets a new version.

## The parts

```
 agent environment      Claude Code, Codex, a shell
        │
 wrapper                plugin: tools and hooks   │   command line
        │
 kernel                 one table of commands
        │        ┌──────────────┼───────────────┐
        │     context        storage          state, search, operations
        │
 extensions             Core, installed ones, working folders      (per user)
        │
 project                flowkit.yaml                               (in git)
   ├─ instance          instance.yaml, map.yaml, notes, state/, archive/
   └─ instance
       └─ instance
```

## Words

| Word | Meaning |
|---|---|
| kernel | The mechanisms of FlowKit: commands, storage, search, checks |
| wrapper | A thin layer between the kernel and an agent environment. The command line does the same without a plugin |
| extension | A method: skills, instructions, code, descriptions of types. No user data |
| Core | The extension that comes with FlowKit and is available in every project |
| project | A folder with `flowkit.yaml`. Links and search do not cross its border |
| instance | An extension applied to one case: a folder with a map, notes, state and local rules |
| address | The place of an instance by nesting, such as `robotics.arm` |
| skill | What an agent opens to get one kind of result: a description, inputs, a result, an instruction |
| brief | The single input of a skill. Only its main field is required |
| setting | A value taken from the brief, else from the instance, else from the extension |
| operation | Code of an extension, run only through a command |
| program | Code of an extension that keeps running, such as a web page. Only a person starts it |
| type, relation | Descriptions of kinds of notes and of what a link between notes means |
| note | An ordinary file in the folder of an instance, without a header |
| map | `map.yaml`: folders with descriptions, and files with id, type, links and edition |
| edition | The number of a registered version of a note |
| state | The memory of how the work goes, in parts that the extension declares |
| work | A record in the state: what is done, where it stands, what is open, what came out |
| archive | Closed works, and old editions that something still names |
| local rules | How an instance changes the behaviour of its extension for itself |
| change rule | What happens when a certain file changes (`on_change`) |
| session | One conversation of an agent with a project, known by its key |
| binding | What makes events reach a session: it follows an instance, carries a work, or wrote a note with a change rule |
| assignment | A task that one agent hands to another |
| secret | A file with a name, such as a key or a login file, that only the code of an extension gets and no agent sees |
| working mode | An extension read directly from its folder while you develop it |

A process is not a thing of its own. It consists of the skills, what each needs as input, and a text about their order that agents get when they enter the instance.

## Where things live

In the project, all in git except `.flowkit/` and, unless you decide otherwise, `.secrets/`:

```
wiki/
  flowkit.yaml            extensions with versions, connected instances
  robotics/               an instance
    instance.yaml         extension, description, settings, local rules
    map.yaml              what FlowKit knows about folders and notes
    обзоры/Обзор DDS.md   notes, in folders of your choice
    state/works.yaml      live works
    archive/              closed works and named old editions
    arm/                  a nested instance, address robotics.arm
  .secrets/               keys and login files for code, if there are any
  .flowkit/               memory of this machine: sessions, copies, search index
```

Per user, outside any project:

| Folder | Content |
|---|---|
| `~/.config/flowkit/` | `config.yaml` with your settings, `secrets/` for all your projects, and `approvals/` |
| `~/.local/share/flowkit/` | Installed extensions, and which project each session works in |
| `~/.cache/flowkit/` | Downloaded search models |

The XDG variables move these folders. `FLOWKIT_HOME` replaces all three with `config`, `data` and `cache` in one place. The files are described in [File formats](reference/formats.md).

## The path of one task

```
 session starts ──► project entry        instances, active works, what needs attention
       │
 you ask for something
       │
 instance entry                          rules, folders, skills, notices
       │
 skill + brief ───► instruction          extension text + local rules + form of the result
       │
 the agent works                         reads and edits notes as files,
       │                                 registers and links them,
       │                                 keeps the work current with `set`,
       │                                 runs code of the extension with `call`
       │
 result ──► work closed                  outcome and editions go to the archive
```

A session that ends in the middle loses little: the next one sees the work, the question, what was going on and what is open.

FlowKit remembers what each session has received and does not repeat it. It does not cut a skill to make it fit: a section is given whole or named as left out.

## The rules it stands on

**A skill is fixed outside and free inside.** Its name, inputs and result are the same everywhere, so any caller can rely on them. Inside, an instance may add rules, replace named parts, attach other skills, choose settings or switch things off.

**Everything an extension does goes through a command.** Agents edit notes and code directly, as files. They never run scripts of an extension and never edit maps and state by hand.

**Who decides.**

| The agent does by itself | The agent asks first | Only a person can do |
|---|---|---|
| What can be undone inside an instance: edit, register and link notes, keep the state, create works, close finished ones, choose a skill, use another extension once | Accept or revert a text changed outside the session, handle a missing file, delete notes or archive, cancel a work, change rules, settings, layout or visible extensions, connect or disconnect, start a big job from a short request | Approve a project or code, start a [program](using.md#programs-of-extensions), store a [secret](using.md#secrets) or give it to code, let texts go to an external service, download a search model, use a path outside the project |

The first two columns are the default from Core, and an instance can move things between them. The third is enforced by the kernel.

**Meaning is stated, not guessed.** FlowKit notices changed files, links in prose and lost references. It does not invent what a link means or decide whether your edit was intended.

**Nothing runs in the background unless you start it.** Changes are found when an instance is entered, when a note is read and when somebody waits for them. A plugin only makes the same things happen sooner. Programs of extensions run when you start them.

**A session hears only of what it is bound to.** Work on one subject is not disturbed by events of another. See [Which session hears of what](using.md#which-session-hears-of-what).

**An instance fails alone.** If an extension is missing or a file is wrong, that instance is switched off with the reason, and the others go on.

**Every part can be replaced.** Search methods, embedders, kinds of state, sources of extensions and wrappers are registered behind small interfaces. See [Architecture](architecture.md).

The reasons behind these rules are recorded, in Russian, in [the design decisions](design/decisions.md).
