# Откуда берётся расширение и как проект получает его на другой машине?

Из одного из трёх источников: репозитория git, папки или набора, который поставляется с FlowKit. Подключая расширение, проект записывает в `flowkit.yaml` его версию и источник, а на другой машине `flowkit sync` устанавливает всё объявленное. Сравнивать содержимое между машинами FlowKit не может: записаны только версия и источник. Сама установка описана в [заметке об install](installing-extensions.md).

## Виды источников

| Вид | Форма | Замечания |
|---|---|---|
| репозиторий git | `git+<url>[@<ref>][#<folder>]` | `https`, `http`, `ssh`, `git` и `file`. Без `@<ref>` берётся ветка по умолчанию. `#<folder>` называет папку с `extension.yaml` |
| встроенное в FlowKit | `bundled:<id>` | неустановленные показаны в `flowkit extensions` под `available` |
| папка | путь без `://` | от текущей папки; `extension.yaml` лежит прямо в ней |

Репозиторий забирается тем `git`, что есть на машине, с его правами доступа и только на глубину одного коммита. Спросить пароль git при этом не может, а каждая его команда прерывается через 600 секунд. Если репозиторию нужен вход, сначала настройте его в git. Не пишите пароль или токен в адрес: git-источник записывается так, как вы его дали, и попадёт в `flowkit.yaml`, а он лежит в git.

## Что записывает проект

```mermaid
flowchart LR
  src["Источник расширения"] -->|install| a["Хранилище на машине А"]
  a -->|connect| y["flowkit.yaml: версия и источник"]
  y -->|git| y2["flowkit.yaml на машине Б"]
  y2 -->|flowkit sync| s["Хранилище на машине Б"]
  src -->|файлы| s
```

Проект записывает источник, когда подключает первый экземпляр расширения. Значит, источник должен работать и на других машинах. Папка внутри проекта и папка, установленная по относительному пути, записываются относительно проекта, любая другая — абсолютным путём. Для абсолютного пути `status` и `sync` добавляют `source_hint`: такой путь есть только на одной машине.

Тег в `git+`-источнике даёт всем одно и то же содержимое. Ветка может уехать вперёд, и тогда `sync` найдёт другую версию.

## sync: установить объявленное

`flowkit sync` устанавливает каждую версию, названную в `flowkit.yaml` и отсутствующую здесь, из её записанного источника. Повреждённые копии он тоже восстанавливает. Кода он не разрешает: человек не смотрел расширения по одному.

<!-- setup
mkdir wiki && cd wiki && flowkit init >/dev/null
cp -r ~/flowkit/examples/extensions/minimal ~/naming
sed -i 's/^version: 1.0.0/version: 1.1.0/' ~/naming/extension.yaml
flowkit install ../naming >/dev/null
flowkit connect minimal names >/dev/null
flowkit uninstall minimal@1.1.0 >/dev/null
-->
<!-- run -->
```sh
flowkit sync
```

<!-- output -->
```
Install the extensions of this project where they are missing; their code stays unapproved:
  project: /home/you/wiki
  extensions:
    minimal@1.1.0 from ../naming

Type yes to go on: yes
extensions:
- id: minimal
  status: installed
  version: 1.1.0
  code_approved: true
```

Здесь `code_approved: true`, потому что у расширения `minimal` нет кода. `status` каждого расширения — `present`, `installed`, `restored`, `working` (рабочая папка) или `failed` с полем `problem`.

Источник обязан дать ровно объявленную версию, иначе это расширение падает с `source_mismatch`. Расширение, объявленное без `source`, забрать неоткуда: `extension_not_installed`, его устанавливает человек командой `install`. Неудача одного не останавливает остальные. Тогда команда отвечает `sync_failed` и перечисляет в деталях все результаты. Что установилось, остаётся, и `sync` можно повторить:

<!-- run: fails -->
```sh
rm -r ../naming
flowkit uninstall minimal@1.1.0 >/dev/null
flowkit sync
```

<!-- output -->
```
error:
  code: sync_failed
  message: 'Could not restore: minimal.'
  details:
    extensions:
    - id: minimal
      status: failed
      problem:
        code: source_failed
        message: No extension folder at /home/you/naming.
        details:
          source: ../naming
...
```

## Чего нет: сравнения с другими машинами

`flowkit.yaml` хранит версию и источник, но не контрольную сумму. Если кто-то изменит файлы в источнике, не подняв версию, `sync` на новой машине установит изменённые файлы и ничего не скажет. Только машина, где эта версия уже есть, отклоняет другое содержимое с `version_conflict`. Тег или коммит после `@` защищает от этого лучше ветки.
