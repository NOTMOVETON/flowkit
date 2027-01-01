# Что гарантировано при установке расширения?

После `flowkit install` одна версия расширения лежит в хранилище пользователя полной проверенной копией, и все проекты пользуются именно ею. От источника она больше не зависит. Одна версия — всегда одни и те же файлы: другое содержимое под той же версией отклоняется. Установка, которая не удалась или не подтверждена, не оставляет ничего.

## Что делает install

`flowkit install <source>` — это [команда для человека](human-commands.md). Порядок такой:

```mermaid
sequenceDiagram
  participant h as Человек
  participant f as FlowKit
  participant s as Источник
  participant st as Хранилище
  h->>f: flowkit install
  f->>s: получает файлы
  f->>st: копирует во временную папку
  f->>f: проверяет копию, как flowkit validate
  f-->>h: показывает содержимое и спрашивает
  h->>f: yes
  f->>st: одним шагом ставит копию на место
  f->>st: записывает источник и контрольную сумму
  f->>f: разрешает код этой версии
```

Показывают человеку ту самую копию, которую и сохранят. [Разрешение](code-approval.md) на код этой версии даётся вместе с установкой. Ту же проверку без установки делает [`flowkit validate`](extension-validation.md).

<!-- setup
mkdir wiki && cd wiki && flowkit init >/dev/null
cp -r ~/flowkit/examples/extensions/minimal ~/naming
-->
<!-- run -->
```sh
flowkit install ../naming
```

<!-- output -->
```
Install this extension for all your projects and let agents run its operations as programs on this computer:
  extension: minimal@1.0.0
  description: Name things so that a newcomer understands them
  source: /home/you/naming
  digest: <digest>
  operations:
    none

Type yes to go on: yes
extension: minimal@1.0.0
description: Name things so that a newcomer understands them
status: installed
source: /home/you/naming
digest: <digest>
approved_operations: []
```

| Поле ответа | Смысл |
|---|---|
| `extension` | `<id>@<version>`, оба из `extension.yaml` |
| `description` | из `extension.yaml` |
| `status` | `installed` — версии здесь не было; `unchanged` — то же содержимое уже стоит; `restored` — установленная копия была повреждена или изменена и возвращена |
| `source` | откуда взята установленная копия; при `unchanged` и `restored` это источник первой установки |
| `digest` | SHA-256 файлов |
| `approved_operations` | имя, описание и файл каждой операции, которую теперь могут запускать агенты |
| `approved_programs` | имя, описание и командная строка каждой программы; поля нет, если программ нет |

Установка ничего не подключает: ни один проект не меняется, и экземпляра нет, пока кто-нибудь не вызовет [connect](connecting.md). Формы источников и то, как проект получает расширение на другой машине, — в [заметке об источниках](extension-sources.md).

## Хранилище

Установленная версия лежит в `extensions/<id>/<version>/` в папке данных FlowKit, по умолчанию `~/.local/share/flowkit`. Файл `extensions/index.yaml` рядом записывает для каждой версии источник, контрольную сумму и время. Версии одного расширения лежат бок о бок, каждый проект берёт объявленную им.

Контрольная сумма покрывает относительный путь и байты каждого файла в порядке путей. Имена с точкой в начале, `__pycache__` и `node_modules` не копируются и не считаются. Поэтому папка `.git` источника остаётся снаружи, и расширение не может на такой файл опираться. Символическая ссылка или особый файл в источнике — отказ `invalid_path`.

Копия предназначена для чтения. FlowKit сравнивает её с записанной суммой:

- изменённая копия всё ещё даёт свои тексты, но `flowkit extensions` показывает `modified: true`, а код не запускается, пока человек не разрешит его снова;
- лишняя запись вроде `__pycache__` делает версию непригодной с ошибкой `extension_integrity`, поэтому не запускайте файлы из хранилища руками.

В обоих случаях `install` с прежним источником восстанавливает копию. Чтобы править файлы, [создайте свою копию](copying-extensions.md) из целой установленной версии.

## Одна версия — одно содержимое

Повторная установка того же содержимого ничего не меняет и отвечает `unchanged`. Другое содержимое с версией уже установленного расширения отклоняется:

<!-- run: fails -->
```sh
echo "One more rule." >> ../naming/instructions/name.md
flowkit install ../naming
```

<!-- output -->
```
error:
  code: version_conflict
  message: minimal@1.0.0 is already installed with other content. Publish a new version or uninstall it first.
  details:
    extension: minimal@1.0.0
    installed: <digest>
    candidate: <digest>
...
```

Установленная копия не тронута. С новым номером версии те же файлы принимаются, а старая версия остаётся для проектов, которые её объявляют:

<!-- run -->
```sh
sed -i 's/^version: 1.0.0/version: 1.1.0/' ../naming/extension.yaml
flowkit install ../naming >/dev/null
flowkit extensions
```

<!-- output -->
```
core: core@1.0.0
installed:
- extension: minimal@1.0.0
...
- extension: minimal@1.1.0
...
```

Сам проект от этого на новую версию не переходит: это делает [upgrade](upgrading-extensions.md). Пока расширение пишут, вместо новой версии на каждую правку берите [его папку](../concepts/working-mode.md).

## Удаление

`flowkit uninstall <extension>` удаляет одну версию из хранилища для всех проектов пользователя и отзывает разрешение на её код. Если версий несколько, назовите нужную как `<id>@<version>`; иначе ответ — `version_required` со списком.

Ни один файл проекта не меняется: заметки, карты, состояние и объявленная версия остаются. Экземпляры расширения [отключены](broken-instances.md) с `extension_not_installed`, пока `sync` или `install` не вернут версию. FlowKit не ищет проекты, которые всё ещё пользуются версией, поэтому вопрос перед удалением только напоминает о них.

## Отказы install

После любого из них хранилище такое же, как до команды.

| Код | Условие |
|---|---|
| `source_failed` | папки нет, git не справился или у FlowKit нет встроенного расширения с таким `id` |
| `unsupported_source` | такой формы источника никто не знает (виды перечислены в деталях), либо адрес или ссылка git-источника не допускаются, в том числе из-за [пароля или токена в адресе](extension-sources.md#виды-источников) |
| `missing_file` | нет `extension.yaml` или названного в нём файла |
| `reserved_id` | расширение называет себя `core`: Core поставляется с FlowKit и не устанавливается |
| `core_incompatible` | расширению нужна другая версия Core |
| `version_conflict` | эта версия установлена с другим содержимым |
| `invalid_path` | в источнике символическая ссылка или особый файл |
| `not_confirmed` | человек не набрал `yes` |

Ошибка в самом расширении несёт код нарушенного правила, см. [заметку о проверке](extension-validation.md).

## Что не гарантируется

- **Нет проверки доверия.** Нет ни подписей, ни центрального списка расширений. Контрольная сумма показывает, что файлы не менялись, но не кто их написал. Решает человек, глядя на источник и файлы.
- **Нет зависимостей.** Расширение не тянет за собой другие расширения, пакеты и программы. Операция, которой нужен пакет Python, упадёт при запуске, а не при установке.
- **Нет обновлений.** FlowKit не ищет новые версии.
