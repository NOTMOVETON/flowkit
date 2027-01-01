# Как искать по смыслу через внешний сервис?

Укажите FlowKit сервис с OpenAI-совместимым адресом `/embeddings` через `flowkit config`, сохраните его ключ и разрешите отправку: `flowkit config search.external true`. С этого момента текст ваших заметок и то, что вы ищете, уходят на этот сервис. Всё это делаете вы в терминале: ни агент, ни проект это не включат.

```mermaid
sequenceDiagram
    participant y as Вы
    participant f as FlowKit
    participant s as Внешний сервис
    y->>f: config search.semantic http, url, model
    y->>f: ключ и search.external true
    y->>f: index sync
    f->>s: фрагменты заметок порциями
    s-->>f: векторы
    y->>f: search
    f->>s: текст вопроса
    s-->>f: вектор вопроса
    f-->>y: находки, сравнение векторов здесь
```

Вы владелец. Вы хотите смысловой поиск, но не хотите [запускать модель у себя](search-by-meaning.md), и согласны, что заметки покинут машину: [когда текст заметки может её покинуть](../contracts/note-texts-leaving.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
printf '# Задержка контура\n\nЗадержка контура управления не больше 5 мс.\n' > robotics/latency.md
flowkit register robotics latency.md
-->

## Поставить пакеты

Векторы вычисляет сервис, но хранит и сравнивает их FlowKit здесь, и для этого нужен NumPy. В базовой установке его нет, поэтому поставьте программу с пакетами поиска:

```sh
~/flowkit/scripts/install.sh --force --semantic
```

Без них поиск сообщает `semantic_not_installed` и для сервиса. Модель не скачивается.

## Назвать сервис

<!-- run -->
```sh
cd ~/wiki
flowkit config search.semantic http
flowkit config search.http.url https://openrouter.ai/api/v1/embeddings
flowkit config search.http.model openai/text-embedding-3-small
```

<!-- output -->
```
...
  setting: search.http.model
  now: not set
  new: openai/text-embedding-3-small

Type yes to go on: yes
key: search.http.model
value: openai/text-embedding-3-small
unavailable:
- method: semantic
  available: false
  code: external_not_allowed
  message: 'Note texts may not be sent to an external service: a person must set search.external to true.'
  enable: flowkit config search.external true
```

Укажите адрес сервиса с `http://` или `https://` без имени пользователя и пароля. Имя модели берите у сервиса. OpenRouter, например, пишет перед моделью поставщика. Настройки ваши и действуют во всех ваших проектах, в сами проекты они не записываются. Пока ничего не отправлено: до разрешения поиск идёт только по словам и говорит почему.

<!-- run -->
```sh
flowkit search robotics "задержка контура"
```

<!-- output -->
```
...
methods:
- lexical
unavailable:
- method: semantic
  code: external_not_allowed
...
```

## Сохранить ключ и разрешить отправку

```sh
flowkit set-secret openrouter-api-key --user
flowkit config search.http.key_secret openrouter-api-key
flowkit config search.external true
flowkit index sync
```

`set-secret` спрашивает ключ, не показывая его. `--user` кладёт его в вашу личную папку для всех проектов, и FlowKit смотрит туда первым, чтобы проект не мог подставить свою учётную запись вместо вашей. `allow-secret` для него не нужен. Вместо сохранённого секрета `search.http.key_env` может называть переменную окружения; заданная переменная важнее `key_secret`. Сервису без ключа ключ не нужен: не задавайте ни одну из двух настроек. Названный, но отсутствующий ключ — ошибка: [какой ключ берётся](../contracts/note-texts-leaving.md).

`flowkit config search.external true` спрашивает такими словами, называя сервис:

```
Allow search to send the text of your notes, and what is searched for, to an external service:
  service: https://openrouter.ai/api/v1/embeddings
  when: you or a project choose the remote service with search.semantic: http
  setting: search.external
```

После вашего `yes` команда `flowkit index sync` отправляет заметки всего проекта, а не только `robotics`. Против настоящего сервиса эти команды для этой заметки не запускались.

## Проверить результат

`flowkit index` показывает `semantic` с `available: true` и `embedder` с вашим адресом и моделью, а `index sync` сообщает `embedded_chunks`, равное `chunks`. Прогон против сервиса-заглушки на той же машине напечатал для двух заметок:

```
...
  semantic:
    available: true
...
    embedded_chunks: 2
    embedded_now: 2
```

а `search` после этого называл `semantic` в `found_by` находок и в `methods`. Цель достигнута, когда вопрос другими словами, чем в заметке, её находит.

Фрагменты уходят порциями не больше 64, и только новые и изменённые. Если сменить `search.http.url` или `search.http.model`, векторы всех заметок вычисляются и оплачиваются заново; ответ `config` показывает их в `waiting`.

## Проект, который это запрещает

Ваше разрешение действует на все ваши проекты. Проект, чьи заметки должны остаться дома, говорит это в своём `flowkit.yaml`, и ваши настройки тут не важны:

```yaml
search: {external: false}
```

В таком проекте на смысл поиск отвечает `external_not_allowed`, говорит, что запрещает проект, и находит по словам. Проект может только запрещать: `external: true` в `flowkit.yaml` отвергается, и проект не открывается, пока это не исправят.

## Когда сервис не отвечает

Если одновременно не хватает нескольких настроек, исправьте то, что названо в `unavailable`, и повторите `flowkit index status`. Ответ покажет [следующий шаг настройки](../contracts/note-texts-leaving.md#запасным-путём-сервис-не-бывает) или отметит `semantic` как доступный.

| Код | Что значит | Что делать |
|---|---|---|
| `external_not_allowed` | вы не разрешили отправку или проект её запрещает | команда из `enable`. Если её нет, запрещает проект |
| `embedding_not_configured` | адрес отсутствует или неверен, не задана модель или недоступен названный ключ | выполнить команду из `enable`, если она есть. Иначе исправить то, что названо в сообщении |
| `embedding_failed` | сервис недоступен или отказал | прочитать причину в сообщении |
| `semantic_not_installed` | нет NumPy | поставить с `--semantic` |

Запрос ждёт не больше 60 секунд, по перенаправлению FlowKit не идёт. Ни одна из этих ошибок не останавливает поиск по словам.

Чтобы прекратить отправку: `flowkit config search.external false`, или `flowkit config search.semantic local`, чтобы снова считать у себя. Уже отправленное остаётся у сервиса. Все настройки: [config.yaml](../contracts/config-yaml.md).
