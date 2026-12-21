# Wiki для FlowKit

`wiki@0.7.0` для FlowKit `0.8.0`: общее знание зарегистрированного поддерева, обязательные правила и навыки библиотекаря. Пакет требует `core@0.3.7` (FlowKit 0.8.0 устанавливает его при `init`) и использует `core.note@0.3.7`. Пакет не объявляет процессов.

## Установка

Из корня пакета, для нового workspace и нового каталога данных (укажите свои пути вне каталога пакета):

```sh
demo=$(mktemp -d)
W="$demo/workspace"
flowkit init "$W"
flowkit --workspace "$W" install .
flowkit --workspace "$W" project templates wiki@0.7.0
flowkit --workspace "$W" project create wiki@0.7.0 space library "$demo/library" --language русский
flowkit --workspace "$W" register "$demo/library"
flowkit --workspace "$W" session open library --context
```

В существующем workspace пропустите `init` и укажите его путь. Если язык ещё не известен, один раз спросите «На каком языке отвечать и писать новые материалы?» до создания. `project create` читает установленный шаблон `space`, подставляет выбранный ID в `AGENTS.md`, язык в `rules/local.md` и создаёт `instance.yaml`, `map.yaml` и `work/tree.yaml`; действующие проекты он не обновляет. До `register` уточните `rules/local.md` для библиотеки и `rules/shared.md` для всей ветви. Проект без `parent` становится корнем; для потомка впишите `parent: ID` в созданный `instance.yaml` перед первой регистрацией. Для другого узла выберите свободный ID и новый путь.

## Работа в дереве

Для обычного вопроса начните с `orient`. `curate` находит существующий ответ, определяет владельца и работает только с согласованным материалом; `create-instance` подключает самостоятельную практику; `edit-guidance` изменяет правило в согласованной области; `review-space` проверяет устройство по отдельному запросу.

Шаблон `space` задаёт обязательный `baseline`, собственный `shared` для потомков и экспортирует `curate` и `create-instance`. Поместите `books` под `library` и откройте полный вызов `library::curate` из `books`. Для проверки границы языка у этого потомка выбран другой язык:

```sh
flowkit --workspace "$W" project create wiki@0.7.0 space books "$demo/books" --language португальский
printf '\nparent: library\n' >> "$demo/books/instance.yaml"
flowkit --workspace "$W" register "$demo/books"
flowkit --workspace "$W" session open books --context --skill library::curate
flowkit --workspace "$W" session open library --context
flowkit --workspace "$W" placement context library --role notes --type core.note@0.3.7
```

Во входе `books` проверьте общие правила `library` и локальный португальский; локальный русский `library` доступен в отдельной сессии владельца. Если `books` заказал заметку в `library`, ответ ему дайте на португальском, а заметку запишите на русском. Из ответа последнего `session open` возьмите ключ `library` в `SESSION`. У `space` роль `notes` разрешает тип `core.note@0.3.7` в `notes/`; `templates/note.md` задаёт тело заметки, а не создаёт её.

```sh
flowkit --workspace "$W" material open library notes/isbn.md --session "$SESSION"
mkdir -p "$demo/library/notes"
cat > "$demo/library/notes/isbn.md" <<'MD'
# ISBN при публикации карточки

У опубликованной карточки обязателен ISBN.
Основание: правило публикации в учебном примере.
Из этого правила не следует, что ISBN обязателен для черновика.
MD
flowkit --workspace "$W" material save library notes/isbn.md --session "$SESSION"
flowkit --workspace "$W" material find books ISBN
flowkit --workspace "$W" material find books ISBN --wiki
```

Локальный поиск в `books` не должен найти эту заметку, а поиск с `--wiki` должен назвать владельца `library`. `--wiki` ищет в зарегистрированном дереве общей вики, но не по `connections`. Подставьте точную ссылку из результата вместо `ID@VERSION` в `flowkit --workspace "$W" read books ID@VERSION --wiki`. Если вопрос только о публикации, верните этот ответ со ссылкой, не создавая дубль; если вопрос о черновике, назовите пробел, а не расширяйте правило.

Карта материалов и дерево работ используют формат 2. Для зарегистрированных сведений используйте `instances`, `context`, `work overview` и `work show`; не читайте карту, дерево или архив напрямую и не правьте карту вручную.
