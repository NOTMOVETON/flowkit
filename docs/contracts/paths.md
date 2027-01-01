# Какие пути FlowKit может читать и куда писать?

FlowKit читает и пишет внутри папки проекта и в своих папках пользователя. Путь из файла настроек может вести за пределы проекта, только когда человек разрешил этот путь этому проекту. Путь, который агент передаёт команде, не выходит за пределы своего экземпляра или проекта. Перед каждой проверкой FlowKit проходит по всем символическим ссылкам, так что ссылка ничего не расширяет. Пути от агента и то, как FlowKit открывает и пишет файлы, описаны в [защите файлов](file-safety.md).

## Три области

| Область | Чтение | Запись |
|---|---|---|
| Проект: папка с `flowkit.yaml` и всё, что ниже | да, после разрешения проекта | да: заметки пишут агенты, свои файлы пишет FlowKit; их перечисляют [папки и файлы](folders-and-files.md) |
| Папки FlowKit у пользователя: `~/.config/flowkit`, `~/.local/share/flowkit`, `~/.cache/flowkit` | только сам FlowKit для себя | только команды для человека и свои кэши |
| Всё остальное | только пути, разрешённые человеком | только состояние или архив экземпляра в разрешённой папке |

Папки пользователя следуют за `XDG_CONFIG_HOME`, `XDG_DATA_HOME` и `XDG_CACHE_HOME`. Если задан `FLOWKIT_HOME`, все три лежат в нём как `config`, `data` и `cache`.

Проект FlowKit ищет от текущей папки вверх: берётся ближайшая с `flowkit.yaml`. `--root` называет саму папку проекта, папку ниже проекта он не принимает.

## Пути в файлах настроек

Путь можно назвать в этих местах проекта. Он считается от папки того файла, где написан; абсолютный путь тоже годится.

| Где | Поле | Если путём нельзя пользоваться |
|---|---|---|
| `flowkit.yaml` | `instructions: {file: …}` | `open` отвечает ошибкой, в том числе для каждого экземпляра; `status` показывает её в `warnings` |
| `flowkit.yaml` | `path` у расширения: папка в [рабочем режиме](../concepts/working-mode.md) | экземпляры этого расширения отключены |
| `flowkit.yaml` | `source` у расширения: папка | `sync` сообщает, что расширение не удалось получить |
| `instance.yaml` | `rules`, `add` и `replace` с `{file: …}`, `template` у типа | этот экземпляр отключён |
| `instance.yaml` | `places`: `state`, `archive` | этот экземпляр отключён |
| `instance.yaml` | `project`: `code`, `docs`, `rules` | только предупреждение; экземпляр работает без этого факта |

Что значит «отключён», описано в [сломанных экземплярах](broken-instances.md). Сами поля описаны в [`instance.yaml`](instance-paths.md) и [`flowkit.yaml`](flowkit-yaml.md).

## Разрешение на путь снаружи

Путь, ведущий наружу без разрешения, получает отказ `path_not_approved`. Сообщение называет настоящую цель и команду, которую должен выполнить человек:

<!-- setup
mkdir wiki shared && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit connect core robotics/arm >/dev/null
echo "Все величины в СИ." > ../shared/rules.md
-->
<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: core
rules: {file: ../../../shared/rules.md}
```

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
...
broken:
- address: arm
  path: robotics/arm
  extension: core
  reason:
    code: path_not_approved
    message: 'rules points outside the project: /home/you/shared/rules.md. A person can approve it with: flowkit allow-path /home/you/shared/rules.md'
...
```

После разрешения следующая же команда берёт файл:

<!-- run -->
```sh
flowkit allow-path ../shared/rules.md
flowkit rules arm
```

<!-- output -->
```
Let this project use this file outside it:
  project: /home/you/wiki
  path: /home/you/shared/rules.md

Type yes to go on: yes
root: /home/you/wiki
path: /home/you/shared/rules.md
allowed: true
instance: arm
...
```

`flowkit revoke-path` забирает разрешение, и со следующей команды экземпляр снова отключён. Сам файл никто не трогает. Сколько живёт разрешение, сказано в [разрешениях](project-approval.md).

Если пути ещё нет, сообщение называет ближайшую существующую папку над ним. Если такая папка содержала бы сам проект, FlowKit предлагает сначала создать недостающую папку или файл: разрешить ту значило бы открыть слишком много. Недостающий файл предлагают создать пустым (`touch`), а заполнить вам. Здесь архив должен лежать снаружи:

<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: core
places: {archive: ../../../store/arm}
```

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
...
    message: 'places archive points outside the project: /home/you/store/arm. A person can approve it with: mkdir -p /home/you/store/arm && flowkit allow-path /home/you/store/arm'
...
```

Папку в рабочем режиме вне проекта можно разрешить и через `flowkit approve --path <folder>`: тогда заодно может запускаться её код.

## Пути, которые не открывает никакое разрешение

- **Папки FlowKit у пользователя.** В них лежат разрешения, секреты и установленные расширения. Настроенный путь туда получает `invalid_path`, и `allow-path` их тоже отклоняет:

<!-- run: fails -->
```sh
flowkit allow-path "$FLOWKIT_HOME/config"
```

<!-- output -->
```
error:
  code: invalid_path
...
```

- **Папка с именем `.secrets`.** Её файлы ушли бы агентам как правила или тексты. Любой настроенный путь с такой папкой отклоняется, и внутри проекта, и снаружи:

<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: core
rules: {file: ../../.secrets/service-key}
```

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
...
    code: invalid_path
    message: rules names a file in .secrets. Its content would be given to agents, so no configured path may lead there.
...
```

- **Файлы в `.git` и `.flowkit`.** Настроенные файлы правил, инструкций и шаблонов получают `invalid_path`, если в указанном пути или в цели после раскрытия ссылок есть одна из этих папок. Это относится также к пути вне проекта, даже если его разрешили командой `allow-path`. Перенесите общие правила в обычную папку и исправьте путь.
- **Служебные папки в роли экземпляра.** Экземпляр не может лежать в `.git`, `.flowkit` или `.secrets`.
- **Состояние и архив в чужом месте проекта.** `places` должны лежать внутри папки экземпляра или в разрешённой папке вне проекта. Другая папка того же проекта отклоняется с `invalid_instance`: она может принадлежать другому экземпляру. Папка, которой уже пользуется другой экземпляр, отклоняется с `invalid_location`.
