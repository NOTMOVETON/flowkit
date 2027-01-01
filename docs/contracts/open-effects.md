# Что ещё делает `open` и когда он отказывает?

Открывая вводный текст, `open` проверяет файлы экземпляра, поэтому открытие может изменить проект. Отказ не выдаёт ни одной части текста. Сломанный экземпляр недоступен только сам: остальной проект открывается как обычно.

## Открытие проверяет файлы

Разделы о файлах не берутся из сохранённого статуса. `open` запускает [проверку](change-detection.md) того экземпляра, в который входят, а `open` проекта — всех. Экземпляр проверяется и тогда, когда его вводный текст только идёт перед навыком. Что при этом происходит:

```mermaid
flowchart TB
  open["open"] --> check["Проверка файлов экземпляра"]
  check --> moved["Перемещённый файл: в карте новый путь, имя то же"]
  check --> rule["Изменённый файл: срабатывает правило на изменение"]
  check --> mark["Первая проверка в сессии: эти правки считаются чужими"]
```

- Операция правила выполняется один раз для одного текста. Её результат хранится, пока не [подтверждён](delivery-confirmation.md#то-что-сообщается-один-раз) ответ, который его показывает.
- Первая проверка экземпляра в сессии решает, [какие правки сделаны вне этой сессии](outside-edits.md).
- Сама проверка не регистрирует изменённый файл, ничего не принимает и не откатывает.
- Экземпляр, файлы которого проверить нельзя, получает строку `cannot be checked:` с причиной. Остальные всё равно проверяются.

## Отказы

Отклонённый `open` не даёт ни части вводного текста, и сессии ничего не считается доставленным. Что проверка успела сделать, например отследить перемещённый файл, остаётся.

| Код | Когда | Что делать |
|---|---|---|
| `project_not_found` | Текущая папка не лежит ни в одном проекте | Перейти в проект или указать `--root` |
| `project_not_approved` | Никто не разрешил проект на этой машине. Из него не выдаётся ничего, даже описание | Человек запускает `flowkit allow` |
| `invalid_session` | Ключ записан неверно | Дать ключ из 1–256 видимых символов без пробелов |
| `unknown_instance` | Нет экземпляра с таким адресом; адреса перечислены в `known` | Взять один из них |
| `unknown_skill` | Начало адреса — экземпляр, а остаток не его навык; навыки перечислены в `known` | Исправить адрес |
| `broken_instance` | Экземпляр не загружается; в `reason` код и сообщение | [Починить](broken-instances.md) |
| `invalid_request` | `--inputs`, `--from` или `--work` без адреса навыка | Назвать навык |
| `invalid_path` | `--cwd` не абсолютная папка | Исправить или убрать |

Отказы, которые касаются постановки и работы, перечислены в [заметке о постановке при открытии](skill-brief.md).

## Сломанный экземпляр

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
-->

<!-- run: fails -->
```sh
printf 'format: 9\n' > robotics/reading/instance.yaml
flowkit open --session first | grep 'reading'
flowkit open robotics.reading --session first
```

<!-- output -->
```
- `robotics.reading` — unknown extension — disabled: robotics/reading/instance.yaml must declare format: 1.
error:
  code: broken_instance
  message: 'robotics.reading is disabled: robotics/reading/instance.yaml must declare format: 1.'
  details:
    address: robotics.reading
    reason:
      code: invalid_instance
      message: 'robotics/reading/instance.yaml must declare format: 1.'
      details:
        field: format
```

Мелкие повреждения вводному тексту не мешают. Карта не читается — под «Folders» стоит `The map cannot be read:`. Файл состояния повреждён — вместо работ `Not available:`. Расширение не загружается — в его строке `not available:`. Остальное как обычно.

## Как заметить нарушение

Гарантия нарушена, если неразрешённый проект отдаёт что-то из своих текстов или если из-за сломанного экземпляра не выдаётся вводный текст проекта.
