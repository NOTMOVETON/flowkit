# Где видно уведомление и что с ним происходит, пока его не подтвердили?

[Уведомление](dependents.md) видно при входе в экземпляр, в `status` и по `notices`. Оно хранится только на этой машине, не устаревает и идёт за заметками, когда те получают новые имена. Само оно в открытую сессию не приходит: о нём надо спросить.

## Где показываются

| Где | Что |
|---|---|
| `open <instance>` | Раздел «Notices» с текстами первых 10 и числом остальных |
| `open` | Число для каждого экземпляра, где они есть |
| `status` | `counts.notices`, сумма по проекту |
| `notices <instance>` | Все, сначала те, чьё последнее изменение самое давнее; не больше 100 за раз, см. [ответы команд](command-arguments.md) |

Открытая сессия, которая не спрашивает, ничего не узнаёт. Что приходит в открытую сессию само, описано в [событиях](events.md).

Уведомления лежат в базе проекта в `.flowkit/`, не в git. Другие машины их не видят, а удаление `.flowkit/` их теряет.

## Уведомление идёт за именами

Пока его никто не прочёл, заметки могут получить другие имена, и уведомление следует за ними:

- `describe --id` или переход в другой экземпляр: в уведомлении новое имя, будь то изменившаяся или опирающаяся заметка.
- Опирающаяся заметка ушла в другой экземпляр: её часть уведомления уходит туда же. Если там уже есть уведомление о той же заметке, они становятся одним с меньшим `from` и большим `to`.
- После смены адреса `relink` исправляет уведомления вместе со ссылками.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
echo "DDS: задержка 2 мс." > robotics/dds.md
echo "Опрос раз в 5 мс." > robotics/arm/опрос.md
flowkit register robotics dds.md
flowkit register robotics.arm опрос.md
flowkit link robotics.arm опрос requires robotics:dds
echo "Измерено: 3 мс." >> robotics/dds.md
flowkit register robotics dds.md
echo "После настройки QoS: 1 мс." >> robotics/dds.md
flowkit register robotics dds.md
flowkit notices robotics.arm --ack
-->
<!-- run -->
```sh
echo "Итог: 1 мс, запас есть." >> robotics/dds.md
flowkit register robotics dds.md
mv robotics/arm/опрос.md robotics/опрос.md
flowkit check robotics
flowkit notices robotics
```

<!-- output -->
```
notices:
- target: dds
  from: 3
  to: 4
  notes:
  - note: опрос
    relation: requires
  text: '`dds` changed, edition 3 → 4; `опрос` relies on it'
acknowledged: false
```

## Когда оно теряется из виду

**Перенесённая папка экземпляра.** Уведомления хранятся по папке и идут за ней, когда её переместили и подключили на новом месте, если FlowKit [узнал перенос](connecting.md#подключение-перенесённой-папки). Если нет, ждущие уведомления о её заметках и для них больше не показываются.

**Поздние решения.** Уведомление остаётся, когда сняли вызвавшую его ссылку или забыли изменившуюся заметку: подтвердите его. Пока экземпляр изменившейся заметки не подключён, оно не показывается и не считается, а после подключения появляется снова. `--ack` в это время его не снимает: он убирает только то, что перечисляет.

## Отказы

`notices` отказывает с `unknown_instance`, `broken_instance` или `project_not_approved` и тогда ничего не меняет. Повторный `--ack` — не ошибка и даёт пустой список. Аргументы есть в [справочнике](../reference/commands/changes.md#notices), а правка владельца от обнаружения до подтверждения — в [сценарии](../scenarios/decide-on-outside-edit.md).
