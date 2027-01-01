# Что дают поиску другие формулировки, ссылки и `--careful`?

Все три помогают не пропустить нужную заметку. `--also` спрашивает то же другими словами. Лучшие находки показывают, с чем они связаны, а `--depth` идёт по ссылкам дальше. `--careful` второй моделью перечитывает лучшие находки и поправляет порядок. Остальной ответ описан в [контракте поиска](search.md).

## Несколько формулировок

Одна и та же вещь в заметках часто называется по-разному. `--also` добавляет до пяти формулировок, и все весят столько же, сколько запрос. `formulations` говорит, какие из них нашли заметку: 1 — запрос, остальные под номерами по порядку:

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Рука"
mkdir robotics/motors
printf '# Датчик тока\n\nINA228 измеряет ток шунта.\n\n## Задержка\n\nПоказания запаздывают на 5 мс.\n' > robotics/sensor.md
printf '# Питание мотора\n\nТок мотора ограничен 3 А.\n' > robotics/motors/power.md
printf '# Захват\n\nСила захвата считается по току мотора.\n' > robotics/arm/grip.md
flowkit register robotics sensor.md motors/power.md
flowkit describe robotics power --about "Ограничения по току"
flowkit describe robotics sensor --about "Как меряется ток"
flowkit register robotics.arm grip.md --about "Как узнать силу захвата"
flowkit link robotics.arm grip based_on robotics:sensor
flowkit link robotics power about sensor
flowkit set robotics works.shunt title="Выбрать шунт" status=active
flowkit set robotics works.shunt status=done outcome="Взят шунт 2 мОм"
-->

<!-- run -->
```sh
flowkit search robotics "сила захвата" --also "ток мотора" --tree robotics | grep -A2 'ref:\|formulations'
```

<!-- output -->
```
- ref: robotics.arm:grip
  edition: 1
  path: robotics/arm/grip.md
--
  formulations:
  - 1
  - 2
--
- ref: power
  edition: 1
  path: robotics/motors/power.md
--
  formulations:
  - 2
  distance: 0
--
- ref: sensor
  edition: 1
  path: robotics/sensor.md
--
  formulations:
  - 2
  distance: 0
```

Поле есть, только если дано несколько разных формулировок: один и тот же текст дважды считается один раз. Фрагмент берётся по той формулировке, что нашла заметку лучше всех. Запрос — обычный текст: кавычки, `AND` или `*` ничего особенного не значат.

## Ссылки у лучших находок

Первые пять находок показывают, с чем связаны, и часто второй поиск не нужен. У каждой записи есть `relation`, затем `to`, если заметка ссылается туда, или `from`, если другая ссылается сюда, и `about` той заметки, обрезанный до 120 знаков.

- У находки показывается не больше шести записей, остальные считает `more_links`. Первыми идут заметки, которые тоже отвечают на вопрос.
- Связанная заметка, которая сама есть среди находок, стоит последней и без `about`.
- У находок после пятой есть только `more_links`.
- Заметки из невидимых экземпляров не показываются и не считаются.

## Обход по ссылкам: `--depth`

`--depth <0..8>` (по умолчанию 0) идёт дальше: добавляет отдельными находками заметки, до которых не больше стольких ссылок. Они стоят после всех прямых находок, с `found_by: [link]`, своим `distance` и путём в `via`. `--type`, `--folder` и область поиска их не ограничивают, ограничивает только видимость: ссылка нарочно может вести из экземпляра наружу.

## Внимательный поиск: `--careful`

С `--careful` вторая модель читает первые 20 находок вместе с запросом и поправляет их порядок. Остальные формулировки помогают эти находки набрать, но с ними не читаются. Поиск идёт дольше; сколько именно, говорит `careful` в ответе. Модель [скачивается отдельно](search-models.md). Без неё порядок не меняется, а в `unavailable` появляется запись с `method: careful`.
