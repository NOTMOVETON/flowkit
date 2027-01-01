# Что ещё решает вид состояния, кроме проверки и записи?

Кроме `validate` и `commit`, вид может задать, как сливаются две версии, что разрешено объявить в расширении и как выглядит часть в списках и на диске. У всего есть значения по умолчанию, подходящие части с одним документом. И ещё одно следствие: расширение с новым видом работает только там, где стоит тот же FlowKit.

Пример продолжает [сценарий о новом виде состояния](add-state-kind.md): вид `meters` добавлен в копию `~/flowkit`, расширение `wear` подключено в `~/trial` как `robotics.arm`.

<!-- setup
shim="$(command -v flowkit)"
repo="$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$shim")"
python="$(sed -n '1s/^#!//p' "$shim")"
mkdir -p ~/flowkit
cp -r "$repo/flowkit" "$repo/pyproject.toml" ~/flowkit/
find ~/flowkit -name __pycache__ -prune -exec rm -r {} +
sed -i "3s|'.*'|'$HOME/flowkit'|" "$shim"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$HOME/flowkit' exec '$python' -B \"\$@\""; } > "$(dirname "$shim")/python"
chmod +x "$(dirname "$shim")/python"
mkdir -p ~/trial/wear && cd ~/flowkit
python3 - "$repo/docs/scenarios/add-state-kind.md" <<'P'
import pathlib, re, sys
text = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
for path, body in re.findall(r"^<!-- file: (\S+) \S+\n```\w*\n(.*?)^```$", text, re.M | re.S):
    if path.endswith(("meters.py", "wear/extension.yaml")):
        pathlib.Path(path).write_text(body, encoding="utf-8")
P
sed -i 's/^from .parts import Kind$/from .meters import MetersKind\n&/; s/"document": DocumentKind()/&, "meters": MetersKind()/' flowkit/kernel/state/kinds.py
cd ~/trial
flowkit init
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit connect ./wear robotics/arm --name arm --description "The arm at the test bench"
flowkit set robotics.arm meters.pads title="Gripper pads" cycles=1200 limit=1000
-->

## Как сливаются две версии

Двое считают в своих ветках. В одной у накладок 1350 циклов, в другой 1280, и git зовёт FlowKit слить `meters.yaml`. Без правила это конфликт: одно поле изменили оба. Для числа, которое только растёт, верно большее, и это говорит `merging = MergeForm(rules={"cycles": larger})`:

<!-- run -->
```sh
cd ~/trial
for version in "base 1200" "ours 1350" "theirs 1280"; do
  set -- $version
  printf 'pads:\n  cycles: %s\n  limit: 1000\n' "$2" > "$1.yaml"
done
flowkit merge-file base.yaml ours.yaml theirs.yaml robotics/arm/state/meters.yaml > /dev/null
cat ours.yaml
```

<!-- output -->
```
pads:
  cycles: 1350
  limit: 1000
```

То же правило действует, когда часть возвращает операция, а кто-то другой успел её изменить. Правило получает имя поля и обе записи, но не общего предка. Поэтому «сложить то, что добавили оба» так не написать. В `MergeForm` есть и другое: `whole` для отображений, которые считаются одним значением, `depths` для содержимого с группами, `load` и `render` для файлов со своей формой.

## Что вид может сообщить о себе

Задавайте только то, что отличается от умолчания.

| Член | Смысл | По умолчанию |
|---|---|---|
| `form` | что расширение говорит о части: `contract` — имя поля с файлом контракта, `described` разрешает список дополнительных `fields`, `include` — имя вроде `core.works`, по которому часть берут другие, `file` — обычное имя файла | только `kind` и `file` |
| `record` | как называется одна запись. Задайте, если у части есть именованные записи | `None`, один документ |
| `nested` | точка в имени поля ведёт во вложенные отображения | `False` |
| `removable` | `set --remove` может удалить запись; `commit` тогда не получает полей | `False` |
| `references` | имена полей со списками ссылок на заметки. Такую заметку не забыть без вопроса, а ссылки исправляются при переносе | нет |
| `closes` | записи — это работы: для работы открывают навык, `move` и `reopen` берут её, закрытые уходят в архив | `False` |
| `merging` | правила слияния | любое двойное изменение — конфликт |
| `listed` | вводные тексты перечисляют то, что вернул `overview` | `False` |

| Метод | Когда вызывается |
|---|---|
| `load`, `dump` | между YAML файла и содержимым; нужны для устойчивого порядка ключей |
| `record_path` | чтобы найти запись в содержимом, если она лежит не наверху |
| `prepare` | для каждого изменения отдельно, до того как посмотрят старое значение |
| `validate`, `commit` | как в сценарии; оба обязательны |
| `overview` | когда строится вводный текст |

Вид, который почти работы, наследуйте от `WorksKind` и меняйте отличия. Части с `closes = True` нужны все их поля и правила.

## Когда машина не знает этого вида

Проект с расширением `wear` попадает на компьютер с обычным FlowKit. Скрипт убирает вид из ядра, чтобы показать, что там будет:

<!-- file: ../trial/without.py -->
```python
from flowkit.kernel.api import dispatch, dump

answer = dispatch("status", {}, session="s-1", setup=lambda kernel: kernel.state_kinds.pop("meters"))
print(dump({"working": [item["address"] for item in answer["instances"]], "broken": answer["broken"]}))
```

<!-- run -->
```sh
cd ~/trial
python without.py
```

<!-- output -->
```
working:
- robotics
broken:
- address: robotics.arm
  path: robotics/arm
  extension: wear
  reason:
    code: invalid_manifest
    message: 'state part meters needs a kind: works, records, document.'
```

Экземпляр `robotics.arm` отключён с причиной, `robotics` работает дальше. Ничего не потеряно: `meters.yaml` остаётся как был и снова пойдёт в дело, как только появится вид. Но до тех пор с экземпляром работать нельзя. Поэтому в расширении, которое будут ставить другие, держитесь трёх имеющихся видов, а правило вынесите в операцию: [память между сессиями](remember-state.md).
