# Как flowkit.yaml объявляет расширения?

Раздел `extensions` говорит, какие файлы проект берёт для каждого расширения. Ключ — идентификатор расширения, а значение бывает двух видов: установленная версия (`version` и, по желанию, `source` и `digest`) или рабочая папка (`path`). Смешать их нельзя: это `invalid_fields`. Объявление ничего не устанавливает и ничего не разрешает.

Остальные поля файла описаны в [обзоре flowkit.yaml](flowkit-yaml.md).

**Установленная версия:**

| Поле | Значение | Смысл |
|---|---|---|
| `version` | ровно `X.Y.Z`, обязательно | версия из хранилища этой машины. Числа без ведущих нулей, без диапазонов и без `latest` |
| `source` | текст | откуда [`flowkit sync`](../reference/commands/project.md#sync) возьмёт эту версию на машине, где её нет |
| `digest` | текст | контрольная сумма файлов этой версии. Другие файлы под той же версией `sync` отклоняет. Без неё ничего не сравнивается. У расширения с источником `bundled` её нет: его файлы приходят вместе с FlowKit |

**Рабочая папка**, то есть [рабочий режим](../concepts/working-mode.md):

| Поле | Значение | Смысл |
|---|---|---|
| `path` | путь от корня проекта или абсолютный | расширение читается из этой папки таким, каким оно там лежит в эту минуту. Фиксированной версии нет |

Как FlowKit получает файлы расширения:

```mermaid
flowchart TB
    d{"В объявлении есть path?"}
    d -- "да" --> w["Читается рабочая папка как есть"]
    d -- "нет" --> v{"Эта версия установлена<br>на машине?"}
    v -- "да" --> s["Берётся из хранилища"]
    v -- "нет" --> x["extension_not_installed:<br>экземпляры расширения не работают"]
    x -- "человек: flowkit sync,<br>нужен source" --> s
```

## Общие правила

- Все экземпляры расширения в проекте делят одно объявление, поэтому версия у них всегда одна.
- `core` здесь не пишут: всегда используется Core, который поставляется вместе с программой. Такая запись отклоняется с `invalid_project`.
- Расширение можно объявить без экземпляра. Тогда объявление задаёт, какую версию берёт [разовый вызов](../scenarios/use-method-once.md).
- Объявленное, но не установленное расширение ломает только те экземпляры, которые его используют.
- В рабочей папке идентификатор из манифеста должен совпадать с ключом, иначе экземпляры ломаются с `extension_mismatch`.
- Рабочая папка вне проекта читается только после разрешения человека (`path_not_approved`), см. [пути](paths.md).

## `source` и `digest`

| Источник | Пример | На другой машине |
|---|---|---|
| `git+<url>[@<ref>][#<folder>]` | `git+https://example.org/methods.git@v1.0.0#reading-list` | работает, если адрес доступен. Схемы: `https`, `http`, `ssh`, `git`, `file` |
| `bundled` | `bundled` | работает с FlowKit, в который входит это расширение |
| папка относительно проекта | `../methods/reading-list` | работает, если папка есть и там, например клон рядом с проектом |
| абсолютный путь | `/home/you/methods/reading-list` | не работает |

`connect` и `upgrade` записывают `source` и `digest` за вас, а для `bundled` только `source`. Папку они пишут относительно проекта, если она лежит внутри проекта или тот, кто установил расширение, назвал её относительным путём. Любая другая папка остаётся абсолютной. Текст `source` при чтении файла не проверяется, только при использовании: неверный выясняется как `source_failed` или `unsupported_source` в ответе `sync`. Что делает `sync`, описано в заметке [об установке расширений](extension-sources.md).

Объявление без `source` разрешено. На машине, где версия есть, ничего не меняется. На другой `sync` не сможет её достать, и человек установит её вручную.

## Абсолютный путь замечают

Абсолютный `source` или `path` годится только на одной машине. `status` помечает такое расширение `portable: false` и объясняет это в `source_hint`:

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
flowkit install ../flowkit/examples/extensions/reading-list
mkdir -p extensions
cp -r ~/flowkit/examples/extensions/minimal extensions/
-->
<!-- file: flowkit.yaml -->
```yaml
format: 2
extensions:
  reading-list:
    version: 1.0.0
    source: ../flowkit/examples/extensions/reading-list
  minimal:
    path: extensions/minimal
```
<!-- run -->
```sh
sed -i "s|source: \.\./|source: $HOME/|" flowkit.yaml
flowkit status
```
<!-- output -->
```
...
extensions:
- id: reading-list
  version: 1.0.0
  source: /home/you/flowkit/examples/extensions/reading-list
  code_approved: true
  portable: false
...
source_hint: The project names a folder that exists only on one machine for reading-list (/home/you/flowkit/examples/extensions/reading-list), so sync cannot install it elsewhere. In flowkit.yaml write the folder relative to the project, or a git+<url>.
...
```

Это подсказка, а не ошибка: на этой машине всё работает дальше. `sync` даёт ту же подсказку и ещё раз называет папку в ошибке `sync_failed`, когда не может восстановить расширение.
