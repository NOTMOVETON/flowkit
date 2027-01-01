# Где найти ответ на свой вопрос о FlowKit?

Каждая заметка отвечает на один вопрос, и этот вопрос стоит в её заголовке. Найдите себя в таблице, прочитайте то, что стоит первым, а дальше открывайте только свой вопрос. За пять минут FlowKit показывает [README](../README.md).

| Вы хотите | Вам сюда |
|---|---|
| поставить FlowKit, вести в нём проект и пользоваться расширениями | [Для тех, кто пользуется FlowKit](#для-тех-кто-пользуется-flowkit) |
| превратить метод, инструкцию или навык в расширение | [Для авторов расширений](#для-авторов-расширений) |
| понять устройство FlowKit, изменить ядро или подключить другую среду агента | [Для тех, кто меняет сам FlowKit](#для-тех-кто-меняет-сам-flowkit) |
| найти команду, слово, поле или ошибку | [Чтобы найти точное слово, поле или имя](#чтобы-найти-точное-слово-поле-или-имя) |
| узнать, почему сделано так | [Решения](#решения) |

Папка говорит, какого рода ответ в заметке:

| Папка | Что в ней |
|---|---|
| `concepts/` | что это такое и где проходит граница |
| `scenarios/` | как дойти до одной цели: шаг за шагом, и что меняется, когда условия другие |
| `contracts/` | что FlowKit гарантирует: точные имена, значения, пределы и ошибки |
| `architecture/` | из каких крупных частей всё состоит и как они работают вместе |
| `decisions/` | что выбрали вместо чего и когда об этом стоит подумать снова |
| `reference/commands/` | команды и их аргументы; собирается из кода, описания команд на английском |

Если сценарий и контракт расходятся, верен контракт. Контракты и заметки об устройстве вместе — это спецификация ядра.
## Для тех, кто пользуется FlowKit

**Прочитать сначала**

1. [Чем расширение отличается от экземпляра?](concepts/extension-and-instance.md)
2. [Как поставить программу flowkit?](scenarios/install-program.md) Потом [Как подключить FlowKit к Claude Code?](scenarios/install-in-claude-code.md) или [Как подключить FlowKit к Codex?](scenarios/install-in-codex.md)
3. [Как создать проект?](scenarios/start-project.md)
4. [Как сессия проходит путь от начала до законченной работы?](scenarios/work-session.md)
5. [Что агент решает сам, о чём спрашивает и что может только человек?](concepts/who-decides.md)

**Поставить, обновить, удалить**

- [Как агенту работать с FlowKit без плагина?](scenarios/work-without-plugin.md)
- [Как обновить сам FlowKit?](scenarios/upgrade-flowkit.md)
- [Какую программу заменит flowkit update?](contracts/update-program.md)
- [Как удалить FlowKit и что после этого останется?](scenarios/remove-flowkit.md)
- [Что работает само в Claude Code, в Codex и в оболочке?](contracts/environments.md)
- [Что плагины делают на хуки Claude Code и Codex?](contracts/plugin-hooks.md)

**Проекты и экземпляры**

- [Что такое проект и что решает его граница?](concepts/project.md)
- [Как подключить папку, в которой уже есть файлы?](scenarios/connect-existing-folder.md)
- [Когда папке пора стать отдельным экземпляром?](concepts/nested-instance.md)
- [Как пользоваться проектом, который пришёл с другой машины?](scenarios/open-project-elsewhere.md)
- [Как вернуть расширения проекта на новой машине?](scenarios/restore-project-extensions.md)
- [Как сделать из папки с заметками отдельный экземпляр?](scenarios/nest-instance.md)
- [Как перенести папку экземпляра и не потерять ссылки?](scenarios/move-instance-folder.md)
- [Как убрать экземпляр из проекта, не потеряв его данные?](scenarios/disconnect-instance.md)
- [Как найти и починить поломку в проекте?](scenarios/repair-project.md)
- [Что делать, если повреждён файл самого FlowKit?](scenarios/repair-damaged-files.md)
- [Что меняет connect и чего он не трогает никогда?](contracts/connecting.md)
- [Что отвечает connect и когда он отказывает?](contracts/connect-answer.md)
- [Что меняет disconnect и что он оставляет на месте?](contracts/disconnecting.md)
- [Что происходит со ссылками, когда меняется адрес экземпляра?](contracts/changed-addresses.md)
- [Что исправляет `flowkit relink`?](contracts/relink.md)
- [Что происходит с проектом, когда один экземпляр сломан?](contracts/broken-instances.md)
- [Почему экземпляр сломан и как его починить?](contracts/broken-instance-reasons.md)
- [Что останавливает ошибка: весь проект, экземпляр или отдельную команду?](contracts/project-errors.md)

**Расширения**

- [Как установить расширение и подключить его к папке?](scenarios/connect-extension.md)
- [Сколько версий расширения может стоять рядом и как удалить лишнюю?](scenarios/installed-versions.md)
- [Как перевести проект на новую версию расширения?](scenarios/upgrade-extension.md)
- [Как вернуться на старую версию расширения?](scenarios/downgrade-extension.md)
- [Как воспользоваться расширением, не подключая его?](scenarios/use-method-once.md)
- [Как изменить поведение расширения в одном экземпляре?](scenarios/adjust-instance.md)
- [Что гарантировано при установке расширения?](contracts/installing-extensions.md)
- [Что проверяет flowkit validate?](contracts/extension-validation.md)
- [Откуда берётся расширение и как проект получает его на другой машине?](contracts/extension-sources.md)
- [Что гарантирует flowkit upgrade?](contracts/upgrading-extensions.md)
- [Когда flowkit upgrade отказывается переходить?](contracts/upgrade-refusals.md)
- [Какой текст побеждает и чего экземпляр изменить не может?](contracts/local-rules.md)
- [Как посмотреть и проверить местные правила экземпляра?](contracts/local-rules-check.md)
- [Какие чужие расширения и заметки видит экземпляр?](contracts/visibility.md)
- [Что разовый вызов получает от вызывающего экземпляра?](contracts/caller-context.md)

**Замечания и свои правила**

- [Что такое замечание?](concepts/feedback.md)
- [Как записать замечание по ходу работы?](scenarios/feedback-add.md)
- [Как разобрать и закрыть замечание?](scenarios/feedback-fix.md)
- [Как добавить правило для всех экземпляров расширения?](scenarios/adjust-extension-rules.md)
- [Как сделать свою копию установленного расширения?](scenarios/copy-extension.md)
- [Что попадает в замечание и кто его видит?](contracts/feedback.md)
- [Какие команды сессии остаются в журнале?](contracts/command-history.md)
- [Как действуют правила пользователя для расширения?](contracts/extension-rules.md)
- [Какую копию расширения создаёт copy-extension?](contracts/copying-extensions.md)
- [Как расширение указывает адрес для замечаний?](contracts/extension-feedback-address.md)

**Что вы разрешаете**

- [Что должен разрешить человек и как долго это действует?](contracts/approvals.md)
- [Что разрешает человек, когда разрешает проект или путь?](contracts/project-approval.md)
- [Что гарантирует подготовка существующего проекта?](contracts/project-setup.md)
- [Когда нужно разрешать код расширения и когда разрешение пропадает?](contracts/code-approval.md)
- [Что гарантирует команда для человека?](contracts/human-commands.md)
- [Что человек видит перед тем, как ответить yes?](contracts/command-question.md)
- [Какие пути FlowKit может читать и куда писать?](contracts/paths.md)
- [Как FlowKit защищает файлы, когда агент называет путь?](contracts/file-safety.md)
- [Когда текст заметки может уйти с этой машины?](contracts/note-texts-leaving.md)

**Заметки и ссылки**

- [Что такое заметка и какие файлы ею не считаются?](concepts/note.md)
- [Почему ссылка между заметками стоит и в тексте, и в карте?](concepts/link.md)
- [Что такое редакция и когда ссылка называет её номер?](concepts/edition.md)
- [Как написать две заметки и связать их?](scenarios/write-and-link-notes.md)
- [Что делать, если ссылку не приняли или она больше не нужна?](scenarios/change-link.md)
- [Как перенести в экземпляр уже готовые заметки?](scenarios/import-notes.md)
- [Что будет, если зарегистрировать папку ещё раз после правок?](scenarios/register-again.md)
- [Что происходит, когда я сам правлю заметку?](scenarios/decide-on-outside-edit.md)
- [Что делать, когда заметка, на которую опираются, изменилась?](scenarios/check-notice.md)
- [Как перенести или переименовать заметку?](scenarios/move-or-delete-note.md)
- [Как удалить заметку или вернуть удалённый файл?](scenarios/delete-note.md)
- [Как найти мёртвые ссылки, незарегистрированные файлы и папки без описания?](scenarios/tidy-notes.md)
- [Как FlowKit замечает изменённый файл?](contracts/change-detection.md)
- [Чья это правка и когда FlowKit не даёт её зарегистрировать?](contracts/outside-edits.md)
- [Что отвечают check и note-status?](contracts/check-results.md)
- [Как FlowKit узнаёт переименованный или перенесённый файл заметки?](contracts/moved-files.md)
- [Что делает регистрация заметки и от чего она отказывается?](contracts/registration.md)
- [Как зарегистрировать сразу несколько файлов или целую папку?](contracts/register-folders.md)
- [Что делают accept и revert с изменённой заметкой?](contracts/accept-revert.md)
- [Как изменить запись в карте или убрать заметку из неё?](contracts/describe-and-forget.md)
- [Какие файлы не становятся заметками?](contracts/ignored-files.md)
- [Что гарантирует FlowKit о ссылках между заметками?](contracts/links.md)
- [Как FlowKit читает ссылки в тексте заметки?](contracts/text-links.md)
- [Когда сохраняется текст старой редакции?](contracts/editions.md)
- [Кому сообщают, что изменилась заметка, на которую опираются другие?](contracts/dependents.md)
- [Где видно уведомление и что с ним происходит, пока его не подтвердили?](contracts/notice-lifetime.md)
- [Что возвращают read, map, types и links?](contracts/looking-up-notes.md)
- [Какой файл отдаёт read по ссылке на заметку?](contracts/read-note.md)
- [Что показывает flowkit problems?](contracts/problems.md)
- [Что делать, если один файл записан в двух картах?](contracts/claimed-twice.md)
- [Что сохраняет заметка, переходя в другой экземпляр?](contracts/notes-changing-instance.md)
- [Что происходит с заметками, когда папку подключают или отключают?](contracts/folder-handover.md)
- [Как FlowKit узнаёт файл, переехавший в другой экземпляр?](contracts/crossed-files.md)
- [Что происходит, если заметки нельзя передать целиком?](contracts/handover-failures.md)

**Работы и состояние**

- [Что записывать в состояние, а что в заметку?](concepts/state.md)
- [Что такое работа?](concepts/work.md)
- [Как провести работу от начала до конца?](scenarios/carry-work.md)
- [Как агент берёт работу, открывает навык и доводит её до конца?](scenarios/do-work-with-skill.md)
- [Как продолжить работу, если сессия оборвалась?](scenarios/resume-work.md)
- [Как вернуть закрытую работу или отменить ненужную?](scenarios/reopen-or-cancel-work.md)
- [Как отдать часть работы субагенту?](scenarios/hand-work-to-subagent.md)
- [Что происходит, когда в одном проекте работают несколько сессий?](scenarios/work-in-parallel.md)
- [Как слить ветки git, в которых менялись заметки и состояние?](scenarios/merge-branches.md)
- [Что делать, если ветки слили в клоне без настройки FlowKit?](scenarios/merge-without-setup.md)
- [Каким правилам подчиняется работа от открытия до закрытия?](contracts/works.md)
- [Как сказать, что работа входит в другую или ждёт её?](contracts/work-order.md)
- [Что происходит при закрытии работы и как вернуть закрытую?](contracts/work-closing.md)
- [Как устроена очередь работ и что о работах видят другие сессии?](contracts/work-queue.md)
- [Что гарантирует flowkit set?](contracts/set-state.md)
- [Как flowkit set читает значение: где текст, а где число или список?](contracts/set-values.md)
- [Когда flowkit set отказывается заменить значение?](contracts/field-changed.md)
- [Что показывает flowkit state?](contracts/state-reading.md)
- [Как FlowKit сливает карты и состояние двух веток?](contracts/merging.md)
- [Что нужно git, чтобы сливать карты и состояние по полям?](contracts/git-merge-setup.md)
- [Что остаётся в файле после конфликта слияния и как его разрешить?](contracts/merge-conflicts.md)
- [Что делает команда `flowkit merge-file`?](contracts/merge-file.md)
- [Что делать, если git оставил в файле метки конфликта?](contracts/merge-marks.md)

**Поиск**

- [Как найти заметку, если я не помню, какими словами она написана?](scenarios/find-note.md)
- [Как включить смысловой поиск на своей машине?](scenarios/search-by-meaning.md)
- [Как искать по смыслу через внешний сервис?](scenarios/search-with-external-service.md)
- [Что возвращает `flowkit search`?](contracts/search.md)
- [Где ищет `flowkit search` и как сузить выдачу?](contracts/search-area.md)
- [Что дают поиску другие формулировки, ссылки и `--careful`?](contracts/search-extras.md)
- [Когда поисковый индекс актуален?](contracts/search-index.md)
- [Какие есть модели поиска и что нужно, чтобы они работали?](contracts/search-models.md)
- [Как сменить модель поиска и чего она стоит машине?](contracts/search-model-choice.md)

**Новости: изменённые файлы, ответы, другие сессии**

- [Что такое правило на изменение и чем оно не является?](concepts/change-rule.md)
- [От чего зависит, узнает ли сессия об изменении?](concepts/binding.md)
- [Что такое сессия и что для неё запоминается?](concepts/session.md)
- [Как ответить агенту прямо в файле?](scenarios/answer-in-file.md)
- [Как сделать, чтобы сессия узнавала о новостях экземпляра?](scenarios/follow-instance.md)
- [Какое правило на изменение действует на файл?](contracts/change-rules.md)
- [Когда срабатывает правило на изменение?](contracts/rule-triggers.md)
- [Что получает агент, когда сработало правило на изменение?](contracts/rule-effects.md)
- [Что происходит, когда правило на изменение запускает операцию?](contracts/rule-operations.md)
- [Какие бывают события и кому о них сообщают?](contracts/events.md)
- [Что написано в отчёте о событии?](contracts/event-reports.md)
- [Когда сессия начинает и перестаёт узнавать об экземпляре?](contracts/bindings.md)
- [Какая сессия ведёт работу?](contracts/carrying-work.md)
- [Что переживает привязка и когда пропадает сама?](contracts/binding-lifetime.md)
- [Что возвращают `wait` и `changed`?](contracts/waiting.md)
- [Что возвращает `wait`, когда названы заметки?](contracts/wait-for-notes.md)
- [Когда событие считается сообщённым сессии?](contracts/event-confirmation.md)

**Секреты и программы расширений**

- [Что такое секрет и кто его видит?](concepts/secret.md)
- [Это операция или программа?](concepts/operation-and-program.md)
- [Как дать расширению ключ?](scenarios/give-secret.md)
- [Как изменить или забрать выданный расширению ключ?](scenarios/change-secret-grant.md)
- [Как запустить страницу расширения?](scenarios/run-program.md)
- [Где лежат секреты и какие файлы ими считаются?](contracts/secret-stores.md)
- [Как долго действует разрешение на секрет?](contracts/secret-grants.md)
- [Что flowkit secrets показывает о секретах экземпляров?](contracts/secret-needs.md)
- [Как код получает секрет и что FlowKit скрывает?](contracts/secret-delivery.md)
- [Что гарантирует flowkit run программе и пользователю?](contracts/programs.md)
- [Что получает программа при запуске?](contracts/program-environment.md)

## Для авторов расширений

**Прочитать сначала**

1. [Что такое навык и что в нём никогда не меняется?](concepts/skill.md)
2. [Как написать самое маленькое расширение?](scenarios/write-smallest-extension.md)
3. [Что такое постановка и кто заполняет каждое её поле?](concepts/brief.md)
4. [Как описать, что навык принимает и что возвращает?](scenarios/define-brief-and-result.md)
5. [Как проверить расширение перед тем, как отдать его другим?](scenarios/test-extension.md)

**Тексты и типы**

- [Как дать владельцу заменить часть моей инструкции?](scenarios/let-instances-replace-text.md)
- [Что получит агент по вызову и что FlowKit отклонит?](scenarios/check-brief-and-result.md)
- [Что владелец не может заменить и что ломает его замены?](scenarios/replacement-limits.md)
- [Как объявить типы заметок, связи и первые папки?](scenarios/define-note-types.md)
- [Как записать заметки своих типов и связать их?](scenarios/write-typed-notes.md)
- [Как из одного навыка вызвать другой?](scenarios/call-another-skill.md)
- [Как передать исполнителю порядок работы вместе с навыком?](scenarios/give-executor-context.md)
- [Как расширению отозваться на изменение заметки?](scenarios/react-to-changed-note.md)
- [Как при изменении заметки запустить код расширения?](scenarios/run-operation-on-change.md)
- [Что агент получает, открыв навык?](contracts/skill-text.md)
- [Как `open` собирает и проверяет постановку навыка?](contracts/skill-brief.md)

**Состояние и код**

- [Как сделать, чтобы метод что-то помнил между сессиями?](scenarios/remember-state.md)
- [Что `set` не даст записать в состояние?](scenarios/state-refusals.md)
- [Как написать операцию?](scenarios/write-operation.md)
- [Как проверить операции и всё, что не видно из текстов?](scenarios/test-operations.md)
- [Что может обработчик операции и что бывает, когда он ошибается?](scenarios/operation-handler-limits.md)
- [Как расширению получить ключ?](scenarios/use-secret-in-extension.md)
- [Где кончается защита секрета и что должен учесть автор расширения?](scenarios/secret-limits-in-extension.md)
- [Как написать программу, которая продолжает работать?](scenarios/write-program.md)
- [Что получает программа расширения и каких правил ей держаться?](scenarios/program-environment.md)
- [Какие бывают части состояния и что умеет каждая?](contracts/state-parts.md)
- [Где лежит состояние экземпляра и как выглядят его файлы?](contracts/state-files.md)
- [Когда FlowKit проверяет состояние по контракту?](contracts/state-validation.md)
- [Что происходит, если файл состояния повреждён?](contracts/state-damage.md)
- [Что получает операция и что она может вернуть?](contracts/operation-call.md)
- [Что лежит в запросе операции и где она работает?](contracts/operation-input.md)
- [Что происходит, когда операция отказывает или падает?](contracts/operation-failure.md)
- [Что происходит, если состояние меняют, пока идёт операция?](contracts/operation-conflicts.md)
- [Что будет, если повторить вызов операции?](contracts/operation-repeat.md)

**Поручения**

- [Чем поручение отличается от открытия навыка?](concepts/assignment.md)
- [Что поручение гарантирует заказчику и исполнителю?](contracts/assignments.md)
- [Кто может исполнить поручение?](contracts/assignment-executor.md)
- [Через какие состояния проходит поручение?](contracts/assignment-states.md)
- [Какие тексты получает исполнитель в другой сессии?](contracts/delegated-context.md)
- [Что получает субагент, открывая что-то повторно или без поручения?](contracts/subagent-opens.md)

**От пробы до выпуска**

- [Когда расширение берут прямо из папки, а не устанавливают?](concepts/working-mode.md)
- [Как попробовать расширение из папки, не устанавливая его?](scenarios/try-extension-folder.md)
- [Как править подключённое расширение и что будет, если сломать манифест?](scenarios/edit-connected-extension.md)
- [Как поручить агенту написать расширение?](scenarios/write-extension-with-agent.md)
- [Как перейти с рабочей папки расширения на установленную версию и обратно?](scenarios/switch-folder-and-version.md)
- [Как сделать расширение из готовой инструкции или навыка?](scenarios/port-skill.md)
- [Как выглядит перенесённый навык и почему скрипт надо переделать?](scenarios/ported-skill-example.md)
- [Как выпустить версию, у которой состояние другой формы?](scenarios/migrate-state.md)
- [Как проверить перенос состояния до того, как им воспользуются?](scenarios/test-migration.md)
- [Как раздать расширение другим?](scenarios/publish-extension.md)
- [Как выпустить следующую версию расширения?](scenarios/release-new-version.md)
- [Что делают new-extension и extension-version с папкой расширения?](contracts/extension-authoring.md)

**Форматы**

- [Что может стоять в extension.yaml?](contracts/extension-yaml.md)
- [Как в extension.yaml записываются тексты?](contracts/extension-texts.md)
- [Как объявляются навыки, операции, программы и секреты?](contracts/extension-skills-and-code.md)
- [Как расширение объявляет типы заметок, связи, папки и состояние?](contracts/extension-types-and-state.md)
- [Как описываются вход и результат навыка?](contracts/contract-files.md)
- [Какие поля контракта FlowKit заполняет сам?](contracts/contract-system-fields.md)
- [Как передать в постановке заметку или файл?](contracts/contract-values.md)

## Для тех, кто меняет сам FlowKit

**Прочитать сначала**

1. [AGENTS.md](../AGENTS.md) — правила репозитория, на английском
2. [Из каких крупных частей состоит FlowKit и как они связаны?](architecture/overview.md)
3. [Что такое ядро, обёртка и Core?](concepts/kernel-wrapper-core.md)
4. [Какая часть ядра на какую может опираться?](architecture/layers.md)
5. [Как команда проходит путь от вызова до ответа?](architecture/command-path.md)
6. [Как проверить изменение FlowKit и не задеть свои данные?](scenarios/test-a-change.md)
7. [Как прогнать тесты FlowKit параллельно?](scenarios/run-tests-in-parallel.md)
8. [Как подготовить новую версию программы или плагинов FlowKit?](scenarios/release.md)

**Устройство: система целиком**

- [Как FlowKit узнаёт проект и его экземпляры?](architecture/project-tree.md)
- [Что где хранится и что можно потерять?](architecture/stored-state.md)
- [Почему прерванная запись не портит проект?](architecture/safe-writing.md)
- [Что процесс держит в памяти между командами?](architecture/long-lived-processes.md)
- [Какие части ядра можно заменить?](architecture/extension-points.md)
- [Где лежит код каждой части?](architecture/code-map.md)

**Устройство: заметки, состояние, поиск**

- [Как устроено хранение заметок?](architecture/notes-storage.md)
- [Как FlowKit замечает изменённый файл и решает, чья это правка?](architecture/change-detection.md)
- [Как ссылки переживают переименования и правки?](architecture/links-and-editions.md)
- [Как устроено состояние экземпляра?](architecture/works-state.md)
- [Что происходит, когда работа закрывается?](architecture/closing-work.md)
- [Как сливаются заметки и состояние двух веток?](architecture/branch-merging.md)
- [Как вопрос превращается в список заметок?](architecture/search.md)
- [Как из нескольких списков находок получается один?](architecture/search-ranking.md)
- [Почему поиск не отстаёт от заметок?](architecture/search-freshness.md)
- [Где работает модель поиска и когда она загружена?](architecture/search-model.md)

**Устройство: что получает агент и как доходят новости**

- [Как из одной сессии получается замечание для другой?](architecture/feedback.md)
- [Как собирается ответ `open`?](architecture/opening.md)
- [Как FlowKit не повторяет сессии одно и то же?](architecture/delivery-once.md)
- [Что FlowKit знает о сессии?](architecture/sessions.md)
- [Как изменение доходит до сессии?](architecture/events.md)
- [Как спящая сессия узнаёт о новостях?](architecture/waiting.md)
- [Что происходит, когда срабатывает правило на изменение?](architecture/change-rules.md)
- [Как поручение проходит путь до результата?](architecture/assignments.md)

**Устройство: расширения, разрешения и чужой код**

- [Как расширение попадает в проект?](architecture/extensions.md)
- [Как расширение и местные правила складываются в экземпляр?](architecture/extension-assembly.md)
- [Как экземпляры переходят на новую версию расширения?](architecture/extension-upgrade.md)
- [Как FlowKit отличает решение человека от решения агента?](architecture/approvals.md)
- [Как выполняется операция, не останавливая проект?](architecture/operation-run.md)
- [Как секрет доходит до кода и не доходит до агента?](architecture/secrets.md)
- [Как живёт программа расширения?](architecture/programs.md)

**Устройство: связь со средой агента**

- [Что делает обёртка и чего ядро ей не отдаёт?](architecture/wrappers.md)
- [Как устроена командная строка?](architecture/cli.md)
- [Как команды становятся инструментами агента?](architecture/mcp.md)
- [Как хуки связывают FlowKit с событиями среды?](architecture/hooks.md)
- [Из чего состоит плагин?](architecture/plugins.md)
**Добавить или заменить часть**

- [Как добавить команду?](scenarios/add-command.md)
- [Как добавить в ядро слушателя изменений и свой раздел вводного текста?](scenarios/listen-to-changes.md)
- [Какие особые случаи бывают у новой команды?](scenarios/command-special-cases.md)
- [Как подключить другую среду агента?](scenarios/write-wrapper.md)
- [Как довести свою обёртку до готового плагина?](scenarios/finish-wrapper.md)
- [Как добавить в поиск свой эмбеддер, модель или другой способ?](scenarios/replace-search-part.md)
- [Как подключить свой эмбеддер или другую локальную модель?](scenarios/add-embedder.md)
- [Как заменить вторую модель внимательного поиска?](scenarios/add-reranker.md)
- [Как заменить весь поиск своим?](scenarios/replace-search-service.md)
- [Как добавить новый вид состояния?](scenarios/add-state-kind.md)
- [Что ещё решает вид состояния, кроме проверки и записи?](scenarios/state-kind-options.md)
- [Как добавить источник расширений?](scenarios/add-extension-source.md)

**На что опирается обёртка**

- [Что агент получает, открыв проект или экземпляр?](contracts/entries.md)
- [Что агент получает, открыв экземпляр?](contracts/instance-entry.md)
- [Что ещё делает `open` и когда он отказывает?](contracts/open-effects.md)
- [Как FlowKit не повторяет сессии одно и то же?](contracts/delivery.md)
- [Когда FlowKit считает текст полученным?](contracts/delivery-confirmation.md)
- [Что происходит, когда ответ `open` слишком велик?](contracts/answer-size.md)
- [За какими файлами обёртка следит ради сессии?](contracts/watchlist.md)
- [Зачем у сессии сигнальный файл?](contracts/signal-file.md)
- [Как команды ведут себя как инструменты MCP?](contracts/mcp-server.md)
- [Как MCP-сервер ведёт долгие и одновременные вызовы?](contracts/mcp-long-calls.md)

## Чтобы найти точное слово, поле или имя

- [Каким словом что называется в FlowKit?](concepts/words.md)
- [Какие команды есть у FlowKit?](reference/commands/index.md)
- [Что отвечает каждая команда и как выглядит отказ?](contracts/command-answers.md)
- [Как командам передают аргументы и как они отдают длинные списки?](contracts/command-arguments.md)
- [Какой ключ у сессии?](contracts/session-keys.md)
- [Как называются экземпляры и навыки?](contracts/addresses.md)
- [Как сослаться на заметку, работу или редакцию?](contracts/note-references.md)
- [Какими папками и файлами пользуется FlowKit и что идёт в git?](contracts/folders-and-files.md)
- [Что FlowKit хранит в папках пользователя?](contracts/user-folders.md)
- [Как FlowKit читает и пишет свои YAML-файлы?](contracts/yaml-files.md)
- [Что FlowKit принимает в своих YAML-файлах и что отклоняет?](contracts/yaml-dialect.md)
- [Что можно написать в flowkit.yaml?](contracts/flowkit-yaml.md)
- [Как flowkit.yaml объявляет расширения?](contracts/flowkit-yaml-extensions.md)
- [Что FlowKit не принимает в flowkit.yaml?](contracts/flowkit-yaml-errors.md)
- [Что можно написать в instance.yaml?](contracts/instance-yaml.md)
- [Как в instance.yaml изменить настройки, правила и навыки?](contracts/instance-overrides.md)
- [Как в instance.yaml указать папки кода, состояния и архива?](contracts/instance-paths.md)
- [Что FlowKit не принимает в instance.yaml и как это починить?](contracts/instance-errors.md)
- [Что записано в map.yaml?](contracts/map-yaml.md)
- [Что записано в works.yaml и в архиве работ?](contracts/works-yaml.md)
- [Что можно написать в config.yaml пользователя?](contracts/config-yaml.md)
- [Как изменить настройки пользователя и что при этом проверяется?](contracts/config-command.md)

## Решения

Слова «решение владельца» отмечают то, что подтвердил владелец. «Решено без обсуждения», «при реализации» и «по итогам живой проверки» — более слабые основания. Всё, что заметка называет выведенным, и условия, при которых стоит вернуться к решению, — заключения авторов.

**Метод, экземпляр, проект**

- [Почему метод отделён от данных: расширение и экземпляр?](decisions/method-apart-from-data.md)
- [Почему правила, карта и настройки лежат в папке экземпляра?](decisions/instance-owns-its-files.md)
- [Почему нет отдельной сущности «пространство», а есть экземпляры внутри экземпляров?](decisions/nesting-without-spaces.md)
- [Почему навык снаружи неизменен, а внутри экземпляр меняет что угодно?](decisions/fixed-outside-free-inside.md)
- [Почему правила репозитория не копируются в экземпляр?](decisions/repository-rules.md)
- [Почему установленное расширение можно вызвать, не подключая?](decisions/one-off-calls.md)
- [Почему сломанный экземпляр отключается один?](decisions/broken-instance-alone.md)
- [Почему память сессий переезжает с узнанной папкой?](decisions/moved-instance-memory.md)
- [Почему проверка правил может найти ошибку у работающего экземпляра?](decisions/instance-checks-optional-rules.md)
- [Почему у типов и связей нет своих версий, а у расширения есть?](decisions/one-version-per-extension.md)
- [Почему расширение можно пробовать прямо из папки?](decisions/easy-extensions.md)
- [Почему плагин один, а расширения ставятся отдельно?](decisions/one-plugin.md)

**Замечания**

- [Почему замечание записывают и разбирают только по просьбе?](decisions/feedback-on-request.md)
- [Почему замечания хранятся в папке данных пользователя?](decisions/feedback-in-user-data.md)
- [Почему замечание можно обработать без исходников расширения?](decisions/feedback-without-source.md)

**Заметки, карта, связи**

- [Почему у заметок нет шапки, а сведения о них лежат в карте?](decisions/clean-notes-and-map.md)
- [Почему смысл ссылки записывает агент, а не FlowKit?](decisions/agent-names-links.md)
- [Почему ссылки не выходят за границу проекта?](decisions/links-within-one-project.md)
- [Почему у заметки есть постоянное имя и ссылка ведёт на текущую редакцию?](decisions/permanent-note-names.md)
- [Почему старая редакция хранится, только пока на неё ссылаются?](decisions/old-editions-in-archive.md)
- [Почему тип заметки не привязан к папке?](decisions/types-without-folders.md)
- [Почему смена типа сохраняет связи заметки?](decisions/describe-type-links.md)
- [Почему регистрация папки пропускает отдельные файлы с отказом?](decisions/register-folder-skips.md)

**Изменения и сессии**

- [Почему FlowKit сверяет контрольные суммы, а не следит за файлами в фоне?](decisions/checksum-not-watching.md)
- [Почему правка извне требует ответа владельца?](decisions/owner-edits-need-answer.md)
- [Почему на изменение файла есть ровно три действия?](decisions/three-change-actions.md)
- [Почему сессия по умолчанию ни о чём не узнаёт?](decisions/quiet-sessions.md)

**Навыки и поручения**

- [Почему в ядре нет отдельной сущности «процесс»?](decisions/process-is-no-entity.md)
- [Почему у навыка один вход, и обязательно в нём только главное?](decisions/one-brief.md)
- [Почему поля постановки заполняют трое: заказчик, FlowKit и настройка?](decisions/three-kinds-of-fields.md)
- [Почему стандартные тексты и типы вынесены из ядра в Core?](decisions/core-holds-the-texts.md)
- [Зачем вместе с FlowKit поставлять и Core, и `authoring`?](decisions/authoring-beside-core.md)
- [Почему поручение можно создать, не зная исполнителя?](decisions/assignment-without-key.md)

**Работы, состояние, параллельная работа**

- [Почему вместо дорожной карты — работы с вложенностью и зависимостями?](decisions/works-not-roadmap.md)
- [Почему закрытая работа сразу уходит в архив?](decisions/closed-works-in-archive.md)
- [Почему у перехвата и возобновления работы есть отдельная команда?](decisions/work-carrying-transitions.md)
- [Почему состояние меняется командой set, а не правкой файла?](decisions/set-command.md)
- [Почему после удаления записи YAML иногда остаётся комментарий?](decisions/yaml-comments-survive-removal.md)
- [Почему правка меняет поле, а не файл, и ничего не блокирует?](decisions/fields-not-files.md)
- [Почему операция не держит проект занятым?](decisions/operations-do-not-lock.md)
- [Почему правка в рабочей папке меняет смысл повтора операции?](decisions/operation-receipts.md)
- [Почему ошибка записи квитанции откатывает состояние операции?](decisions/operation-state-and-receipt.md)

**Поиск**

- [Почему смысловой поиск по умолчанию считается на своей машине?](decisions/search-on-this-machine.md)
- [Почему неизвестная модель вызывает предупреждение в status?](decisions/project-search-model-warning.md)
- [Почему настройка внешнего поиска показывает одну помеху за раз?](decisions/external-search-setup.md)
- [Почему поиск по умолчанию идёт в своём экземпляре, а тип его только сужает?](decisions/search-scope.md)
- [Почему модель поиска по умолчанию — EmbeddingGemma-2?](decisions/search-model.md)
- [Почему агент задаёт поиску вопрос в нескольких формулировках?](decisions/several-formulations.md)
- [Почему поиск по словам не отключается и чего стоит одно совпавшее слово?](decisions/words-always-count.md)
- [Почему не взят LightRAG или другой графовый поиск?](decisions/no-graph-engine.md)
- [Почему ссылки показаны рядом с находками, но не меняют их порядок?](decisions/links-beside-hits.md)
- [Почему внимательный поиск включается только по просьбе?](decisions/careful-search-on-request.md)
- [Почему агент отвечает не только по заметкам?](decisions/own-view-beside-notes.md)

**Кто решает: агент, человек, код**

- [Почему обратимое агент делает сам, а об остальном спрашивает?](decisions/reversible-by-the-agent.md)
- [Почему разрешения хранятся на машине, а не в проекте?](decisions/approvals-outside-the-project.md)
- [Почему подготовка клона собрана в одну команду?](decisions/project-setup.md)
- [Зачем обновлять FlowKit по коммиту через uv?](decisions/update-program.md)
- [Почему всё, что делает расширение, идёт через команды FlowKit?](decisions/commands-only.md)
- [Почему секретами занимается ядро, а не расширение?](decisions/secrets-in-the-kernel.md)
- [Почему в HTTP-адресе git нельзя указать имя пользователя?](decisions/git-source-without-http-userinfo.md)
- [Почему файлы правил лежат вне служебных папок?](decisions/rules-outside-private-folders.md)
- [Почему разрешение на секрет переживает новую версию, но не новый набор операций?](decisions/secret-grant-terms.md)
- [Почему программы расширений запускают через оболочку?](decisions/program-launch.md)
- [Почему в расширениях нет расписаний?](decisions/no-schedules.md)

**Устройство и развитие FlowKit**

- [Почему любую часть FlowKit можно заменить?](decisions/replaceable-parts.md)
- [Почему обёртки тонкие, а командная строка умеет всё?](decisions/thin-wrappers.md)
- [Почему ядро читает один формат проекта?](decisions/one-generation.md)
- [Почему FlowKit сразу делается как готовый продукт?](decisions/finished-product.md)
- [Почему документация FlowKit состоит из мелких заметок?](decisions/small-notes.md)
- [Почему документация на русском, а тексты для агентов на английском?](decisions/english-texts.md)
- [Каким должно быть кодовое расширение?](decisions/code-extension-stages.md)
- [Почему расширение Wiki тонкое?](decisions/thin-wiki.md)
