# Что меняет disconnect и что он оставляет на месте?

`disconnect` убирает экземпляр из `flowkit.yaml`, а папку оставляет как есть. Заметки и другие файлы, `instance.yaml` и состояние никуда не деваются, поэтому папку можно [подключить снова](connecting.md). По просьбе заметки переходят к окружающему экземпляру.

`flowkit disconnect <address> [--merge-into-parent]`

Команда работает и для сломанного экземпляра, и для того, чьей папки уже нет. Агент может вызвать её сам, но тексты Core велят сначала спросить владельца.

## Что отвечает команда

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect core robotics >/dev/null
mkdir -p robotics/reading/sources
echo "# DDS" > robotics/reading/sources/dds.md
flowkit connect reading-list robotics/reading >/dev/null
flowkit register robotics.reading . >/dev/null
-->
<!-- run -->
```sh
flowkit disconnect robotics.reading
ls robotics/reading
```

<!-- output -->
```
address: robotics.reading
path: robotics/reading
connected: false
notes_left:
  count: 1
  now_unregistered_in: robotics
  hint: The notes keep their entries only in map.yaml of the folder. Connect it again to use them, or connect and then disconnect with merge_into_parent.
extension_removed: reading-list
instance.yaml
map.yaml
sources
state
```

| Поле | Значение |
|---|---|
| `extension_removed` | расширение, объявление которого ушло из `flowkit.yaml`, потому что им больше никто не пользуется. У пользователя оно остаётся установленным |
| `notes_left` | сколько заметок теперь записаны только в `map.yaml` этой папки. `now_unregistered_in` — окружающий экземпляр: для него это теперь файлы без записи |
| `transferred` | с `--merge-into-parent`: сколько заметок и ссылок перешло окружающему экземпляру |
| `services_left` | программы экземпляра, которые человек передал [диспетчеру служб](services.md). Программы продолжают работать. `programs` перечисляет их имена, `commands` даёт команды для удаления служб, `hint` поясняет, что их выполняет человек. Без таких служб поля нет |
| `addresses_changed`, `stale_references` | как у [`connect`](connect-answer.md): экземпляры внутри убранного получают более короткие адреса |
| `not_checked` | как у [`connect`](connect-answer.md) |

Объявление расширения остаётся, пока к нему относится другой экземпляр, пока маршрут ведёт к нему как `ext:<id>.<skill>` и пока не читается файл сломанного экземпляра: тогда неизвестно, чем тот пользуется.

## Передача заметок наружу

С `--merge-into-parent` окружающий экземпляр забирает заметки с их именами, ссылками и редакциями. Нужен работающий экземпляр вокруг, иначе ответ `invalid_request`. Сам отключаемый тоже должен работать, иначе `broken_instance`. В обоих случаях ничего не меняется, а `disconnect` без этого ключа по-прежнему возможен. Неизвестный адрес получает `unknown_instance`.

<!-- setup
flowkit connect reading-list robotics/reading >/dev/null
-->
<!-- run -->
```sh
flowkit disconnect robotics.reading --merge-into-parent
```

<!-- output -->
```
address: robotics.reading
path: robotics/reading
connected: false
transferred:
  to: robotics
  notes: 1
  references: 0
extension_removed: reading-list
```

## Что не меняется никогда

Это верно и для `connect`, и для `disconnect`.

- Текст, имя и место заметки и любого другого файла, который был в папке.
- Существующий `instance.yaml` (кроме заданного описания) и существующее состояние.
- Установленное расширение: `disconnect` его не удаляет, `connect` не устанавливает.
- Разрешение проекта и разрешение кода.

Карты меняются только в одном случае: когда заметки передаются между экземпляром и окружающим его. Тогда их записи переходят из одной карты в другую, а ссылки на них переписываются.

## Что не гарантируется

- **Ссылки на отключённый экземпляр не удаляются.** Заметки других экземпляров хранят их, и те никуда не ведут, пока папку не подключат снова. Их перечисляет [`flowkit problems`](problems.md).
- **Служба продолжает работать.** Программу, переданную системе через `service-enable`, никто не останавливает, не удастся лишь следующий её запуск. В `services_left` есть команда для человека, который [прекращает службу](services.md#как-забрать-обратно).
- **Работы не закрываются.** Открытые работы остаются в состоянии папки; пока она отключена, их нет ни в одном списке.
