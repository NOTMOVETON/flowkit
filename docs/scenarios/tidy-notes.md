# Как найти мёртвые ссылки, незарегистрированные файлы и папки без описания?

Запустите `flowkit problems --all` или, для одного экземпляра, `flowkit problems <instance>`. Команда сравнивает карты, файлы и тексты и перечисляет, что ведёт в никуда, к чему ничего не ведёт и что есть, но не зарегистрировано или не описано. Она ничего не меняет: каждое замечание исправляете вы или агент подходящей командой.

Здесь вы попросили агента навести порядок в части вики (или делаете это сами в терминале). В `robotics` есть заметки, которые какое-то время писали и переносили.

```
robotics/
  обзоры/Обзор DDS.md     в тексте ссылка на Старое.md, которого нет
  обзоры/Новое.md         записан командой оболочки, не зарегистрирован
  черновики/Набросок.md   зарегистрирован, ни с чем не связан, у папки нет описания
  build/out.txt           не заметка
```

И ещё работа экземпляра `robotics` называет заметку, забытую с `--force`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/обзоры robotics/черновики robotics/build
printf '# Обзор DDS\n\nDDS, см. [старое]''(Старое.md).\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Обзор Zenoh\n' > "robotics/обзоры/Обзор Zenoh.md"
flowkit describe robotics обзоры --about "Обзоры технологий"
flowkit register robotics обзоры
printf '# Набросок\n' > robotics/черновики/Набросок.md
flowkit register robotics черновики
printf '# Новое\n' > robotics/обзоры/Новое.md
printf 'x\n' > robotics/build/out.txt
flowkit set robotics works.dds title="Сравнить DDS и Zenoh" materials+=обзор-zenoh
rm "robotics/обзоры/Обзор Zenoh.md"
flowkit forget robotics обзор-zenoh --force
-->

## Посмотреть

<!-- run -->
```sh
flowkit problems --all
```

<!-- output -->
```
instances:
- instance: robotics
  other_unregistered: 1
  dead_materials:
  - work: 'work robotics: dds'
    material: обзор-zenoh
    reason: unknown_note
  broken_prose:
  - note: обзор-dds
    link: Старое.md
    line: 3
    reason: missing
  isolated:
  - обзор-dds
  - набросок
  unregistered:
  - обзоры/Новое.md
  undescribed_folders:
  - черновики
```

Экземпляры без проблем не перечисляются. Сломанные — отдельно, в `broken`, с причиной ([как починить проект](repair-project.md)). Каждого вида ответ даёт не больше 20 записей для одного экземпляра и 5, когда смотрят все; `counts` говорит, сколько их всего, а `--limit` и `--offset` дают остальные.

## Исправить, по одному виду за раз

| Вид | Что это | Что делать |
|---|---|---|
| `broken_prose` | ссылка в тексте ведёт в никуда, неоднозначна или выходит за границы проекта или видимости | проверить [причину и строку](../contracts/text-links.md#где-заканчивается-проверка). Если путь ошибочный, поправить текст и зарегистрировать его |
| `dead_materials`, `dangling_links` | работа или ссылка в карте называет заметку или редакцию, которой нет | убрать ссылку (`set <instance> works.<work> materials-=<ref>` или `unlink`) или вернуть заметку |
| `unknown_types`, `unfit_links` | у заметки неизвестный тип, у ссылки неизвестная или неподходящая связь | назначить заметке подходящий тип через `describe --type` или снять ссылку через `unlink` и поставить её с подходящей связью |
| `unlinked_prose` | ссылка в тексте ведёт к заметке, но карта не говорит, что она значит | добавить связь через [`link`](write-and-link-notes.md), если подходящая есть; иначе можно оставить |
| `changed`, `missing` | у зарегистрированной заметки другой текст или нет файла | если это сделал не агент, он спросит вас ([о правке](decide-on-outside-edit.md), [о пропавшем файле](delete-note.md)) |
| `unregistered` | файл, похожий на заметку, не в карте | зарегистрировать или отсеять через `ignore` |
| `other_unregistered` | сколько файлов просто лежит в папке, например результаты сборки | обычно ничего |
| `isolated` | ни одна ссылка не входит в заметку и не выходит из неё | само по себе не ошибка; свяжите, где уместно, чтобы другие находили её по ссылкам |
| `undescribed_folders` | в папке есть заметки, но нет строки о том, что в ней лежит | добавить через `describe` |

Та же команда находит и то, что касается не только заметок: не закрытую потребность расширения в секрете (`secrets`), ссылки со старым адресом экземпляра (`lost_addresses`) и файлы, на которые претендуют две карты (`claimed_twice`). Все виды и что каждый снимает — [в контракте о проблемах](../contracts/problems.md).

`check` записывает новый путь перенесённой заметки в карту. `problems` только показывает перенос в `moved`. Если карту экземпляра нельзя прочитать, `--all` покажет у него `problem` и продолжит проверять остальные. В отчёте обо всём проекте ищите причины поломки экземпляров в `broken`, а другие нечитаемые файлы — в [`not_checked`](../contracts/problems.md#что-не-удалось-посмотреть). Если заметка выглядит неиспользуемой, сначала устраните эти ошибки и снова вызовите `problems`.

<!-- run -->
```sh
flowkit ignore robotics --add "build/**"
flowkit register robotics обзоры/Новое.md
flowkit describe robotics черновики --about "Черновики"
printf '# Старое\n' > robotics/обзоры/Старое.md
flowkit register robotics обзоры/Старое.md
flowkit link robotics обзор-dds based_on старое
flowkit set robotics works.dds materials-=обзор-zenoh
flowkit problems robotics
```

<!-- output -->
```
...
instances:
- instance: robotics
  isolated:
  - новое
  - набросок
```

Цель достигнута, когда осталось то, с чем вы согласны: здесь две заметки, пока ни с чем не связанные. Для экземпляра без замечаний ответ — `instances:` с записью, где только его имя.

Одного команда не показывает: заметку без строки о содержимом. `flowkit map robotics` показывает у каждой заметки `about`; недостающую добавьте через `flowkit describe robotics <note> --about "..."`.

## Если ссылка всё ещё называет выброшенную заметку

Та же вики, но заметку, на которую ссылаются другие, забыли с `--force`, и ссылки остались.

<!-- run -->
```sh
rm robotics/обзоры/Старое.md
flowkit forget robotics старое --force
flowkit problems robotics
```

<!-- output -->
```
instance: robotics
path: обзоры/Старое.md
id: старое
forgotten: true
file_exists: false
still_used_by:
- обзор-dds (based_on)
instances:
- instance: robotics
  dangling_links:
  - note: обзор-dds
    relation: based_on
    target: старое
    reason: unknown_note
  broken_prose:
  - note: обзор-dds
    link: Старое.md
    line: 3
    reason: missing
...
```

`forget` сразу назвал в `still_used_by`, кто ещё пользуется заметкой. Ничего не переписано: ссылка остаётся в карте как `dangling_links`, пока вы её не уберёте, а ссылка в тексте — как `broken_prose`.

<!-- run -->
```sh
flowkit unlink robotics обзор-dds based_on старое
flowkit problems robotics
```

<!-- output -->
```
...
instances:
- instance: robotics
  broken_prose:
  - note: обзор-dds
    link: Старое.md
    line: 3
    reason: missing
...
```

`unlink` работает, хотя цели уже нет. Последнее замечание — в вашем тексте, и уйдёт оно, когда строку исправят.
