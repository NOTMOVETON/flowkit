# Where do I find the answer to my question about FlowKit?

Each note answers one question, and its title is that question. Find yourself below, read what stands under "Read first", and then open only the note whose question is yours. The [README](../README.md) shows FlowKit in five minutes.

| You | Go to |
|---|---|
| install FlowKit, keep a project with it and use extensions | [For users](#for-users) |
| turn a method, instructions or a skill into an extension | [For authors of extensions](#for-authors-of-extensions) |
| change the kernel or connect another agent environment | [For developers of FlowKit](#for-developers-of-flowkit) |
| look up a command, a word, a field or an error | [To look something up](#to-look-something-up) |
| want to know why it is so | [Decisions](#decisions), in Russian |

The folder of a note says what kind of answer it gives:

| Folder | A note there |
|---|---|
| `concepts/` | says what something is and where its line runs |
| `scenarios/` | leads one person to one goal, step by step, and shows what happens when a condition is different |
| `contracts/` | says what FlowKit guarantees, with exact names, values, limits and errors |
| `architecture/` | says how the parts work together and which of them keeps what |
| `decisions/` | says what was chosen over what, and when to think about it again |
| `reference/commands/` | lists commands and arguments; it is generated from the code |

When a scenario and a contract seem to disagree, the contract counts. The contracts and the architecture notes together are the specification of the kernel.

## For users

**Read first**

1. [What is the difference between an extension and an instance?](concepts/extension-and-instance.md)
2. [How do I install the flowkit program?](scenarios/install-program.md) Then [How do I connect FlowKit to Claude Code?](scenarios/install-in-claude-code.md) or [How do I connect FlowKit to Codex?](scenarios/install-in-codex.md)
3. [How do I start a project?](scenarios/start-project.md)
4. [How does a session go from its start to a finished work?](scenarios/work-session.md)
5. [What does an agent decide itself, what does it ask, and what is only for a person?](concepts/who-decides.md)

**Install, upgrade, remove**

- [How does an agent use FlowKit without a plugin?](scenarios/work-without-plugin.md)
- [How do I upgrade FlowKit itself?](scenarios/upgrade-flowkit.md)
- [How do I remove FlowKit, and what stays?](scenarios/remove-flowkit.md)
- [What works by itself in Claude Code, in Codex and in a shell?](contracts/environments.md)

**Projects and instances**

- [What is a project, and what does its border decide?](concepts/project.md)
- [When does a folder become an instance of its own?](concepts/nested-instance.md)
- [How do I use a project that came from another machine?](scenarios/open-project-elsewhere.md)
- [How do I turn a folder with notes into an instance of its own?](scenarios/nest-instance.md)
- [How do I take an instance out of a project without losing its data?](scenarios/disconnect-instance.md)
- [How do I find out what is broken and repair it?](scenarios/repair-project.md)
- [What do connect and disconnect change, and what never?](contracts/connecting.md)
- [What happens to references when the address of an instance changes?](contracts/changed-addresses.md)
- [What happens to a project when one instance is broken?](contracts/broken-instances.md)

**Extensions**

- [How do I install an extension and connect it to a folder?](scenarios/connect-extension.md)
- [How do I move a project to a new version of an extension?](scenarios/upgrade-extension.md)
- [How do I use an extension without connecting it?](scenarios/use-method-once.md)
- [How do I change how an extension behaves in one instance?](scenarios/adjust-instance.md)
- [What is guaranteed when an extension is installed?](contracts/installing-extensions.md)
- [What does flowkit upgrade guarantee?](contracts/upgrading-extensions.md)
- [Which text wins, and what can an instance not change?](contracts/local-rules.md)
- [Which other extensions and notes can an instance use?](contracts/visibility.md)

**What you allow**

- [What must a person approve, and how long does it hold?](contracts/approvals.md)
- [What does a command for a person guarantee?](contracts/human-commands.md)
- [Which paths may FlowKit read and write?](contracts/paths.md)
- [When may the text of a note leave the machine?](contracts/note-texts-leaving.md)

**Notes and links**

- [What is a note, and which files are none?](concepts/note.md)
- [Why is a link between notes both in the text and in the map?](concepts/link.md)
- [What is an edition, and when does a link name one?](concepts/edition.md)
- [How do I write two notes and link them?](scenarios/write-and-link-notes.md)
- [How do I bring notes I already have into an instance?](scenarios/import-notes.md)
- [What happens when I edit a note myself?](scenarios/decide-on-outside-edit.md)
- [How do I move, rename or delete a note?](scenarios/move-or-delete-note.md)
- [How do I find dead links, unregistered files and folders nobody describes?](scenarios/tidy-notes.md)
- [How does FlowKit notice a changed file, and whose edit is it?](contracts/change-detection.md)
- [What does registering a note do, and what does it refuse?](contracts/registration.md)
- [What does FlowKit guarantee about links between notes?](contracts/links.md)
- [When is the text of an old edition kept?](contracts/editions.md)
- [Who is told when a note changes that others rely on?](contracts/dependents.md)
- [What do read, map, types and links return?](contracts/looking-up-notes.md)
- [What does flowkit problems report?](contracts/problems.md)
- [What does a note keep when it moves to another instance?](contracts/notes-changing-instance.md)

**Works and state**

- [What belongs into the state, and what into a note?](concepts/state.md)
- [What is a work?](concepts/work.md)
- [How do I carry a work from its start to its end?](scenarios/carry-work.md)
- [How do I hand a part of the work to a subagent?](scenarios/hand-work-to-subagent.md)
- [What happens when several sessions work in one project?](scenarios/work-in-parallel.md)
- [How do I merge git branches with notes and state?](scenarios/merge-branches.md)
- [What rules does a work follow from open to closed?](contracts/works.md)
- [What does flowkit set guarantee?](contracts/set-state.md)
- [How does FlowKit merge maps and state of two branches?](contracts/merging.md)

**Search**

- [How do I find a note when I do not remember its words?](scenarios/find-note.md)
- [How do I switch on search by meaning on my machine?](scenarios/search-by-meaning.md)
- [How do I search by meaning with an external service?](scenarios/search-with-external-service.md)
- [What does `flowkit search` return, and where does it look?](contracts/search.md)
- [When is the search index up to date?](contracts/search-index.md)
- [Which search models are there, and what does each need?](contracts/search-models.md)

**News: changed files, answers, other sessions**

- [What is a change rule, and what is it not?](concepts/change-rule.md)
- [What makes a session hear of a change?](concepts/binding.md)
- [What is a session, and what is remembered for it?](concepts/session.md)
- [How do I answer an agent inside a file?](scenarios/answer-in-file.md)
- [How do I make a session hear of news in one instance?](scenarios/follow-instance.md)
- [Which change rule applies to a file, and when does it fire?](contracts/change-rules.md)
- [Which events are there, and who is told?](contracts/events.md)
- [When does a session begin and stop hearing of an instance?](contracts/bindings.md)
- [What do wait and changed return?](contracts/waiting.md)

**Secrets and programs of extensions**

- [What is a secret, and who gets to see it?](concepts/secret.md)
- [Is it an operation or a program?](concepts/operation-and-program.md)
- [How do I give a key to an extension?](scenarios/give-secret.md)
- [How do I start the page of an extension?](scenarios/run-program.md)
- [How do I keep a program running after a restart?](scenarios/keep-program-running.md)
- [Where are secrets kept, and which files count as one?](contracts/secret-stores.md)
- [How long does the permission to use a secret hold?](contracts/secret-grants.md)
- [How does code get a secret, and what does FlowKit hide?](contracts/secret-delivery.md)
- [What does flowkit run guarantee to a program and to its user?](contracts/programs.md)
- [What happens when a program is handed to the service manager?](contracts/services.md)

## For authors of extensions

**Read first**

1. [What is a skill, and what about it never changes?](concepts/skill.md)
2. [How do I write the smallest extension?](scenarios/write-smallest-extension.md)
3. [What is a brief, and who fills which field of it?](concepts/brief.md)
4. [How do I say what a skill takes and returns?](scenarios/define-brief-and-result.md)
5. [How do I check an extension before others use it?](scenarios/test-extension.md)

**Texts and types**

- [How do I let an owner replace a part of my instructions?](scenarios/let-instances-replace-text.md)
- [How do I add note types, relations and first folders?](scenarios/define-note-types.md)
- [How does one skill call another?](scenarios/call-another-skill.md)
- [How does an extension react when a note changes?](scenarios/react-to-changed-note.md)
- [What does an agent get when it opens a skill?](contracts/skill-text.md)

**State and code**

- [How do I make a method remember something between sessions?](scenarios/remember-state.md)
- [How do I write an operation?](scenarios/write-operation.md)
- [How does an extension get a key?](scenarios/use-secret-in-extension.md)
- [How do I write a program that keeps running?](scenarios/write-program.md)
- [Which kinds of state are there, and what can each do?](contracts/state-parts.md)
- [What does an operation receive, and what may it return?](contracts/operation-call.md)
- [What happens when an operation is repeated or others change the state meanwhile?](contracts/operation-conflicts.md)

**Assignments**

- [How does an assignment differ from opening a skill?](concepts/assignment.md)
- [What does an assignment guarantee to its owner and its executor?](contracts/assignments.md)
- [Which texts does an executor in another session get?](contracts/delegated-context.md)

**From trial to release**

- [When is an extension used from its folder instead of being installed?](concepts/working-mode.md)
- [How do I try an extension from a folder without installing it?](scenarios/try-extension-folder.md)
- [How do I turn instructions or a skill I have into an extension?](scenarios/port-skill.md)
- [How do I publish a version whose state has another form?](scenarios/migrate-state.md)
- [How do I hand an extension out?](scenarios/publish-extension.md)

**Formats**

- [What may stand in extension.yaml?](contracts/extension-yaml.md)
- [How is the input or output of a skill described?](contracts/contract-files.md)

## For developers of FlowKit

**Read first**

1. [AGENTS.md](../AGENTS.md), the rules of the repository
2. [What are the kernel, a wrapper and Core?](concepts/kernel-wrapper-core.md)
3. [Which part of the kernel may use which?](architecture/layers.md)
4. [How does one command go from its caller to its answer?](architecture/command-path.md)
5. [How do I test a change of FlowKit without touching my own data?](scenarios/test-a-change.md)

**How the parts work together**

- [In which file does a mechanism live?](architecture/code-map.md)
- [Where is what stored, and what survives when it is lost?](architecture/stored-state.md)
- [How is an answer of `open` put together?](architecture/opening.md)
- [How does a question become a list of notes?](architecture/search.md)
- [How does a change reach a session that is asleep?](architecture/events.md)
- [How does an operation run without holding up the project?](architecture/operation-run.md)
- [What does a process keep between two commands?](architecture/long-lived-processes.md)
- [What does a wrapper do, and what does the kernel not leave to it?](architecture/wrappers.md)
- [Which parts of the kernel can be replaced, and where are they registered?](architecture/extension-points.md)

**Add or replace a part**

- [How do I add a command?](scenarios/add-command.md)
- [How do I connect another agent environment?](scenarios/write-wrapper.md)
- [How do I add an embedder, a model or another search method?](scenarios/replace-search-part.md)
- [How do I add a kind of state?](scenarios/add-state-kind.md)
- [How do I add a source of extensions or a service manager?](scenarios/add-source-or-service-manager.md)

**What a wrapper relies on**

- [What does an agent get when it opens the project or an instance?](contracts/entries.md)
- [How does FlowKit avoid telling a session the same twice?](contracts/delivery.md)
- [What happens when an answer of `open` is too large?](contracts/answer-size.md)
- [Which files does a wrapper have to watch for a session?](contracts/watchlist.md)
- [How do the commands behave as MCP tools?](contracts/mcp-server.md)

## To look something up

- [Which word does FlowKit use for what?](concepts/words.md)
- [Which commands does FlowKit have?](reference/commands/index.md)
- [What does every command answer, and how is a refusal reported?](contracts/command-answers.md)
- [Which key does a session have?](contracts/session-keys.md)
- [How are instances and notes named?](contracts/addresses.md)
- [Which folders and files does FlowKit use, and what goes into git?](contracts/folders-and-files.md)
- [How does FlowKit read and write its YAML files?](contracts/yaml-files.md)
- [What may stand in flowkit.yaml?](contracts/flowkit-yaml.md)
- [What may stand in instance.yaml?](contracts/instance-yaml.md)
- [What stands in map.yaml?](contracts/map-yaml.md)
- [What stands in works.yaml and in the archive of works?](contracts/works-yaml.md)
- [What may stand in config.yaml of a user?](contracts/config-yaml.md)

## Decisions

They are written in Russian, the language they were made in. «Решение владельца» marks what the owner confirmed. «Решено без обсуждения», «при реализации» and «по итогам живой проверки» mark weaker grounds. What a note calls «выведено», and every condition for thinking again, is a conclusion of the authors.

**Метод, экземпляр, проект**

- [Почему метод отделён от данных: расширение и экземпляр?](decisions/method-apart-from-data.md)
- [Почему правила, карта и настройки лежат в папке экземпляра?](decisions/instance-owns-its-files.md)
- [Почему нет отдельной сущности «пространство», а есть экземпляры внутри экземпляров?](decisions/nesting-without-spaces.md)
- [Почему навык снаружи неизменен, а внутри экземпляр меняет что угодно?](decisions/fixed-outside-free-inside.md)
- [Почему правила репозитория не копируются в экземпляр?](decisions/repository-rules.md)
- [Почему установленное расширение можно вызвать, не подключая?](decisions/one-off-calls.md)
- [Почему сломанный экземпляр отключается один?](decisions/broken-instance-alone.md)
- [Почему у типов и связей нет своих версий, а у расширения есть?](decisions/one-version-per-extension.md)
- [Почему расширение можно пробовать прямо из папки?](decisions/easy-extensions.md)
- [Почему плагин один, а расширения ставятся отдельно?](decisions/one-plugin.md)

**Заметки, карта, связи**

- [Почему у заметок нет шапки, а сведения о них лежат в карте?](decisions/clean-notes-and-map.md)
- [Почему смысл связи записывает агент, а не FlowKit?](decisions/agent-names-links.md)
- [Почему ссылки не выходят за границу проекта?](decisions/links-within-one-project.md)
- [Почему у заметки есть постоянное имя и ссылка ведёт на текущую редакцию?](decisions/permanent-note-names.md)
- [Почему старая редакция хранится, только пока на неё ссылаются?](decisions/old-editions-in-archive.md)
- [Почему тип заметки не привязан к папке?](decisions/types-without-folders.md)

**Изменения и сессии**

- [Почему FlowKit сверяет контрольные суммы, а не следит за файлами в фоне?](decisions/checksum-not-watching.md)
- [Почему чужая правка заметки требует ответа владельца?](decisions/owner-edits-need-answer.md)
- [Почему на изменение файла есть ровно три действия?](decisions/three-change-actions.md)
- [Почему сессия по умолчанию ни о чём не узнаёт?](decisions/quiet-sessions.md)

**Навыки и поручения**

- [Почему в ядре нет отдельной сущности «процесс»?](decisions/process-is-no-entity.md)
- [Почему у навыка один вход, и обязательно в нём только главное?](decisions/one-brief.md)
- [Почему поля постановки заполняют трое: заказчик, FlowKit и настройка?](decisions/three-kinds-of-fields.md)
- [Почему стандартные тексты и типы вынесены из ядра в Core?](decisions/core-holds-the-texts.md)
- [Почему поручение можно создать, не зная исполнителя?](decisions/assignment-without-key.md)

**Работы, состояние, параллельная работа**

- [Почему вместо дорожной карты — работы с вложенностью и зависимостями?](decisions/works-not-roadmap.md)
- [Почему закрытая работа сразу уходит в архив?](decisions/closed-works-in-archive.md)
- [Почему состояние меняется командой set, а не правкой файла?](decisions/set-command.md)
- [Почему правка меняет поле, а не файл, и ничего не блокирует?](decisions/fields-not-files.md)
- [Почему операция не держит проект занятым?](decisions/operations-do-not-lock.md)

**Поиск**

- [Почему смысловой поиск по умолчанию считается на своей машине?](decisions/search-on-this-machine.md)
- [Почему поиск по умолчанию идёт в своём экземпляре, а тип его только сужает?](decisions/search-scope.md)
- [Почему модель по умолчанию — EmbeddingGemma-2?](decisions/search-model.md)
- [Почему агент задаёт поиску вопрос в нескольких формулировках?](decisions/several-formulations.md)
- [Почему поиск по словам не отключается и чего стоит одно совпавшее слово?](decisions/words-always-count.md)
- [Почему не взят LightRAG или другой графовый поиск?](decisions/no-graph-engine.md)
- [Почему связи показаны рядом с находками, но не меняют их порядок?](decisions/links-beside-hits.md)
- [Почему внимательный поиск включается только по просьбе?](decisions/careful-search-on-request.md)
- [Почему агент отвечает не только по заметкам?](decisions/own-view-beside-notes.md)

**Кто решает: агент, человек, код**

- [Почему обратимое агент делает сам, а об остальном спрашивает?](decisions/reversible-by-the-agent.md)
- [Почему разрешения хранятся на машине, а не в проекте?](decisions/approvals-outside-the-project.md)
- [Почему всё, что делает расширение, идёт через команды FlowKit?](decisions/commands-only.md)
- [Почему секретами занимается ядро, а не расширение?](decisions/secrets-in-the-kernel.md)
- [Почему разрешение на секрет переживает новую версию, но не новый набор операций?](decisions/secret-grant-terms.md)
- [Почему программу расширения запускает только человек?](decisions/programs-started-by-people.md)
- [Почему в расширениях нет расписаний?](decisions/no-schedules.md)

**Устройство и развитие FlowKit**

- [Почему любую часть FlowKit можно заменить?](decisions/replaceable-parts.md)
- [Почему обёртки тонкие, а командная строка умеет всё?](decisions/thin-wrappers.md)
- [Почему старое поколение удаляется целиком?](decisions/one-generation.md)
- [Почему FlowKit сразу делается как готовый продукт?](decisions/finished-product.md)
- [Почему документация FlowKit состоит из мелких заметок?](decisions/small-notes.md)
- [Почему документы и тексты для агентов на английском, а решения на русском?](decisions/english-texts.md)
- [Каким должно быть кодовое расширение?](decisions/code-extension-stages.md)
- [Почему расширение Wiki тонкое?](decisions/thin-wiki.md)
