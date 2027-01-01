# Что показывает flowkit problems?

`flowkit problems <instance>` перечисляет всё в заметках экземпляра, о чём кто-то должен решить: ссылки в никуда, расхождения файлов и карты, заметки и папки без описаний, сохранённые тексты, на которые никто не ссылается, и недостающие секреты. Команда ничего не меняет: правок не регистрирует, за переносами не следует и проверкой не считается. Виды без находок опускаются, поэтому запись с одним `instance` значит, что ничего не найдено. Обход [всего проекта](problems-project.md) описан отдельно.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/черновики robotics/код
echo "DDS передаёт сообщения без брокера." > robotics/dds.md
echo "MQTT работает через брокера." > robotics/mqtt.md
echo "Выбираем между [[dds]] и [Zenoh](zenoh.md)." > robotics/черновики/план.md
flowkit register robotics .
flowkit link robotics план based_on mqtt
flowkit forget robotics mqtt --force
mv robotics/dds.md "robotics/Обзор DDS.md"
echo "Сначала замеры." >> robotics/черновики/план.md
echo "print('stand')" > robotics/код/stand.py
flowkit problems robotics
```

<!-- output -->
```
instances:
- instance: robotics
  other_unregistered: 1
  dangling_links:
  - note: план
    relation: based_on
    target: mqtt
    reason: unknown_note
  broken_prose:
  - note: план
    link: zenoh.md
    line: 1
    reason: missing
  unlinked_prose:
  - note: план
    target: dds
    link: '[[dds]]'
    line: 1
  isolated:
  - dds
  changed:
  - черновики/план.md
  moved:
  - id: dds
    previous_path: dds.md
    path: Обзор DDS.md
  unregistered:
  - mqtt.md
  undescribed_folders:
  - черновики
```

## Виды находок

Пути даны относительно экземпляра, имена принадлежат ему. Третья колонка называет то, чем запись решается. Сначала посмотрите на заметки: названная команда не разрешает решать за владельца.

| Вид | Что значит запись | Чем решается |
|---|---|---|
| `lost_addresses` | Ссылки, материалы или маршруты экземпляра называют адрес, которого ни у кого нет: `{address, links, materials, routes, relink}` | Команда из [`relink`](problems-project.md) |
| `dangling_links` | Ссылка в карте не ведёт к пригодной заметке: `{note, relation, target, reason}` | `unlink` или вернуть заметку |
| `dead_materials` | Материал открытой или закрытой работы не ведёт к пригодной заметке: `{work, material, reason}` | `set <instance> works.<name> materials-=<ref>`; закрытую работу сначала надо открыть |
| `broken_prose` | Ссылка в тексте ведёт в никуда или к нескольким заметкам: `{note, link, line, reason}` | Поправить текст, затем `register` |
| `unlinked_prose` | Ссылка в тексте ведёт к заметке, которую карта не связывает: `{note, target, link, line}` | `link`, если связь это говорит, иначе ничего |
| `isolated` | Заметка без единой ссылки в карте в обе стороны (имена) | `link` или ничего |
| `changed` | Заметки с другим текстом в файле (пути) | `register` или, для [правки извне](outside-edits.md), `accept`/`revert`; что именно, покажет `check` |
| `missing` | Заметки с пропавшим файлом (пути) | `revert` или `forget`, спросив владельца |
| `moved` | Заметки, файл которых найден в другом месте: `{id, previous_path, path}` | `check` |
| `unregistered` | Файлы там, где держат заметки, не записанные в карту (пути) | `register` или `ignore` |
| `other_unregistered` | Число прочих незарегистрированных файлов, например исходного кода | Ничего |
| `undescribed_folders` | Папки без описания, прямо в которых лежат заметки или новые файлы | `describe <instance> <folder> --about ...` |
| `unpinned_editions` | [Сохранённые тексты](editions.md) старых редакций, на которые никто не ссылается: `{edition, file}` | Удалить файл, спросив владельца |
| `claimed_twice` | [Файл, записанный в двух картах](claimed-twice.md): `{path, belongs_to, claimed_by, resolve}` | Команда из `resolve` |
| `secrets` | Секрет, нужный экземпляру и недоступный: `{need, secret, problem, message, command}` | Команда, которую выполняет человек, см. [разрешение на секрет](secret-grants.md) |

- `reason` в `dangling_links` и `dead_materials` — код ошибки, который даст обращение по ссылке: `unknown_note`, `unknown_instance`, `broken_instance`, `not_visible` или `edition_unavailable`. Ссылка на заметку в сломанном экземпляре висячая лишь пока он не заработает; не убирайте её.
- В `broken_prose` стоит `missing` или `ambiguous`, см. [ссылки в тексте](text-links.md).
- `isolated` смотрит только на ссылки в карте. Заметка, связанная лишь текстом, изолирована. У ещё никем не использованной это нормально.
- Папка внутри описанной тоже нуждается в своём описании, если в ней прямо лежат заметки. Папке самого экземпляра описание не нужно.
- `unpinned_editions` пуст, пока карту какого-нибудь экземпляра или файл работ прочитать нельзя: неизвестно, что они называют.
- Пока у **любого** экземпляра не читается файл работ или закрытых работ, `dead_materials` отсутствует у **всех**, а `lost_addresses` не считает материалы. Сначала почините файл.
- Что попадает в `unregistered`, а что только считается, и когда файл перенесён, — как при [проверке](change-detection.md). Заметка, ушедшая в другой экземпляр, здесь `missing`, а её файл там `unregistered`, пока проверка не соединит их.

Показывается не больше 20 записей каждого вида для одного экземпляра и 5, когда спрошены все. Если что-то не вошло, `counts` называет полное число каждого вида, а `--limit` и `--offset` дают остальное.

## Чего отчёт не показывает

- Верно ли содержимое заметки и согласуется ли с тем, на что она опирается. Для этого есть [уведомления](dependents.md).
- Чья правка у файла `changed`. Это знает только `check`, и `problems` перед первой проверкой сессии ей не мешает.
- Повреждённый файл состояния. Ни отчёт, ни `status` не намекают. `open <instance>` пишет «Not available» с причиной в разделе работ, а `state <instance>` отказывает с `invalid_state`. Повреждённую **карту** отчёт показывает.
- `parent` или элемент `after`, не ведущие ни к какой работе, и работы, ждущие друг друга по кругу. Команды такого не пишут, это только правка руками или слияние, см. [правила работ](works.md).
- Тип, которого больше нет, например после [новой версии расширения](upgrading-extensions.md). Заметка хранит старое имя, а правила и шаблона от него не получает. Сравните `types <instance>` с `map <instance> --type <old name>` и поправьте заметки через `describe --type`.
- Ссылки, чьи типы больше не подходят к связи.
- Ошибки в местных правилах и настройках: их находит [`rules --check`](local-rules.md).
- Незавершённое git-слияние карт и состояния: тогда экземпляр сломан с `unresolved_merge`, см. [слияние](merging.md).

Отчёт верен на момент вызова. Гарантия нарушена, если `problems` изменил карту, если он молчит о ссылке, в которой `read` отказывает, или если команда из `relink` или `resolve` меняет ссылки не только на названное имя. Как разбирать длинный список — в [сценарии](../scenarios/tidy-notes.md).
