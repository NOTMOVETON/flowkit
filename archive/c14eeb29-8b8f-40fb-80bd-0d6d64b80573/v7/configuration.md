---
id: c14eeb29-8b8f-40fb-80bd-0d6d64b80573
type: core.note@0.3.9
version: 7
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: f9841e0f-836d-4c14-b75c-d31ad82b986a
    version: 7
---
# Как CodeProcess использует Research в одном проекте?

> Нужен отчёт по задержкам DDS. Мы точно можем посчитать задержку у каждого кадра?

Из корня вики агент выбирает `work.code.discuss.architecture`. Если данных мало, он может поручить исследование координатору Research. Основной агент задаёт вопрос. Координатор проверяет источники сам или привлекает помощников. Решение об архитектуре остаётся в CodeProcess.

Ниже — проект интерфейса. Записи D7, сессии и результаты вымышлены. FlowKit 0.9.1 такой YAML не загружает.

## Зачем нужен use

В [пакете CodeProcess](../../../../examples/redesign/packages.yaml) десять навыков описаны по одному разу. Во время обсуждения агент может обратиться к трём из них.

```yaml
discuss:
  use: [scenarios, architecture, document]
```

Это подсказка о доступных действиях. Любой из них можно пропустить или повторить. Например, `discuss.architecture` означает «применить существующий навык `architecture` в ходе обсуждения». При прямом запросе `architecture` агент открывает тот же навык, но правила конкретного пути `discuss.architecture` остаются у обсуждения.

В старой записи `architecture: {target: architecture}` имя повторялось. Для местных ссылок достаточно одного имени. Расширенная запись нужна, когда само поручение отличается. Например, `implement.discuss` уточняет один вопрос в пределах реализации.

```yaml
implement:
  use:
    discuss:
      required_inputs: [basis, scope, authority]
      instructions: {assemble: [clarify]}
```

Все три поля определены в схеме `discuss`. На этом пути они обязательны. Сборка `clarify` напоминает вернуть решение ведущему реализации. Адрес `target` указываем, когда нужно связать короткое имя с другой целью.

## Как проект подключает исследование

В [настройках CodeProcess](../../../../examples/redesign/wiki.yaml) проект выбирает два Markdown-файла для текущей сессии. [Первый](../../../../examples/redesign/rules/research.md) объясняет, когда стоит исследовать предположение. [Второй](../../../../examples/redesign/rules/suborchestrator.md) объясняет, как поручить исследование подагенту.

```yaml
assemblies:
  when_to_research: {file: rules/research.md}
  suborchestrator: {file: rules/suborchestrator.md}
  evidence: {text: Record the DDS version next to each observation.}

use:
  research:
    target: home.research.investigate
    assemble: [when_to_research, suborchestrator]

instructions:
  discuss.architecture: {append: [use.research, evidence]}
```

`append` добавляет к `discuss.architecture` возможность вызвать Research и правило о версии. В `pet.code` такой настройки нет.

## Что увидит каждый агент

В месте `use.research` FlowKit автоматически собирает описание, вход и выход `investigate`. В каждом контракте сначала идёт исходный YAML целиком, затем пояснения из `assemble` по порядку. Следом идут местные правила вызова. Вот [точный текст с источниками](context.md) и порядок файлов для вызывающего агента.

```text
use.research
├── description   packages.yaml → investigate.description
├── inputs
│   ├── contracts/research-input.yaml
│   ├── research/scope-format.md
│   └── research/scope-meaning.md
├── outputs
│   ├── contracts/research-output.yaml
│   ├── research/answer.md
│   ├── research/sources.md
│   └── research/limits.md
└── assemble
    ├── rules/research.md
    └── rules/suborchestrator.md
```

По [собранной инструкции CodeProcess](../../../../examples/redesign/rendered/architecture.md) агент формулирует поручение на основании текущего обсуждения.

```yaml
use: research
inputs:
  question: Is the sender timestamp always present?
  scope: {file: inputs/d7.md}
```

В [инструкции исследователя](../../../../examples/redesign/rendered/investigate.md) видны значения поручения. Между `instructions` и `outputs` в описании `investigate` стоит `use: [check]`. Здесь появляется описание `check` и два блока YAML из [check-input.yaml](../../../../examples/redesign/contracts/check-input.yaml) и [check-output.yaml](../../../../examples/redesign/contracts/check-output.yaml). [Правило делегирования](../../../../examples/redesign/research/workers.md) объясняет, когда воспользоваться проверкой.

Один помощник проверяет [спецификацию и реализацию](../../../../examples/redesign/rendered/check-manual.md), другой — [запись измерений](../../../../examples/redesign/rendered/check-capture.md). Им переданы разные значения для одного [шаблона проверки](../../../../examples/redesign/research/check-records.md). Требование десяти источников относится к итоговому ответу Research.

## Если открыть Research напрямую

> Пользователь — Всегда ли есть метка отправки?
>
> Research — Какую версию и какие записи проверить?
>
> Пользователь — Возьми приложенные материалы D7.

Текущая сессия уже ведёт исследование на выбранной пользователем модели. Агент получает ту же [инструкцию сбора входов](../../../../examples/redesign/research/collect.md), что и делегированный координатор. Он извлекает известное из запроса и доступных материалов. У пользователя или родительского агента уточняет только пробелы. Сборку вызова из CodeProcess здесь никто не подключал. Запускать ещё одного координатора не требуется.

## Как исследование влияет на решение

В [примере с данными](../../../../examples/redesign/research.yaml) один помощник изучает спецификацию и реализацию, второй проверяет записи и тесты. Координатор собирает ответ по [контракту выхода](../../../../examples/redesign/contracts/research-output.yaml). Для этого примера в нём задан минимум десять источников.

```yaml
outputs:
  finding: В D7 метка отправки необязательна. У кадра 42 её нет.
  sources: [manual@2, format@1, sender@4, receiver@3, decoder@1,
            startup@2, capture@1, replay@3, test@5, checklist@2]
  limits: По одной записи неизвестно, как часто это бывает в эксплуатации.
```

Для выбора архитектуры агенту достаточно двух прямых оснований. Ноль мог бы выглядеть как измеренная задержка и исказил бы среднее.

```yaml
outputs:
  design: Если метки нет, показать «нет данных» и исключить кадр из среднего.
  evidence: [manual@2, capture@1]
  limits: Наличие метки само по себе не подтверждает синхронизацию часов.
```

После согласования `discuss` возвращает `decision: missing-time@2`. Это второе из десяти решений, которые затем вошли в [одну реализацию](process.md).

## Другие местные правила

В рабочем проекте `discuss` получает [правило публикации согласованной документации](../../../../examples/redesign/rules/publish.md). Оно не переходит автоматически к `discuss.architecture`. Для `implement.prepare` настройка `replace: {handoff: team}` подставляет [поручение коллеге через Трекер](../../../../examples/redesign/rules/team.md) на место обычной передачи задания агенту. Задание, план и критерии сохраняются. Ссылка на поручение подтверждает только его передачу.

Для разового поручения «только в этот раз передай задачу коллеге» агент открывает `work.tasks.organize` с карты и возвращает черновик. Для записи в Трекер требуется подтверждение конкретной операции. Местные настройки не меняются.

## Где лежат код, документация и правила

В [примере с DDS](../../../../examples/redesign/research.yaml) путь к коду — `../dds-client`, к документации — `work/dds`. Оба заданы от корня вики. Человек остаётся в корневой сессии. Путь до рабочей копии не даёт разрешения на запись.

Предлагаем хранить в `project.md` описание продукта, его пользователей, задачи и границы. В `AGENTS.md` нужны инструкции агенту именно для этого проекта. Например, где запускать проверки времени и почему нельзя писать на работающего робота. Эти правила должны быть доступны и при работе из корня вики. Пути к источникам задаём явно, чтобы поиск документации не зависел от каталога кода. Состав файлов и способ учёта дополнительных правил репозитория ещё обсудим.

## Что заимствуем из текущего FlowKit

В `code-process@0.8.0` раздел `shared` файла `extension/process.yaml` уже собирает `base`, `task`, `writing` и `delivery` из именованных частей. Движок [раскрывает](../../../../flowkit/runtime/assembly.py) `assembly` по порядку, читает текст и файлы, поддерживает ссылки `include`, шаблоны `render` и обнаруживает циклы. Местные инструкции добавляются к полному тексту навыка. В новом примере сохраняем возможность собирать и переиспользовать части, а точный синтаксис ссылок и шаблонов пока оставляем открытым.

При проверке конфигурации стоит показывать путь и цепочку имён, если исчезла часть сборки, замена неоднозначна или группа ссылается на себя. Если после обновления исчез `handoff`, агент должен увидеть конфликт до выдачи задания. Возврат к прежнему исполнителю по умолчанию в таком случае опасен.

[Договорённости](decisions.md) · [Карта обсуждения](README.md)
