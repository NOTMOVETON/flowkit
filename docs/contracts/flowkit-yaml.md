# Что можно написать в flowkit.yaml?

`flowkit.yaml` делает свою папку проектом. Он говорит, что это за проект, какие расширения он использует и в какой версии и какие папки являются его экземплярами. Обязательно только `format: 2`, всего полей шесть, любое другое отклоняется. Ошибка в этом файле останавливает все команды, которым нужен проект: без него FlowKit не знает, из чего проект состоит.

Файл создаёт [`flowkit init`](../reference/commands/project.md#init). [`connect`, `disconnect`](connecting.md) и [`upgrade`](upgrading-extensions.md) меняют его и сохраняют ваши комментарии. Можно править и руками: следующая команда читает файл таким, каким он стал. Как FlowKit читает YAML и что происходит с комментариями, описано в заметке [о YAML-файлах](yaml-files.md).

Как связаны файлы проекта:

```mermaid
flowchart LR
    f["flowkit.yaml"]
    f --> i["instructions:<br>правила для всех сессий"]
    f --> e["extensions:<br>версия или рабочая папка"]
    f --> l["instances:<br>список папок"]
    f --> s["search:<br>как искать в проекте"]
    l --> y["instance.yaml<br>в каждой папке"]
    y -- "extension: id" --> e
```

Экземпляр называет только идентификатор расширения, а версию он получает из объявления в `flowkit.yaml`.

## Полный пример

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
flowkit install ../flowkit/examples/extensions/reading-list
mkdir -p extensions rules robotics/arm robotics/reading naming
cp -r ~/flowkit/examples/extensions/minimal extensions/
echo "Отвечай по-русски." > rules/project.md
printf 'format: 1\nextension: core\n' > robotics/instance.yaml
cp robotics/instance.yaml robotics/arm/
printf 'format: 1\nextension: reading-list\n' > robotics/reading/instance.yaml
printf 'format: 1\nextension: minimal\n' > naming/instance.yaml
-->
<!-- file: flowkit.yaml -->
```yaml
format: 2
description: Личная вики о роботах             # показывается во вводном тексте проекта
instructions: {file: rules/project.md}         # для всех сессий проекта

extensions:                                    # все расширения проекта, кроме Core
  reading-list:
    version: 1.0.0                             # установленная версия
    source: ../flowkit/examples/extensions/reading-list
  minimal:
    path: extensions/minimal                   # рабочий режим: читается из этой папки

instances:                                     # папки в том порядке, как в списках
  - robotics
  - {path: robotics/arm, name: manipulator}    # имя не такое, как у папки
  - robotics/reading
  - naming

search:
  semantic: off                                # искать только по словам
  external: false                              # не отправлять тексты проекта никуда
```
<!-- run -->
```sh
flowkit status
```
<!-- output -->
```
root: /home/you/wiki
approved: true
description: Личная вики о роботах
core: core@1.0.0
instances:
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Notes in robotics
- address: robotics.manipulator
  path: robotics/arm
  extension: core@1.0.0
  description: Notes in robotics/arm
- address: robotics.reading
  path: robotics/reading
  extension: reading-list@1.0.0
  description: Keep a queue of things to read and turn each into a short summary
- address: naming
  path: naming
  extension: minimal@1.0.0
  description: Name things so that a newcomer understands them
  working: true
broken: []
extensions:
- id: reading-list
  version: 1.0.0
  source: ../flowkit/examples/extensions/reading-list
  code_approved: true
- id: minimal
  working: true
  path: extensions/minimal
  version: 1.0.0
  code_approved: true
...
```

## Поля

| Поле | Значение | По умолчанию | Смысл |
|---|---|---|---|
| `format` | число `2`, обязательно | | версия формата файла. `"2"` в кавычках — текст, он отклоняется |
| `description` | непустой текст | нет | что за проект. Стоит во вводном тексте проекта и в `status` |
| `instructions` | [текст или файл](yaml-dialect.md#текст-или-файл) | нет | правила для всех сессий проекта |
| `extensions` | объект: идентификатор расширения → объявление | пусто | какие файлы проект берёт для каждого расширения, см. [расширения](flowkit-yaml-extensions.md) |
| `instances` | список папок | пусто | подключённые экземпляры |
| `search` | объект | пусто | как можно искать в этом проекте |

`extensions`, `instances` и `search` можно написать без значения, и это значит «пусто». `description:` и `instructions:` без значения отклоняются. Порядок полей не важен. Что именно отклоняется и с каким кодом, перечислено в [заметке об отказах](flowkit-yaml-errors.md).

## `description` и `instructions`

`description` — простой текст, держите его в одну строку. `instructions` нужны для правил, которые действуют в любом экземпляре, например для языка ответов. Агент получает их во вводном тексте проекта после общих правил FlowKit. [Поручение на разовый навык](caller-context.md) от имени экземпляра тоже их передаёт. То, что касается одного экземпляра, пишут в `rules` его [`instance.yaml`](instance-overrides.md).

Путь к файлу отсчитывается от корня проекта. FlowKit проверяет его тогда, когда нужен текст, а не при чтении `flowkit.yaml`. Если файл нельзя прочитать, [`status` сообщает об этом в `warnings`](project-errors.md#что-делает-ошибка-в-каждом-месте), а любой `open` заканчивается ошибкой, в том числе для экземпляра или навыка: вводный текст проекта нужен всем.

<!-- run: fails -->
```sh
mv rules/project.md rules/common.md
flowkit open robotics
```
<!-- output -->
```
error:
  code: missing_file
  message: instructions names rules/project.md, which does not exist
  details:
    path: /home/you/wiki/rules/project.md
    field: instructions
```
<!-- setup
mv rules/common.md rules/project.md
-->

Файл вне проекта даёт `path_not_approved`, пока человек не разрешит его командой [`allow-path`](../reference/commands/project.md#allow-path).

## `instances`

Элемент списка — путь папки от корня проекта или объект:

| Поле | Значение | Смысл |
|---|---|---|
| `path` | путь внутри проекта, обязательно | папка экземпляра; `.` — сам корень проекта |
| `name` | имя | имя экземпляра в адресе. Без него берётся последняя часть пути, а для `.` — идентификатор расширения |

Адрес складывается из имён подключённых папок вокруг экземпляра и его собственного имени. Правила с примерами есть в заметке [об адресах](addresses.md). В порядке списка экземпляры стоят во вводном тексте проекта и в `status`. Больше он ни на что не влияет, поэтому внутренний экземпляр может стоять раньше внешнего.

Папка считается экземпляром только потому, что она в этом списке. `instance.yaml` в папке вне списка ничего не делает. А папка из списка без `instance.yaml` — [сломанный экземпляр](broken-instances.md). Чтобы подключить новую папку, берите `connect`: он пишет оба файла и проверяет их вместе.

## `search`

Три поля. Это урезанный вариант настроек пользователя из [`config.yaml`](config-yaml.md):

| Поле | Значение | Смысл |
|---|---|---|
| `semantic` | `off`, `local`, `http` | как искать по смыслу в этом проекте вместо выбора пользователя |
| `model` | имя [локальной модели](search-models.md) | какую модель берёт здесь `local`. Файл с неизвестным именем читается. [`status` предупреждает](search-model-choice.md#имя-модели-в-файле-проекта) |
| `external` | только `false` | тексты проекта никогда не уходят во внешний сервис, что бы ни разрешил пользователь |

Проект может только запрещать, разрешать он не может. Нельзя написать `external: true`, нельзя назвать адрес сервиса, ключ или число потоков: всё это принадлежит пользователю, на чьей машине идёт поиск. Иначе клонированный репозиторий мог бы отправить ваши заметки на адрес по своему выбору.

## Чего в этом файле нет

Разрешения на проект и на код хранятся [на каждой машине отдельно](approvals.md), а не здесь: тот, кто клонирует проект, должен разрешить его сам. Настройки и местные правила экземпляра стоят в его `instance.yaml`, описания папок и заметок в его [`map.yaml`](map-yaml.md). После правки руками `flowkit status` покажет, читается ли файл, а в `broken` — какими экземплярами пользоваться нельзя.
