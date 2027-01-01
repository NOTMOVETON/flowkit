# FlowKit

FlowKit даёт агентам, которые пишут код, методы, заметки и состояние проекта — всё через команды. Метод пишут один раз, в виде расширения, и применяют в любом числе папок. Каждая такая папка хранит свои заметки, их карту, начатые работы и местные правила в обычных файлах, которые лежат в git. FlowKit — локальная программа на Python без сервера и фонового процесса. Она работает с Claude Code, с Codex и с любым агентом, у которого есть командная оболочка.

```mermaid
flowchart TB
    you["Вы"]
    agent["Агент с оболочкой"]
    wrapper["Обёртка: плагин<br/>или командная строка"]
    kernel["Ядро"]
    ext["Расширения:<br/>методы"]
    inst["Экземпляры:<br/>папки проекта"]
    you -->|"разговор"| agent
    you -->|"команды для человека"| wrapper
    agent --> wrapper
    wrapper --> kernel
    kernel --> ext
    kernel --> inst
    ext -.->|"метод"| inst
```

Вы разговариваете с агентом (Claude Code, Codex или другим), агент обращается к ядру через обёртку. Ядро — это команды, хранение, поиск и проверки. Оно берёт из расширения метод (навыки, инструкции, типы заметок, операции) и работает с данными в экземплярах: заметками, картой, состоянием и местными правилами. Разрешить что-то можете только вы, своими командами в терминале.

## Попробовать за пять минут

Нужны Linux или другая POSIX-система, Python 3.10 или новее, git и [uv](https://docs.astral.sh/uv/getting-started/installation/).

**1. Поставьте программу.** Скрипт ставит `flowkit` для вашего пользователя и печатает команды для плагинов.

```sh
git clone https://github.com/NOTMOVETON/flowkit.git ~/flowkit
~/flowkit/scripts/install.sh
```

**2. Добавьте плагин** в среду агента, здесь это Claude Code. Есть плагин [для Codex](docs/scenarios/install-in-codex.md), а ещё агент может [работать без плагина](docs/scenarios/work-without-plugin.md).

```sh
claude plugin marketplace add ~/flowkit
claude plugin install flowkit@flowkit
```

**3. Создайте проект.** `init` и `install` показывают, что вы сейчас разрешите, и ждут, пока вы напечатаете `yes`.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики" --agents-file
flowkit connect core robotics --description "Робототехника"
flowkit install ~/flowkit/examples/extensions/reading-list --connect reading --description "Что прочитать"
```

Теперь в проекте два экземпляра. `robotics` работает на Core, расширении из поставки FlowKit: это заметки и работы без особого метода. `reading` работает на расширении из примеров.

**4. Посмотрите, что видит агент.** С плагином новая сессия в `~/wiki` начинается с этого текста. Без плагина агент сам выполняет ту же команду.

<!-- run -->
```sh
flowkit open
```

<!-- output -->
```
# Working with FlowKit
...
1. `flowkit open` lists instances. `flowkit open <instance>` gives its rules, folders, skills and works.
...
## Instances

- `robotics` — core@1.0.0 — Робототехника
- `reading` — reading-list@1.0.0 — Что прочитать
```

**5. Заведите две заметки и свяжите их.** Дальше это работа агента: вы просите своими словами. Ниже файлы, которые он пишет, и команды, которые выполняет. Можно набрать их и самим.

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

Сами заметки остаются чистыми: имена, типы, ссылки и редакции записаны в `robotics/map.yaml`. Когда обзор изменится, FlowKit скажет следующему агенту, что решение на него опирается.

**6. Сделайте работу и закройте её.**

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

Пока работа была активна, каждая новая сессия видела её и то, на чём она остановилась. Закрытая работа лежит в `robotics/archive/works.yaml` с редакциями заметок, на которые она опиралась.

Если метод подвёл, попросите агента [записать замечание](docs/scenarios/feedback-add.md). Потом в другой сессии можно [разобрать случай](docs/scenarios/feedback-fix.md) и выбрать исправление. [Правило пользователя](docs/scenarios/adjust-extension-rules.md) действует во всех ваших проектах даже без исходников расширения.

## Повторяющиеся задачи

| Что нужно сделать | С чего начать |
|---|---|
| Открыть [клон готового проекта](docs/scenarios/open-project-elsewhere.md) | `flowkit setup --check`, затем `flowkit setup` |
| [Создать расширение](docs/scenarios/write-smallest-extension.md) в проекте | `flowkit new-extension notes --description "Конспекты встреч"` |
| [Установить и подключить](docs/scenarios/connect-extension.md) его к папке | `flowkit install ./extensions/notes --connect meetings` |
| Подготовить [новую версию](docs/scenarios/release-new-version.md) после правки | `flowkit extension-version extensions/notes --bump patch --check` |
| [Перевести весь проект](docs/scenarios/upgrade-extension.md) на эту версию | `flowkit upgrade notes --source ./extensions/notes --check` |
| [Обновить сам FlowKit и оба плагина](docs/scenarios/upgrade-flowkit.md) из подключённого клона | `flowkit update --source ~/flowkit --plugins both --check` |

`--check` показывает план. Чтобы его выполнить, повторите команду без этого ключа. Для `setup`, `install`, `upgrade` и `update` нужен ваш терминал. Установку программы, выбор версии расширения в проекте и номер в исходниках можно менять независимо.

## Документация

Документация состоит из небольших заметок, каждая отвечает на один вопрос. [docs/index.md](docs/index.md) перечисляет их по читателям: кто пользуется FlowKit, кто пишет расширения и кто разрабатывает сам FlowKit. С чего удобно начать:

| Вы хотите | Читайте |
|---|---|
| разобраться в двух главных словах | [Чем расширение отличается от экземпляра?](docs/concepts/extension-and-instance.md) |
| увидеть обычный день работы | [Как проходит сессия до законченной работы?](docs/scenarios/work-session.md) |
| знать, что разрешаете вы и что решает агент | [Что агент решает сам, а что только человек?](docs/concepts/who-decides.md) |
| понять, как всё устроено | [Из каких крупных частей состоит FlowKit и как они связаны?](docs/architecture/overview.md) |
| написать свой метод | [Как написать самое маленькое расширение?](docs/scenarios/write-smallest-extension.md) |
| найти команду | [Какие команды есть у FlowKit?](docs/reference/commands/index.md) |
| что-то починить | [Как найти и починить поломку?](docs/scenarios/repair-project.md) |

Агенты, которые меняют этот репозиторий, начинают с [AGENTS.md](AGENTS.md).

## Состояние разработки

FlowKit разрабатывается на Linux. Версию показывает `flowkit --version`. В Claude Code 2.1.358 и codex-cli 0.180.0 проверены запуск сессии, инструменты и работа с правками. У каждой среды свои хуки и ограничения. [Что проверено в каждой среде](docs/contracts/environments.md).
