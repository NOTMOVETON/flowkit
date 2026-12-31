# Which word does FlowKit use for what?

One word stands for one thing, in the documents, the texts for agents, the commands and their answers. The tables give each word, what it means, the Russian word that the [design decisions](../index.md), which are in Russian, use for it, and the note that draws its line.

## Changes and sessions

| Word | What it is | Russian | More |
|---|---|---|---|
| binding | what makes events reach a session: it follows an instance, carries a work or wrote a note with a change rule | привязка | [binding](binding.md) |
| change rule | what happens when a certain file changes (`on_change`) | хук на изменение | [change rule](change-rule.md) |
| event | something that happened to a note, a file or a work, told once to the sessions bound to it | событие | [events](../contracts/events.md) |
| notice | the mark that a note which others rely on has a new edition; it stays until somebody confirms it | уведомление | [dependents](../contracts/dependents.md) |
| registration | FlowKit taking note of a new or changed file: a new edition and an updated map (`register`, `accept`) | регистрация правки | [registration](../contracts/registration.md) |
| session | one conversation of an agent with a project, known by its key | сессия | [session](session.md) |

## Notes

| Word | What it is | Russian | More |
|---|---|---|---|
| edition | the number of a registered version of a note | редакция | [edition](edition.md) |
| link | a connection from one note to another: written in the text, and recorded in the map with its meaning | ссылка | [link](link.md) |
| map | `map.yaml` of an instance: folders with descriptions, and files with id, type, links and edition | карта | [map.yaml](../contracts/map-yaml.md) |
| note | an ordinary file of an instance that the map records, without a header | заметка | [note](note.md) |
| relation | what a link between two notes means, such as `based_on` | связь | [link](link.md) |
| type | the description of a kind of note: what it is and when to create it | тип | [note types](../scenarios/define-note-types.md) |

## Parts of FlowKit

| Word | What it is | Russian | More |
|---|---|---|---|
| Core | the extension that comes with FlowKit and is available in every project | Core | [kernel, wrapper, Core](kernel-wrapper-core.md) |
| extension | a method: skills, instructions, code, descriptions of types; no user data | расширение | [extension and instance](extension-and-instance.md) |
| kernel | the mechanisms of FlowKit: commands, storage, search, checks | ядро | [kernel, wrapper, Core](kernel-wrapper-core.md) |
| working mode | an extension read directly from its folder while it is developed | рабочий режим | [working mode](working-mode.md) |
| wrapper | a thin layer between the kernel and an agent environment: the command line or a plugin | обёртка | [kernel, wrapper, Core](kernel-wrapper-core.md) |

## Projects and instances

| Word | What it is | Russian | More |
|---|---|---|---|
| address | the place of an instance by nesting, such as `robotics.arm` | адрес | [addresses](../contracts/addresses.md) |
| approval | what a person has allowed on this machine: a project, code, a path, a secret, an external service, a service | разрешение | [approvals](../contracts/approvals.md) |
| instance | an extension applied to one case: a folder with a map, notes, state and local rules | экземпляр | [extension and instance](extension-and-instance.md) |
| local rules | how an instance changes the behaviour of its extension for itself | местные правила | [local rules](../contracts/local-rules.md) |
| project | a folder with `flowkit.yaml`; links and search do not cross its border | проект | [project](project.md) |

## Skills and code

| Word | What it is | Russian | More |
|---|---|---|---|
| assignment | a job that one session hands to another, with a checked result | поручение | [assignment](assignment.md) |
| brief | the single input of a skill; only its main field is required | постановка | [brief](brief.md) |
| contract | a file that describes what goes into a skill or an operation and what comes out, or one record of the state. A note in `docs/contracts` is called a contract too: it says what FlowKit guarantees | описание входов и результатов; контракт | [contract files](../contracts/contract-files.md) |
| operation | code of an extension that answers one call, run only through a command | операция | [operation or program](operation-and-program.md) |
| program | code of an extension that keeps running, such as a web page; only a person starts it | программа | [operation or program](operation-and-program.md) |
| secret | a file with a name, such as a key or a login file, that code of an extension gets and no agent is shown | секрет | [secret](secret.md) |
| setting | a value taken from the brief, else from the instance, else from the extension | настройка | [brief](brief.md) |
| skill | what an agent opens to get one kind of result: a description, inputs, a result, an instruction | навык | [skill](skill.md) |

## State

| Word | What it is | Russian | More |
|---|---|---|---|
| archive | closed works, and old editions of notes that something still names | архив | [works](../contracts/works.md), [edition](edition.md) |
| state | the memory of how the work goes, in parts that the extension declares | состояние | [state](state.md) |
| work | a record in the state of something started that has to be finished | работа | [work](work.md) |

## Words that are not used

| Not this | In Russian | Say instead |
|---|---|---|
| space | пространство | instance; an instance inside another one is a [nested instance](nested-instance.md) |
| roadmap | дорожная карта, роадмапа | [works](work.md), ordered with `parent` and `after` |
| collection of notes | коллекция заметок | the notes of an instance, or a folder of them |
| process, as a thing | процесс | the [skills](skill.md), what each needs as input, and the text about their order that an agent gets when it enters the instance |

"Version" is said of an extension and of FlowKit; the number of a note is its edition. "Hook" is the word of agent environments for code they call at their events; what FlowKit does on a changed file is a change rule.
