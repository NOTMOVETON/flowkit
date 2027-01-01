# Когда текст заметки может уйти с этой машины?

Поиск отправляет тексты внешнему сервису, только если сразу верны три вещи: `search.semantic` равно `http`, человек на этой машине поставил `search.external` в `true`, и проект этого не запрещает. По умолчанию поиск работает на этой машине, а `search.external` равно `false`. Сам FlowKit к сервису не обращается, например из-за того, что локальной модели нет. Другие команды FlowKit тексты заметок никуда не отправляют.

Это о том, что делает FlowKit. Всё, что агент читает через FlowKit, уходит поставщику агента, как любой открытый файл; настройки здесь этого не меняют.

## Три условия

| Условие | Кто решает | Где |
|---|---|---|
| `search.semantic: http` | Пользователь или проект для себя | [`config.yaml`](config-yaml.md) пользователя или `search` в [`flowkit.yaml`](flowkit-yaml.md) |
| `search.external: true` | Только человек, для всех своих проектов | `config.yaml` пользователя, через `flowkit config` в терминале |
| Нет `search: {external: false}` | Проект | `flowkit.yaml` |

Схема показывает, как поиск решает, идти ли к сервису. Любое «нет» оставляет поиск по словам, а при `local` работает ещё и локальная модель.

```mermaid
flowchart LR
  a{"search.semantic равно http?"}
  b{"Человек поставил search.external: true?"}
  c{"Проект запретил: external: false?"}
  d["Тексты уходят сервису из search.http.url"]
  e["Тексты никуда не отправляются"]
  a -- "нет" --> e
  a -- "да" --> b
  b -- "нет" --> e
  b -- "да" --> c
  c -- "да" --> e
  c -- "нет" --> d
```

Вопрос, на который отвечает человек, называет сервис:

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
printf '# Захват\n\nСила считается по току мотора.\n' > robotics/grip.md
flowkit register robotics grip.md
flowkit config search.http.url https://embeddings.example/v1/embeddings
flowkit config search.http.model small
-->

<!-- run -->
```sh
flowkit config search.external true
```

<!-- output -->
```
Allow search to send the text of your notes, and what is searched for, to an external service:
  service: https://embeddings.example/v1/embeddings
  when: you or a project choose the remote service with search.semantic: http
  setting: search.external

Type yes to go on: yes
key: search.external
value: true
```

Пока значение `true`, каждое следующее изменение настройки поиска повторяет предупреждение, чтобы другой адрес не подсунули незаметно.

**Разрешение действует для пользователя, а не для одного проекта.** Проект, у которого в `flowkit.yaml` стоит `semantic: http`, потом отправляет тексты без нового вопроса. Кому нужно это только для одного проекта, ставит `external: false` в остальных.

## Проект может запретить, но не разрешить

<!-- run -->
```sh
printf 'search: {semantic: http, external: false}\n' >> flowkit.yaml
flowkit search robotics "сила" | sed -n '/^methods/,$p'
```

<!-- output -->
```
methods:
- lexical
unavailable:
- method: semantic
  code: external_not_allowed
  message: 'Note texts may not be sent to an external service: a person must set search.external to true, and the project must not forbid it.'
  enable: flowkit config search.external true
```

Поиск прошёл по словам, ничего не отправлено. Команда из `enable` здесь не поможет: запрещает проект.

Обратное отклоняется сразу при чтении файла. Иначе клонированный проект мог бы отправить куда-то заметки того, кто его читает:

<!-- run: fails -->
```sh
sed -i 's/external: false/external: true/' flowkit.yaml
flowkit search robotics "сила"
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'search/external: False was expected'
  details:
    label: search
    pointer: /external
    constraint: const
```

Под `search` проект может задать `semantic`, `model` и `external: false`. Адрес, ключ и число потоков есть только в настройках пользователя, поэтому проект не может ни перенаправить тексты, ни получить ключ.

## Что и кому отправляется

Получатель — адрес из `search.http.url`, конечная точка, совместимая с `/embeddings` от OpenAI, по `http` или `https`. Из проверенных — OpenRouter. FlowKit не требует `https`, потому что сервис может работать на этой же машине; для любого другого адреса `http` отправляет тексты и ключ без шифрования.

| Когда | Что |
|---|---|
| Каждый смысловой поиск | Запрос и все формулировки из `--also` |
| Поиск, для кусков без вектора | Куски заметок в экземплярах, где ищут, сколько [успеет за две секунды](search-index.md) |
| `flowkit index sync` или `rebuild` | Куски без вектора из **всех** экземпляров и закрытых работ |

Кусок состоит из заголовка заметки, заголовков над ним, `about` и текста. В одном запросе до 64 кусков, имя модели и ключ в заголовке `Authorization`. Проект, путь и имя заметки запрос не называет, но заголовок или текст могут сказать не меньше.

Не отправляются незарегистрированные файлы, незарегистрированные правки и файлы, которые [поиск пропускает](search-index.md). Исключить отдельные заметки или экземпляры нельзя: в проекте, который пользуется сервисом, уходит всё зарегистрированное. [Секрет](../concepts/secret.md), записанный кем-то в текст заметки, уходит вместе с ней.

Перенаправлению от сервиса FlowKit не следует и считает его сбоем, так что ни тексты, ни ключ не попадут по адресу, который никто не вводил.

## Какой ключ берётся

Первый из этих, у которого есть значение:

1. Переменная окружения, названная в `search.http.key_env`.
2. Секрет, названный в `search.http.key_secret`: сначала в хранилище пользователя, потом в хранилище проекта. Так проект не может подменить ключ пользователя.
3. `search.http.key`, сам ключ в `config.yaml`. `flowkit config` показывает его как `(hidden)`.

Сервису без ключа не нужно ничего из этого. Если переменная названа, а ни один из трёх способов не дал ключа, или названного секрета нет, когда до него доходит очередь, ничего не отправляется, код — `embedding_not_configured`. То есть отсутствующий секрет — ошибка даже при заданном `search.http.key`; чтобы взять тот ключ, уберите имя секрета. Ключ не появляется ни в ошибках, ни в ответах.

## Запасным путём сервис не бывает

| Ситуация | Что происходит |
|---|---|
| Локальной модели нет или она сломана, а сервис настроен и разрешён | Поиск по словам. Пока `search.semantic` равно `local`, сервис не спрашивают |
| Сервис молчит, не принимает ключ или отвечает не тем, что нужно | Поиск по словам, `embedding_failed` с хостом и моделью в `unavailable`. Локальная модель вместо него не берётся |
| Нет разрешения | Поиск по словам, `external_not_allowed` |
| Нет адреса или модели | Поиск по словам, `embedding_not_configured` |

Запрос считается неудачным, если за 60 секунд сервис не ответил. Ответ может занимать до 64 MiB. Неудавшийся смысловой поиск можно повторить как есть. Тексты неудачного запроса всё же могли дойти до сервиса.

## Как отозвать разрешение

<!-- run -->
```sh
sed -i '/^search:/d' flowkit.yaml
flowkit config search.external false
```

<!-- output -->
```
Stop search from sending the text of your notes to a remote service:
  setting: search.external

Type yes to go on: yes
key: search.external
value: false
```

Со следующей команды ничего не отправляется. Полученное сервисом остаётся у него, вернуть это FlowKit не может. Долгий `index sync`, который уже идёт, прочитал настройки при старте, и его нужно остановить через Ctrl+C.

## Когда FlowKit вообще пользуется сетью

| Команда | Зачем |
|---|---|
| `search`, `index` при `search.semantic: http` | Как описано выше |
| `fetch-model` | [Скачивает модель](search-models.md), текстов не отправляет |
| `install`, `sync`, `upgrade` с источником `git+…` | [Получает расширение](extension-sources.md) системным git |

Все остальные команды работают без сети. Это обещание не касается кода расширений: [операция](operation-call.md) или [программа](programs.md) может пользоваться сетью и отправить всё, что может прочитать. Поэтому человек [разрешает этот код](code-approval.md), прежде чем он запустится.

## Как заметить нарушение

`flowkit config` показывает настройки пользователя, `flowkit index status` — какая модель считает векторы: `embedder`, начинающийся с `http:`, значит сервис. Без трёх условий поиск должен работать так же с выдернутым сетевым кабелем. Нарушением были бы: соединение с сервисом при `search.semantic` равном `local` или `off`; файл проекта, из-за которого что-то отправилось без разрешения человека на этой машине; тексты, ушедшие не по адресу из `search.http.url`.
