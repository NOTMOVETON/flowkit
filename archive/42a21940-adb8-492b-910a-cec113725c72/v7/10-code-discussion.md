---
id: 42a21940-adb8-492b-910a-cec113725c72
version: 7
type: code-process.scenario@0.7.4
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: b54eec44-6c40-5163-8d58-24014a75b154
    version: 5
---

# Как один агент начинает обсуждение архитектуры в чистом кодовом проекте?

**Запрос.** «В CLI, которая читает `command` из JSON, готовится второй способ подачи данных. Разбери, где должна находиться проверка обязательного поля. Покажи поведение текущей реализации, сохрани предложение и оставь решение мне».

Прогон выполнен одним агентом в свежем временном workspace с CLI `0.2.1` и пакетом `code-process@0.2.0`. Это исторический прогон. Для повторения укажите путь к архивной поставке `code-process@0.2.0` в `CODE`. Современный пакет использует другой способ создания проекта. Из каталога `my-project` используйте `flowkit --workspace .. …`; команды в этой заметке выполняются из `$W`. Workspace начинается с единственного экземпляра `my-project` и свободного слота `discussion` на ревизии 1. В прогоне подключён только кодовый пакет со встроенным core.

## Вход из пустого workspace

Из корня репозитория FlowKit получите абсолютный путь до смены каталога. Шаблон `extension/instance` уже содержит манифест, `AGENTS.md`, карту, планы, состояния и локальные файлы контекста.

```bash
: "${CODE:?Set CODE to the archived package directory}"
W=$(mktemp -d)
cp -R "$CODE/instance" "$W/my-project"
cd "$W"
cat >my-project/project/purpose.md <<'EOF'
# Проект my-project

Демонстрационная CLI для чтения идентификатора команды из JSON. Вход — файл; результат команды — строка или ошибка разбора.
EOF
cat >my-project/project/style.md <<'EOF'
# Соглашения проекта my-project

Обозначайте ответственность компонентов и наблюдаемый результат CLI. Решение об изменении принимает автор запроса.
EOF
cat >my-project/command.py <<'EOF'
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    print(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))['command'])
EOF
flowkit init .
flowkit install "$CODE"
flowkit register my-project
flowkit --format yaml session open my-project --context >session.yaml
S=$(sed -n 's/^  session: //p' session.yaml)
flowkit skill children my-project discuss --session "$S"
flowkit skill brief my-project discuss --session "$S"
```

Регистрация вернула `my-project`, пакет `code-process@0.2.0`, путь `my-project/instance.yaml`, команду входа и digest конфигурации. Она создала `my-project/.agents/skills/flowkit/SKILL.md` из выбранного `core@0.2.0` по `native_skills.entries.flowkit`. Сессия вернула маршрут `[my-project]`. Дальше в ответе идут руководство и онтология core, локальные `project/purpose.md` и `project/style.md`, каталог кодовых навыков, обзор свободных слотов и `layout.md`. У `discuss` доступны `discuss.scenarios` и `discuss.architecture`. `brief` возвращает поля `question`, `requester`, `scope`, `basis` и просит вернуть решение, принятые материалы и открытые вопросы.

## Сохранение задания и фактическая проверка

```bash
cat >assignment.yaml <<'EOF'
question: Где должна находиться проверка поля command в JSON, если добавим второй способ подачи данных?
requester: Автор задачи
scope: Граница между CLI, чтением файла и проверкой модели. Подготовить решение; код не менять.
basis: []
EOF
flowkit work create my-project --workflow discussion-standalone --skill discuss \
  --input-file assignment.yaml --state discussion --revision 1 \
  --id json-validation --session "$S"
flowkit work show my-project json-validation --session "$S"
flowkit work instructions my-project json-validation --session "$S"
flowkit work begin my-project json-validation --revision 2 --session "$S"
flowkit skill instructions my-project discuss.architecture --pointer /task --session "$S"
printf '%s\n' '{"command":"status"}' >sample.json
printf '%s\n' '{}' >missing.json
python my-project/command.py sample.json
if python my-project/command.py missing.json; then exit 1; fi
```

`work create` занял слот `discussion`. `work show` прочитал фактическое назначение в статусе `open`, ревизия 2. Полная инструкция вернула по порядку инструментарий core, локальные цель и стиль, правила владельца `code-process@0.2.0/instructions/work-rules.md`, заголовок и brief `discuss`, затем процедуру из `code-process@0.2.0/skills/discuss/SKILL.md`. `work begin` вернул `exploring`, ревизия 3, шаг `collect-basis`. Выбранная часть `/task` дала контракт и процедуру `discuss.architecture`, полученные из реестра `process.yaml` и `skills/architecture/SKILL.md` кодового пакета. Она просит определить владельца данных, границу отказа и проверяемые гарантии. Агент запустил Python средствами своей среды. Первый запуск напечатал `status`, второй завершился с `KeyError: 'command'`.

## Итог для автора задачи

```bash
cat >proposal.yaml <<'EOF'
decision:
  statement: Выделить общую проверку обязательного строкового поля command после разбора JSON. CLI читает файл и переводит ошибку проверки в сообщение пользователю.
  participant: Автор задачи
  scope: Формат и граница обработки command. Введение второго источника за пределами обсуждения.
  open:
  - Согласовать точный текст сообщения об ошибке.
knowledge: []
EOF
flowkit work advance my-project json-validation propose --revision 3 \
  --result-file proposal.yaml --session "$S"
flowkit work show my-project json-validation --session "$S"
```

В фактическом ответе `json-validation · proposed · discussion · revision 4`. `work show` содержит предложение, `result: null` и переходы `revisit → exploring`, `decide → decided`. Автор получил наблюдаемое поведение и предложение общей проверки после разбора JSON. Его решение остаётся условием закрытия обсуждения. Ключ прогона `958f4737ebd54f019a3d7fbc608266ba`. [Продолжение с исследованием в том же проекте](11-code-research.md).

До выделения самостоятельного репозитория: [создание проекта](https://github.com/NOTMOVETON/flowkit/blob/d3edb03/extensions/code-process/README.md) · [навык discuss](https://github.com/NOTMOVETON/flowkit/blob/d3edb03/extensions/code-process/skills/discuss/SKILL.md).

## Как воспроизвести прогон

Из корня FlowKit выполните `uv run --offline --locked python tests/replay_code_research.py`. Нужны локальные пакеты `code-process@0.2.0` и `research@0.2.0`. Программа создаёт отдельный workspace, воспроизводит оба последовательных сценария и печатает каталог с исходными входами, журналом `commands.log` и полным отчётом кодового обсуждения `code-report.md`. [Программа воспроизведения](../../../../tests/replay_code_research.py)
