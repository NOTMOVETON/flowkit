# Что можно написать в instance.yaml?

`instance.yaml` делает папку экземпляром одного расширения и говорит, чем этот экземпляр отличается от того, что приносит расширение: описанием, кодом, о котором он, настройками, своими правилами, заменёнными текстами, дополнительными навыками, типами заметок и папками для данных. Обязательны только `format: 1` и `extension`. Ошибка в файле выводит из строя один этот экземпляр, остальной проект работает. [`flowkit rules <address> --check`](../reference/commands/settings.md#rules) перечисляет все ошибки файла сразу.

Файл создаёт [`connect`](connecting.md). [`settings`](../reference/commands/settings.md#settings) меняет в нём значения, [`relink`](../reference/commands/notes.md#relink) исправляет адреса в `use`, когда экземпляр получил другой адрес. Все три команды сохраняют ваши комментарии. Остальное пишут руками: человек или агент по его просьбе. Файл принадлежит экземпляру, а не расширению, поэтому [переход на другую версию](upgrading-extensions.md) его не трогает.

Как поля делятся по темам:

```mermaid
flowchart LR
    y["instance.yaml"]
    y --> e["extension: чьи это навыки"]
    y --> t["settings, rules, skills:<br>что получает агент"]
    y --> p["project, places, state:<br>папки и данные"]
    y --> v["extensions, secrets:<br>что видно и какой секрет брать"]
    y --> n["types:<br>свои типы заметок"]
```

Настройки, правила и навыки разобраны в [отдельной заметке](instance-overrides.md), папки кода и данных [в своей](instance-paths.md), отказы и проверка файла [в третьей](instance-errors.md).

## Полный пример

У расширения `research` из этого примера есть навыки `frame` и `investigate`, именованный текст `delivery`, настройка `depth`, части состояния `works` и `samples` и потребность в секрете `archive-key`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
E=extensions/research; mkdir -p $E/contracts $E/operations
printf 'required: [task]\nproperties:\n  task: What must be found out\n  depth: {type: string, enum: [quick, normal, deep], description: How deep to dig}\nsettings: {depth: normal}\n' > $E/contracts/brief.yaml
printf 'properties:\n  title: What was measured\n' > $E/contracts/sample.yaml
printf 'import json, sys\njson.dump({"result": {"result": "nothing"}}, sys.stdout)\n' > $E/operations/count.py
cat > $E/extension.yaml <<'Y'
format: 2
id: research
version: 1.0.0
description: Answer questions with evidence
assemblies:
  method: {text: "Look at the primary sources first."}
  delivery: {text: "Give the answer first, then the evidence."}
skills:
  frame:
    description: Turn a short request into a full brief
    instructions: [core.frame]
  investigate:
    description: Answer a bounded question with evidence and limits
    inputs: contracts/brief.yaml
    instructions: [method, delivery]
    operations: [count]
operations:
  count: {description: Count the samples, inputs: core.brief, outputs: core.result, handler: operations/count.py, secrets: [archive-key]}
secrets:
  archive-key: {description: Key of the archive of samples, required: false}
state:
  works: core.works
  samples: {kind: records, fields: contracts/sample.yaml}
Y
flowkit approve --path $E
flowkit connect core robotics
flowkit connect ./$E robotics/arm --name manipulator
mkdir -p robotics/arm/firmware robotics/arm/rules
echo "Следуй стилю прошивки." > robotics/arm/firmware/AGENTS.md
echo "Сначала вывод, потом одна таблица." > robotics/arm/rules/delivery.md
-->
<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: research
description: "Манипулятор: прошивка и расчёты"

project:                              # код, о котором этот экземпляр
  code: firmware
  rules: firmware/AGENTS.md

rules: Все величины в единицах СИ.    # для всех навыков
settings: {depth: deep}
extensions: {except: [reading-list]}  # какими расширениями можно пользоваться отсюда
places: {archive: old}                # другая папка для закрытых работ и редакций
state: {samples: false}               # выключить часть состояния

skills:
  investigate:
    add: Называй прибор для каждой цифры.
    replace:
      delivery: {file: rules/delivery.md}
    use:
      overview: robotics.frame        # предложить навык другого экземпляра
  frame: false                        # выключить навык

secrets: {archive-key: archive/lab}   # какой секрет отвечает потребности расширения

types:
  meeting:
    description: Notes of one meeting
    when: After each call
```
<!-- run -->
```sh
flowkit rules robotics.manipulator --check
```
<!-- output -->
```
instance: robotics.manipulator
file: /home/you/wiki/robotics/arm/instance.yaml
valid: true
problems: []
```

## Поля

| Поле | Значение | По умолчанию | Где разобрано |
|---|---|---|---|
| `format` | число `1`, обязательно | | |
| `extension` | идентификатор расширения, обязательно. Версия записана в [`flowkit.yaml`](flowkit-yaml.md) | | |
| `description` | непустой текст | см. ниже | ниже |
| `project` | отображение с `code`, `docs`, `rules` | пусто | [папки](instance-paths.md) |
| `places` | отображение с `state`, `archive` | папки `state` и `archive` в экземпляре | [папки](instance-paths.md) |
| `state` | отображение: часть состояния → `true` или `false` | все части включены | [папки](instance-paths.md) |
| `rules` | [текст или файл](yaml-dialect.md#текст-или-файл) | пусто | [настройки и навыки](instance-overrides.md) |
| `settings` | отображение: настройка → значение | значения расширения | [настройки и навыки](instance-overrides.md) |
| `skills` | отображение: навык → `true`, `false` или `{add, replace, use}` | все навыки включены и не изменены | [настройки и навыки](instance-overrides.md) |
| `extensions` | `all`, `none`, `{only: [ids]}` или `{except: [ids]}` | `all` | ниже |
| `secrets` | отображение: потребность → имя секрета | секрет с тем же именем, что потребность | ниже |
| `types` | отображение: имя → тип заметок | типы расширения и Core | ниже |

Пути в этом файле отсчитываются от папки экземпляра. Поле, которое принимает отображение, можно написать без значения: это значит «пусто». А `description:`, `rules:` и `extensions:` без значения отклоняются.

## `description`

`description` говорит, зачем экземпляр, и стоит рядом с адресом в любом списке. Без него берётся описание расширения. У экземпляра Core брать нечего. Он получает описание своей папки из карты внешнего экземпляра, а без этого слова «Notes in» и путь папки (у корня проекта: «Notes in the project folder»).

## `extensions`, `secrets` и `types`

`extensions` решает, какими другими расширениями может пользоваться этот экземпляр, через `use` или разовым вызовом. Своё расширение и Core разрешены всегда. Неустановленный идентификатор не ошибка. Что именно ограничивает это поле, описано в заметке [о видимости](visibility.md).

`secrets` говорит, какой секрет отвечает потребности расширения. Значение это имя в хранилище, папки разделяются `/`: `archive/lab` означает файл `.secrets/archive/lab`. Строка не даёт разрешения. Использовать секрет разрешает человек, см. [сроки разрешения на секрет](secret-grants.md).

Тип в `types` имеет те же поля, что тип в расширении: `description` обязательно, `when`, `template` и `on_change` по желанию. `template` это файл в папке экземпляра, он должен существовать. `on_change` может назвать операцию расширения. Имя типа не должно совпадать с тем, что уже есть у расширения или у Core.
