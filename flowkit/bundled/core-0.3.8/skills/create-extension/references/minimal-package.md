# Минимальный пакет: проверить читательскую заметку

Один навык `check-excerpt` для двух проектов: `reading-print` и `reading-ebook`. Оба проверяют, сможет ли другой читатель найти отрывок и отличить цитату от вывода читателя. Способ указать место в издании — правило проекта, а не режим пакета. Варианты шаблона различаются только тем, нужно ли хранить проверенные заметки в карте материалов.

## Собрать пакет

Понадобятся FlowKit CLI 0.8.1 со встроенным `core@0.3.8` и `python3` с PyYAML для чтения квитанции в последнем блоке. Выполняйте блоки Bash по порядку в одной оболочке. Первый блок создаёт временный каталог, в котором пакет, рабочее пространство и каталог проектов находятся рядом, а не внутри друг друга.

```bash
set -euo pipefail
cd "$(mktemp -d)"
mkdir -p reading-notes/skills/check-excerpt reading-notes/templates/project projects

cat > reading-notes/extension.yaml <<'YAML'
id: reading-notes
version: '1.0.0'
dependencies: [core@0.3.8]
process: process.yaml
processes:
  check-excerpt:
    when: Читатель хочет проверить отрывок, прежде чем им поделиться.
    input: Издание, указатель места по правилу проекта, цитата и вывод читателя.
    method: Примените навык check-excerpt с правилом указания места в этом проекте.
    result: Ссылка, по которой можно найти отрывок, и отдельно помеченные цитата и вывод читателя.
    stop: Остановитесь, когда обе проверки пройдены, или укажите недостающий вход без догадок.
context:
  views:
    entry:
      render:
        data: {skills: '$process.skills'}
        template: 'pkg:core@0.3.8/templates/skill-catalog.md'
project_templates:
  reading:
    description: Проверка отрывков без регистрации заметок.
    language_question: На каком языке отвечать и писать новые материалы?
    config: [templates/project/context.yaml]
    files:
      locator.md:
        source: templates/project/locator.md
        description: Правило указания места в издании. Уточните, как найти отрывок, и сохраните правило о языке.
  reading-with-notes:
    description: Проверка отрывков с регистрацией выбранных результатов как заметок.
    language_question: На каком языке отвечать и писать новые материалы?
    config: [templates/project/context.yaml, templates/project/notes.yaml]
    files:
      locator.md:
        source: templates/project/locator.md
        description: Правило указания места в издании. Уточните, как найти отрывок, и сохраните правило о языке.
YAML

cat > reading-notes/templates/project/context.yaml <<'YAML'
context:
  views:
    locator: {file: 'instance:/locator.md'}
YAML

cat > reading-notes/templates/project/notes.yaml <<'YAML'
resources:
  material_map: map.yaml
  roles:
    notes:
      directory: notes
      types: {core.note@0.3.7: {}}
YAML

cat > reading-notes/templates/project/locator.md <<'MARKDOWN'
# Правило цитирования для {{project}}

Язык ответов и новых материалов: {{language}}.

Запишите, какой указатель поможет другому читателю найти отрывок.
MARKDOWN

cat > reading-notes/process.yaml <<'YAML'
skills:
  check-excerpt:
    source: skills/check-excerpt/SKILL.md
    views:
      header:
        render:
          data: {skills: '$skill.metadata'}
          template: 'pkg:core@0.3.8/templates/skill-catalog.md'
      brief:
        text: Передайте издание, указатель места, цитату и вывод. Верните ссылку и раздельно подпишите цитату и вывод или укажите недостающий вход.
      full:
        assembly: [contract, locator, steps]
        contract: {include: 'skill:/brief'}
        locator: {include: 'context:project/locator'}
        steps: {file: 'skill:/source#/body'}
YAML

cat > reading-notes/skills/check-excerpt/SKILL.md <<'MARKDOWN'
---
name: check-excerpt
description: Проверяет, можно ли найти отрывок и не смешаны ли слова автора с выводом читателя.
---

Сверьте издание и указатель места с правилом проекта. Если не хватает обязательного входа, назовите его и остановитесь. Не переносите указатели между изданиями и не сохраняйте непроверенный результат.

Ответьте на языке проекта. Верните отдельно ссылку на отрывок, слова автора (переданную цитату) и вывод читателя (переданный вывод). Для русского ответа используйте подписи «Ссылка», «Автор» и «Читатель». Не утверждайте, что проверили источник, которого не видели.
MARKDOWN
```

Оба варианта создают `locator.md` в корне проекта. Фрагмент `context.yaml` открывает его как представление `locator`, поэтому язык и способ указания места доступны и в контексте проекта, и в полной инструкции навыка. Только `reading-with-notes` подключает `notes.yaml` с картой `map.yaml` и ролью `notes`. CLI создаёт пустую карту, но не создаёт заметок. Дерево работ и план здесь не нужны.

## Создать, уточнить и зарегистрировать проекты

В примере читатель бумажного издания хочет сохранять заметки, а читатель электронного — нет. К любому изданию подходит любой вариант. После `project templates` агент берёт вопрос выбранного варианта и спрашивает пользователя, если ответ ещё неизвестен. Здесь для обоих проектов уже выбран русский. В реальной работе подставьте согласованный ответ вместо `русский`; для старого варианта без вопроса не передавайте `--language`.

```bash
flowkit init ./workspace
flowkit --workspace ./workspace install ./reading-notes
flowkit --workspace ./workspace project templates reading-notes@1.0.0
flowkit --workspace ./workspace project create reading-notes@1.0.0 reading-with-notes reading-print ./projects/print --language русский
flowkit --workspace ./workspace project create reading-notes@1.0.0 reading reading-ebook ./projects/ebook --language русский

test -f projects/print/map.yaml
test ! -e projects/ebook/map.yaml

set_locator() {
  local path=$1 id=$2 rule=$3 locator=$4
  local prompt='Запишите, какой указатель поможет другому читателю найти отрывок.'
  local language_rule='Язык ответов и новых материалов: русский.'
  local text
  text=$(<"$path/locator.md")
  [[ $text == *"# Правило цитирования для $id"* && $text == *"$language_rule"* && $text == *"$prompt"* ]]
  printf '%s\n' "${text/"$prompt"/"$rule"}" > "$path/locator.md"
  printf '\nsettings:\n  check-excerpt:\n    input: Издание, %s, цитата и вывод читателя.\n' "$locator" >> "$path/instance.yaml"
}
set_locator projects/print reading-print 'Укажите номер страницы печатного издания.' 'номер страницы печатного издания'
set_locator projects/ebook reading-ebook 'Укажите главу и заголовок раздела, а не номер страницы.' 'глава и заголовок раздела'

flowkit --workspace ./workspace register ./projects/print
flowkit --workspace ./workspace register ./projects/ebook

for project in reading-print reading-ebook; do
  flowkit --workspace ./workspace context "$project"
  flowkit --workspace ./workspace processes "$project" check-excerpt
  flowkit --workspace ./workspace context "$project" --view locator
  flowkit --workspace ./workspace skill describe "$project" check-excerpt
  flowkit --workspace ./workspace session open "$project" --skill check-excerpt
done
```

Функция заменяет только строку-подсказку в `locator.md` и сохраняет подставленные ID проекта и язык. Дополнение `settings.check-excerpt` уточняет только `input` процесса. Сверьте выдачу: проекты предлагают один и тот же навык и одинаковый `brief`, но `processes`, представление `locator` и полная инструкция требуют номер страницы для бумажного издания или главу и заголовок раздела для электронного. Оба проекта показывают русский язык в `locator`.

Проверьте на вымышленном «Портовом журнале». Цитата: «Восточные ворота открываются на рассвете». Вывод читателя: «Полагаю, что время прибытия назначают заранее». Для бумажного проекта передайте издание «печатное, 2020» и страницу 12: ожидайте «Ссылка: Портовый журнал, печатное издание 2020 года, с. 12» и отдельные строки «Автор» и «Читатель». Для электронного проекта передайте издание «электронное, 2021» и «глава 2, раздел „Прибытие“»: ожидайте такой же порядок и указатель для этого издания. Если в электронном проекте передать только страницу 12 вместо главы и раздела, исполнитель должен назвать недостающие данные, не угадывать и не сохранять заметку. Проверьте это на исполнителе: одна выдача инструкций не доказывает правильность ответа.

## Дополнительно: сохранить результат для бумажного издания

Шаблон бумажного проекта уже создал карту и разрешил тип `core.note@0.3.7` из зависимости. Сначала откройте путь через `material open`, затем напишите файл и сохраните его. Блок сохраняет готовый вымышленный результат проверки независимо от ручного прогона с исполнителем.

```bash
session=$(flowkit --workspace ./workspace --format yaml session open reading-print |
  python3 -c 'import sys, yaml; print(yaml.safe_load(sys.stdin)["result"]["session"])')
flowkit --workspace ./workspace material open reading-print notes/east-gate.md --session "$session"
mkdir -p projects/print/notes
cat > projects/print/notes/east-gate.md <<'MARKDOWN'
# Восточные ворота

Ссылка: Портовый журнал, печатное издание 2020 года, с. 12
Автор: «Восточные ворота открываются на рассвете».
Читатель: Полагаю, что время прибытия назначают заранее.
MARKDOWN
flowkit --workspace ./workspace material save reading-print notes/east-gate.md --session "$session"
```

Ожидайте новую редакцию `ID@1`, путь `notes/east-gate.md` и ревизию карты `2`. Сохраните точную ссылку из квитанции. Сам файл — обычный Markdown: не вписывайте в него ID, версию, тип или отметку приёмки. Сохранение не означает, что человек принял результат.
