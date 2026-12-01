# Итог сессии · макет

```text
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Сессия 756856a24ecd439890542dfc5b4263d5 (alpha) ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
├── 1  flowkit session open alpha --context
├── 2  flowkit --format yaml work create alpha --input-file blue-work.yaml
├── 3  flowkit work start alpha w1 --note "Записываем метку и проверяем результат"
├── 4  flowkit skill instructions alpha create-marker.marker
├── 5  flowkit --format yaml work create alpha --parent w1 --input-file check-bytes.yaml
│       ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
│   ┕━━━┫ Сессия 6f8f72f97d84422681fe9e734a8c12a4 (alpha) ┃
│       ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
│       ├── 5.1  flowkit session open alpha
│       ├── 5.2  flowkit work show alpha w2
│       ├── 5.3  flowkit work start alpha w2 --note "Организуем независимое чтение"
│       ├── 5.4  flowkit skill instructions alpha create-marker.marker.inspect.check
│       ├── 5.5  flowkit skill brief alpha create-marker.marker.inspect.check.compare
│       │       ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
│       │   ┕━━━┫ Сессия 002b07b6b72340d59e65e79de0bdaf40 (alpha) ┃
│       │       ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
│       │       ├── 5.5.1  flowkit session open alpha
│       │       ├── 5.5.2  flowkit work show alpha w2
│       │       └── 5.5.3  flowkit skill instructions alpha create-marker.marker.inspect.check.compare
│       └── 5.6  flowkit close w2 --note "Прочитаны четыре байта BLUE, значение совпало"
├── 6  flowkit work update alpha w1 --revision 2 --situation "Проверка пройдена. Ждём ревью человека"
├── 7  flowkit work show alpha w1
└── 8  flowkit work list alpha
```

## Последовательность ответов

- Сессия 756856a24ecd439890542dfc5b4263d5 (alpha) · [1](#reply-1) → [2](#reply-2) → [3](#reply-3) → [4](#reply-4) → [5](#reply-5) → [6](#reply-6) → [7](#reply-7) → [8](#reply-8)
- Сессия 6f8f72f97d84422681fe9e734a8c12a4 (alpha) · [5.1](#reply-5-1) → [5.2](#reply-5-2) → [5.3](#reply-5-3) → [5.4](#reply-5-4) → [5.5](#reply-5-5) → [5.6](#reply-5-6)
- Сессия 002b07b6b72340d59e65e79de0bdaf40 (alpha) · [5.5.1](#reply-5-5-1) → [5.5.2](#reply-5-5-2) → [5.5.3](#reply-5-5-3)

<a id="command-1"></a>
### 1 · session open alpha

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit session open alpha --context
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`mock-alpha/process.yaml`](#src-10)
- [`core/skills/flowkit/SKILL.md`](#src-12)
- [`mock-root/project/shared.md`](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-root/project/shared.md)
- [`mock-branch/project/shared.md`](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-branch/project/shared.md)
- [`alpha/project/project.md`](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/alpha/project/project.md)
- [`alpha/project/style.md`](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/alpha/project/style.md)
- [`alpha/work/tree.yaml`](#src-15)

**Порядок сборки**

1. `alpha/instance.yaml → mock-alpha/process.yaml → context.entry`
2. `core/skills/flowkit/SKILL.md`
3. `mock-root/project/shared.md`
4. `mock-branch/project/shared.md`
5. `alpha/project/project.md`
6. `alpha/project/style.md`
7. `alpha/work/tree.yaml → активные корни`

</details>

<a id="reply-1"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
Сессия 756856a24ecd439890542dfc5b4263d5 (alpha)

Запрашивайте работы командой flowkit work list, а полный навык — командой flowkit skill instructions. Сохраняйте итог исполнителя в выбранной работе.

ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.

BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.

ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную запись.

ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.

Активных работ нет.
```

</details>

<a id="command-2"></a>
### 2 · work create alpha

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit --format yaml work create alpha --input-file blue-work.yaml --session 756856a24ecd439890542dfc5b4263d5
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`blue-work.yaml`](#src-13)
- [`alpha/work/tree.yaml`](#src-15)

**Вход команды**

```yaml
title: Записать метку BLUE
description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого чтения.
main_question: По каким признакам можно принять записанную метку?
questions:
- В каких случаях создание файла нужно остановить?
- Как убедиться, что в конце BLUE нет перевода строки?
- Что предъявить человеку для ревью среза?
current_state: Согласованы новый файл и точные байты. Требуется независимая проверка и ревью человека.
```

**Порядок сборки**

1. `blue-work.yaml → поля работы`
2. `alpha/work/tree.yaml → свободный ID w1`
3. `work.create → YAML`

</details>

<a id="reply-2"></a>
<details>
<summary>Ответ агенту · YAML</summary>

```yaml
ok: true
operation: work.create
result:
  id: w1
  parent: null
  title: Записать метку BLUE
  description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого чтения.
  main_question: По каким признакам можно принять записанную метку?
  questions:
  - В каких случаях создание файла нужно остановить?
  - Как убедиться, что в конце BLUE нет перевода строки?
  - Что предъявить человеку для ревью среза?
  status: open
  current_state: Согласованы новый файл и точные байты. Требуется независимая проверка и ревью человека.
  revision: 1
```

</details>

<a id="command-3"></a>
### 3 · work start alpha w1

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit work start alpha w1 --note "Записываем метку и проверяем результат" --session 756856a24ecd439890542dfc5b4263d5
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`alpha/work/tree.yaml`](#src-15)

**Порядок сборки**

1. `w1@1 + текст --note → в работе, редакция 2`
2. `work.start → Markdown`

</details>

<a id="reply-3"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
**w1 · Записать метку BLUE**
В работе · редакция 2
Записываем метку и проверяем результат
```

</details>

<a id="command-4"></a>
### 4 · skill instructions alpha create-marker.marker

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit skill instructions alpha create-marker.marker --session 756856a24ecd439890542dfc5b4263d5
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`mock-alpha/process.yaml`](#src-10)
- [`alpha/project/style.md`](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/alpha/project/style.md)
- [`mock-alpha/skills/marker/SKILL.md`](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/skills/marker/SKILL.md)

**Порядок сборки**

1. `create-marker → marker → полная сборка`
2. `alpha/project/style.md`
3. `mock-alpha/process.yaml → brief`
4. `mock-alpha/skills/marker/SKILL.md → body`

</details>

<a id="reply-4"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.

Получите путь и ожидаемую метку. Верните путь и прочитанное значение.

Получи точное назначение, открой prepare, выполни запись по его правилам и передай проверку через inspect. Внешний файл должен содержать ровно marker в UTF-8.
```

</details>

<a id="command-5"></a>
### 5 · work create alpha

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit --format yaml work create alpha --parent w1 --input-file check-bytes.yaml --session 756856a24ecd439890542dfc5b4263d5
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`check-bytes.yaml`](#src-14)
- [`alpha/work/tree.yaml`](#src-15)

**Вход команды**

```yaml
title: Проверить содержимое файла
description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой последовательностью.
main_question: Читает ли потребитель ровно четыре байта BLUE?
questions:
- Каковы длина и фактические байты файла?
- Есть ли лишний пробел или перевод строки?
current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
```

**Порядок сборки**

1. `--parent w1 → открытая работа w1`
2. `check-bytes.yaml → поля ребёнка`
3. `alpha/work/tree.yaml → свободный ID w2`
4. `work.create → YAML`

</details>

<a id="reply-5"></a>
<details>
<summary>Ответ агенту · YAML</summary>

```yaml
ok: true
operation: work.create
result:
  id: w2
  parent: w1
  title: Проверить содержимое файла
  description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой последовательностью.
  main_question: Читает ли потребитель ровно четыре байта BLUE?
  questions:
  - Каковы длина и фактические байты файла?
  - Есть ли лишний пробел или перевод строки?
  status: open
  current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
  revision: 1
```

</details>

<a id="command-5-1"></a>
### 5.1 · session open alpha

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit session open alpha --parent 756856a24ecd439890542dfc5b4263d5 --parent-call c0251f4c4dcf4cb595e82e200ac61cef
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)

**Порядок сборки**

1. `alpha/instance.yaml → проект alpha`
2. `session.open → ключ дочерней сессии`

</details>

<a id="reply-5-1"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
Сессия 6f8f72f97d84422681fe9e734a8c12a4 (alpha)
```

</details>

<a id="command-5-2"></a>
### 5.2 · work show alpha w2

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit work show alpha w2 --session 6f8f72f97d84422681fe9e734a8c12a4
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`alpha/work/tree.yaml`](#src-15)

**Порядок сборки**

1. `w2@1 → название, положение дел, описание и вопросы`
2. `work.show → Markdown`

</details>

<a id="reply-5-2"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
**w2 · Проверить содержимое файла**
Открыто · редакция 1
Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.

Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой последовательностью.

Читает ли потребитель ровно четыре байта BLUE?
1. Каковы длина и фактические байты файла?
2. Есть ли лишний пробел или перевод строки?
```

</details>

<a id="command-5-3"></a>
### 5.3 · work start alpha w2

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit work start alpha w2 --note "Организуем независимое чтение" --session 6f8f72f97d84422681fe9e734a8c12a4
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`alpha/work/tree.yaml`](#src-15)

**Порядок сборки**

1. `w2@1 + текст --note → в работе, редакция 2`
2. `work.start → Markdown`

</details>

<a id="reply-5-3"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
**w2 · Проверить содержимое файла**
В работе · редакция 2
Организуем независимое чтение
```

</details>

<a id="command-5-4"></a>
### 5.4 · skill instructions alpha create-marker.marker.inspect.check

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit skill instructions alpha create-marker.marker.inspect.check --session 6f8f72f97d84422681fe9e734a8c12a4
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`mock-alpha/process.yaml`](#src-10)
- [`beta-local/instance.yaml`](#src-9)
- [`mock-beta/process.yaml`](#src-11)
- [`alpha/project/style.md`](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/alpha/project/style.md)
- [`mock-beta/skills/verify-marker/SKILL.md`](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/verify-marker/SKILL.md)

**Порядок сборки**

1. `create-marker.marker.inspect.check → verifier → beta-local/verify-marker`
2. `alpha/project/style.md`
3. `mock-beta/skills/verify-marker/SKILL.md → body`

</details>

<a id="reply-5-4"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.

Прочитай сохранённый input. Открой compare, прочитай файл одним вызовом своего инструмента и верни path, actual и matches.
```

</details>

<a id="command-5-5"></a>
### 5.5 · skill brief alpha create-marker.marker.inspect.check.compare

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit skill brief alpha create-marker.marker.inspect.check.compare --session 6f8f72f97d84422681fe9e734a8c12a4
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`mock-alpha/process.yaml`](#src-10)
- [`beta-local/instance.yaml`](#src-9)
- [`mock-beta/process.yaml`](#src-11)

**Порядок сборки**

1. `create-marker.marker.inspect.check → verify-marker.use.compare`
2. `mock-beta/process.yaml → brief`

</details>

<a id="reply-5-5"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
Получите expected и actual. Сравните байты одним чтением и верните matches.
```

</details>

<a id="command-5-5-1"></a>
### 5.5.1 · session open alpha

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit session open alpha --parent 6f8f72f97d84422681fe9e734a8c12a4 --parent-call c678d396f9984272a2020f49b33a7471
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)

**Порядок сборки**

1. `alpha/instance.yaml → проект alpha`
2. `session.open → ключ дочерней сессии`

</details>

<a id="reply-5-5-1"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
Сессия 002b07b6b72340d59e65e79de0bdaf40 (alpha)
```

</details>

<a id="command-5-5-2"></a>
### 5.5.2 · work show alpha w2

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit work show alpha w2 --session 002b07b6b72340d59e65e79de0bdaf40
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`alpha/work/tree.yaml`](#src-15)

**Порядок сборки**

1. `w2@2 → название, положение дел, описание и вопросы`
2. `work.show → Markdown`

</details>

<a id="reply-5-5-2"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
**w2 · Проверить содержимое файла**
В работе · редакция 2
Организуем независимое чтение

Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой последовательностью.

Читает ли потребитель ровно четыре байта BLUE?
1. Каковы длина и фактические байты файла?
2. Есть ли лишний пробел или перевод строки?
```

</details>

<a id="command-5-5-3"></a>
### 5.5.3 · skill instructions alpha create-marker.marker.inspect.check.compare

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit skill instructions alpha create-marker.marker.inspect.check.compare --session 002b07b6b72340d59e65e79de0bdaf40
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`mock-alpha/process.yaml`](#src-10)
- [`beta-local/instance.yaml`](#src-9)
- [`mock-beta/process.yaml`](#src-11)
- [`alpha/project/style.md`](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/alpha/project/style.md)
- [`mock-beta/skills/compare/SKILL.md`](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/compare/SKILL.md)

**Порядок сборки**

1. `create-marker.marker.inspect.check.compare → beta-local/compare`
2. `alpha/project/style.md`
3. `mock-beta/process.yaml → brief`
4. `mock-beta/skills/compare/SKILL.md → body`

</details>

<a id="reply-5-5-3"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.

Получите expected и actual. Сравните байты одним чтением и верните matches.

Сравни строки побайтно в UTF-8. Сохрани значимость регистра, пробелов и завершающего перевода строки. Передай matches как boolean.
```

</details>

<a id="command-5-6"></a>
### 5.6 · close w2

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit close w2 --note "Прочитаны четыре байта BLUE, значение совпало" --session 6f8f72f97d84422681fe9e734a8c12a4
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`alpha/work/tree.yaml`](#src-15)

**Порядок сборки**

1. `w2@2 → активных детей нет`
2. `--note → итог, выполнено, редакция 3`
3. `work.close → Markdown`

</details>

<a id="reply-5-6"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
**w2 · Проверить содержимое файла**
Выполнено · редакция 3
Прочитаны четыре байта BLUE, значение совпало
```

</details>

<a id="command-6"></a>
### 6 · work update alpha w1

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit work update alpha w1 --revision 2 --situation "Проверка пройдена. Ждём ревью человека" --session 756856a24ecd439890542dfc5b4263d5
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`alpha/work/tree.yaml`](#src-15)

**Порядок сборки**

1. `w1@2 + --situation → в работе, редакция 3`
2. `work.update → Markdown`

</details>

<a id="reply-6"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
**w1 · Записать метку BLUE**
В работе · редакция 3
Проверка пройдена. Ждём ревью человека
```

</details>

<a id="command-7"></a>
### 7 · work show alpha w1

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit work show alpha w1 --session 756856a24ecd439890542dfc5b4263d5
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`alpha/work/tree.yaml`](#src-15)

**Порядок сборки**

1. `w1@3 → положение дел, описание и вопросы`
2. `w2@3 → дочерняя работа и её итог`
3. `work.show → Markdown`

</details>

<a id="reply-7"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
**w1 · Записать метку BLUE**
В работе · редакция 3
Проверка пройдена. Ждём ревью человека

Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого чтения.

По каким признакам можно принять записанную метку?
1. В каких случаях создание файла нужно остановить?
2. Как убедиться, что в конце BLUE нет перевода строки?
3. Что предъявить человеку для ревью среза?

Дочерние работы
- w2 · Проверить содержимое файла · выполнено. Прочитаны четыре байта BLUE, значение совпало
```

</details>

<a id="command-8"></a>
### 8 · work list alpha

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace`

```sh
/home/dmitriy/.local/bin/flowkit work list alpha --session 756856a24ecd439890542dfc5b4263d5
```
<details>
<summary>Прочитанные файлы и сборка</summary>

**Прочитанные файлы**

- [`alpha/instance.yaml`](#src-8)
- [`alpha/work/tree.yaml`](#src-15)

**Порядок сборки**

1. `активные корни → w1@3`
2. `дети активного корня → w2@3`
3. `work.list → Markdown`

</details>

<a id="reply-8"></a>
<details>
<summary>Ответ агенту · Markdown</summary>

```markdown
w1 · Записать метку BLUE · в работе
    Проверка пройдена. Ждём ревью человека
    └── w2 · Проверить содержимое файла · выполнено
            Прочитаны четыре байта BLUE, значение совпало
```

</details>

## Файлы макета

<a id="src-8"></a>
<details>
<summary>alpha/instance.yaml</summary>

```yaml
id: alpha
parent: mock-branch
connections: {verifier: beta-local}
resources: {work_tree: work/tree.yaml}
```

</details>

<a id="src-9"></a>
<details>
<summary>beta-local/instance.yaml</summary>

```yaml
id: beta-local
extension: mock-beta@0.3.0
```

</details>

<a id="src-10"></a>
<details>
<summary>mock-alpha/process.yaml</summary>

```yaml
context:
  entry: [flowkit, root, branch, project, style, works]
skills:
  create-marker:
    use:
      marker:
        target: marker
  marker:
    source: skills/marker/SKILL.md
    brief: "Получите путь и ожидаемую метку. Верните путь и прочитанное значение."
    use:
      inspect:
        target: inspect
  inspect:
    use:
      check:
        target: connection:verifier/verify-marker
```

</details>

<a id="src-11"></a>
<details>
<summary>mock-beta/process.yaml</summary>

```yaml
skills:
  verify-marker:
    source: skills/verify-marker/SKILL.md
    use:
      compare:
        target: compare
        brief: "Получите expected и actual. Сравните байты одним чтением и верните matches."
  compare:
    source: skills/compare/SKILL.md
```

</details>

<a id="src-12"></a>
<details>
<summary>core/skills/flowkit/SKILL.md</summary>

```markdown
Запрашивайте работы командой flowkit work list, а полный навык — командой flowkit skill instructions. Сохраняйте итог исполнителя в выбранной работе.
```

</details>

<a id="src-13"></a>
<details>
<summary>blue-work.yaml</summary>

```yaml
title: Записать метку BLUE
description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого чтения.
main_question: По каким признакам можно принять записанную метку?
questions:
- В каких случаях создание файла нужно остановить?
- Как убедиться, что в конце BLUE нет перевода строки?
- Что предъявить человеку для ревью среза?
current_state: Согласованы новый файл и точные байты. Требуется независимая проверка и ревью человека.
```

</details>

<a id="src-14"></a>
<details>
<summary>check-bytes.yaml</summary>

```yaml
title: Проверить содержимое файла
description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой последовательностью.
main_question: Читает ли потребитель ровно четыре байта BLUE?
questions:
- Каковы длина и фактические байты файла?
- Есть ли лишний пробел или перевод строки?
current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
```

</details>

<a id="src-15"></a>
<details>
<summary>alpha/work/tree.yaml · до первой команды</summary>

```yaml
format: 1
works: {}
```

</details>
