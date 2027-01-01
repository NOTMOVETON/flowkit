# Как найти и починить поломку в проекте?

Выполните в проекте `flowkit status`. Он перечисляет работающие экземпляры, отключённые с причиной и то, где ещё нужны ваши руки. Ошибка в одном экземпляре отключает только его. Большинство сообщений об ошибках называют команду или файл, который надо исправить, и после вашего согласия почти всё исправить может агент. Повреждённая карта или файл состояния ничего не отключают: `status` называет их под `damaged`, и это [отдельный случай](repair-damaged-files.md).

Вы владелец. Агент говорит, что не может открыть `robotics.arm`: кто-то правил его `instance.yaml` руками.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
printf '# Обзор DDS\n\nDDS передаёт сообщения без брокера.\n' > robotics/dds.md
printf '# Задержка\n\n5 мс\n' > robotics/arm/latency.md
flowkit register robotics dds.md
flowkit register robotics.arm latency.md
printf 'skils: {frame: false}\nrules: {file: rules.md}\n' >> robotics/arm/instance.yaml
-->

```mermaid
flowchart TB
    status["flowkit status"] --> q{"Экземпляр в broken?"}
    q -->|"да"| rules["rules с адресом и --check<br/>все ошибки настройки"]
    rules --> fix["Исправить файл<br/>и проверить снова"]
    q -->|"нет"| d{"Есть damaged?"}
    d -->|"да"| file["Исправить названную<br/>карту или файл состояния"]
    d -->|"нет"| problems["flowkit problems<br/>мелкие неполадки"]
```

Сначала смотрят `status`: он называет и отключённые экземпляры, и повреждённые файлы. `problems` показывает остальное.

## Посмотрите на проект

<!-- run -->
```sh
cd ~/wiki
flowkit status
```

<!-- output -->
```
...
instances:
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Робототехника
broken:
- address: robotics.arm
  path: robotics/arm
  extension: null
  reason:
    code: invalid_fields
    message: 'Invalid fields in robotics/arm/instance.yaml: unknown skils.'
...
```

`robotics` работает как прежде. Пока файл неверен, выключен весь экземпляр, чтобы ни один агент не работал по половине правил: `flowkit open robotics.arm` отвечает `broken_instance`. Заметки, карта и состояние на месте. `reason` называет одну ошибку. Чтобы увидеть все ошибки настройки экземпляра:

<!-- run -->
```sh
flowkit rules robotics.arm --check
```

<!-- output -->
```
instance: robotics.arm
file: /home/you/wiki/robotics/arm/instance.yaml
valid: false
problems:
- code: invalid_fields
  message: 'Invalid fields in robotics/arm/instance.yaml: unknown skils.'
...
- code: missing_file
  message: rules names rules.md, which does not exist
...
```

## Исправьте и проверьте

Исправьте файл сами или поручите агенту: здесь убираем ключ с опечаткой и пишем недостающий файл правил.

<!-- run -->
```sh
sed -i '/^skils:/d' robotics/arm/instance.yaml
printf 'Отвечай по-русски.\n' > robotics/arm/rules.md
flowkit rules robotics.arm --check
flowkit status
```

<!-- output -->
```
instance: robotics.arm
file: /home/you/wiki/robotics/arm/instance.yaml
valid: true
problems: []
...
broken: []
...
```

Цель достигнута: `valid: true`, `broken` пуст, и разделы `damaged`, `warnings`, `secrets`, `git_hint` и `source_hint` ничего не просят. Перезапускать ничего не нужно: каждая команда читает файлы заново.

## Что вы видите и что делать

| Что вы видите | Что делать |
|---|---|
| `project_not_approved` | посмотрите проект и выполните в его папке `flowkit allow` |
| `code_not_approved` | выполните команду `flowkit approve` из сообщения |
| `human_required` | выполните команду из сообщения сами, в терминале |
| `extension_not_installed` | `flowkit sync` или `flowkit install <source>`, если проект не называет источник |
| `sync_failed` или `source_hint` | проект называет папку одной машины: [исправьте источник](restore-project-extensions.md) |
| `path_not_approved` | выполните команду из сообщения (`flowkit allow-path` для пути в `instance.yaml`, `flowkit approve --path` для папки расширения) или исправьте путь |
| сломанный экземпляр с `invalid_…` или `missing_file` | `flowkit rules <address> --check`; для переехавшей папки — [команды из сообщения](move-instance-folder.md) |
| `unresolved_merge` | [завершите слияние](repair-damaged-files.md) |
| `damaged` в `status`, `invalid_map`, `invalid_state` или работы, которые «Not available» | исправьте карту или файл состояния, названные в сообщении, [или верните из git](repair-damaged-files.md) |
| Ошибка чтения инструкций в `warnings` | верните файл или исправьте `instructions` в `flowkit.yaml`, чтобы снова работал `open` |
| `unknown_model` в `warnings` | [исправьте `search.model`](../contracts/search-model-choice.md#имя-модели-в-файле-проекта) в `flowkit.yaml`. Поиск по словам доступен сразу |
| `secret_missing`, `secret_not_granted` | выполните команду из сообщения: [как дать ключ](give-secret.md) |
| `lost_addresses` или висячие ссылки в `flowkit problems --all` | выполните названную там команду `relink` |
| `claimed_twice` в `flowkit problems --all` | один файл записан в двух картах: выполните команду из `resolve` |
| `changed`, `missing`, `changed_outside` | над файлом работали мимо FlowKit: [решите, что оставить](decide-on-outside-edit.md) |
| подсказка про git в `git_hint` | `flowkit setup-git` |
| заметка не находится или поиск говорит, что фрагменты ждут | `flowkit index sync`; не помогло — `flowkit index rebuild` |
| агент забыл, что ему говорили | начните новую сессию или велите ему выполнить `flowkit reset` и `flowkit open` |
| `incompatible_store` | с проектом работал более новый FlowKit: [обновите программу](upgrade-flowkit.md) |

`flowkit problems --all` показывает и мелкие неполадки: файлы без записи в карте, ссылки в никуда, папки без описания, потребности в секретах, которые не закрыты. [Что проверяется](../contracts/problems.md).

FlowKit не чинит тексты и не угадывает намерения: он сообщает, а файл меняет только командой, которая об этом говорит. Аргументы: [`status`](../reference/commands/project.md#status), [`rules`](../reference/commands/settings.md#rules), [`problems`](../reference/commands/notes.md#problems), [`index`](../reference/commands/search.md#index).
