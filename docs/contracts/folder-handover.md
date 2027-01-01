# Что происходит с заметками, когда папку подключают или отключают?

Когда папка с заметками становится экземпляром, `connect` передаёт ему эти заметки из карты внешнего экземпляра. Обычный `disconnect` назад ничего не передаёт: записи остаются в `map.yaml` папки, и пока её никто не читает, файлы для внешнего экземпляра не зарегистрированы. `disconnect --merge-into-parent` передаёт заметки назад. Что при этом сохраняется у каждой заметки, описано в [передаче заметок](notes-changing-instance.md).

```mermaid
stateDiagram-v2
    state "Папка внутри экземпляра" as folder
    state "Свой экземпляр" as own
    state "Отключён, записи лежат в папке" as off
    folder --> own: connect передаёт заметки
    own --> off: disconnect
    off --> own: connect возвращает всё как было
    own --> folder: disconnect --merge-into-parent
```

Схема показывает: назад заметки уходят только с `--merge-into-parent`.

## Папка становится экземпляром

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/arm/расчёты
echo "Мотор держит 2 А." > robotics/arm/мотор.md
echo "Запас по моменту 20 %." > robotics/arm/расчёты/момент.md
echo "Обзор стенда." > robotics/обзор.md
flowkit describe robotics arm --about "Манипулятор"
flowkit describe robotics arm/расчёты --about "Расчёты"
flowkit register robotics .
flowkit link robotics обзор about мотор@1 момент
flowkit link robotics момент based_on мотор обзор
echo "После замены: 3 А." >> robotics/arm/мотор.md
flowkit register robotics arm/мотор.md
flowkit connect core robotics/arm --description "Прошивка и расчёты"
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
extension: core@1.0.0
reconnected: false
initialize: robotics.arm.initialize
transferred:
  from: robotics
  notes: 2
  references: 3
...
```

`references` — сколько ссылок на две переданные заметки исправлено. Ссылки оставшейся заметки получили адрес, ссылки между двумя переехавшими остались местными, а ссылка назад во внешний экземпляр получила адрес:

<!-- run -->
```sh
cat robotics/map.yaml robotics/arm/map.yaml
```

<!-- output -->
```
format: 1
folders:
  arm:
    about: Манипулятор
files:
  обзор.md:
    id: обзор
    type: note
    links:
      about:
      - robotics.arm:мотор@1
      - robotics.arm:момент
...
folders:
  расчёты:
    about: Расчёты
files:
  мотор.md:
    id: мотор
    type: note
    edition: 2
...
  расчёты/момент.md:
    id: момент
    type: note
    links:
      based_on:
      - мотор
      - robotics:обзор
...
```

- Описание самой папки (`arm`) остаётся у внешнего экземпляра: оно говорит, чем эта папка является для него. Описания папок внутри неё уезжают вместе с заметками. Если в новой карте уже есть описание такой папки, например из `layout` расширения, остаётся оно.
- Незарегистрированные файлы остаются незарегистрированными и для нового экземпляра они `new`.
- Заметки в местах состояния и архива нового экземпляра не передаются: там заметки лежать не могут.
- Если `connect` не находит вокруг папки экземпляра с заметками в ней, поля `transferred` нет.

## Назад, во внешний экземпляр

<!-- run -->
```sh
flowkit disconnect robotics.arm
flowkit connect core robotics/arm
flowkit disconnect robotics.arm --merge-into-parent
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
connected: false
notes_left:
  count: 2
  now_unregistered_in: robotics
  hint: The notes keep their entries only in map.yaml of the folder. Connect it again to use them, or connect and then disconnect with merge_into_parent.
...
connected: false
transferred:
  to: robotics
  notes: 2
  references: 3
```

После обычного `disconnect` ссылки на эти заметки никуда не ведут, а ответ говорит об этом в `notes_left`. Повторное подключение папки возвращает всё как было.

С `--merge-into-parent` карта `robotics` такая же, как до `connect`: те же имена, редакции и ссылки. Передаются только заметки и описания папок. Работы, записи, закрытые работы, правила и настройки экземпляра остаются в его папке и не читаются, пока он отключён. Сначала закончите или перенесите работы. Ссылки на заметки в них всё равно исправляются.

Этому ключу нужен работающий экземпляр вокруг папки. Без него будет `invalid_request`, и экземпляр останется подключённым.

Весь путь по шагам описан в [сценарии вложения](../scenarios/nest-instance.md).
