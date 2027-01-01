# Что может обработчик операции и что бывает, когда он ошибается?

Обработчик — отдельный процесс на Python со стандартной библиотекой, почти без окружения, с лимитом времени и объёма ответа. Песочницы нет. Если он упал, не уложился в срок или вернул не то, вызов кончается отказом, состояние не сохраняется, а `--request-id` можно использовать снова. Файлы, которые он успел записать, остаются.

Пример продолжает [сценарий об операции](write-operation.md): метод `decisions` с операцией `next`, код разрешён, два вопроса уже разобраны.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n' > extensions/decisions/instructions/decide.md
cat > extensions/decisions/contracts/question-record.yaml <<'Y'
required: [question, status]
properties:
  question: What has to be decided
  status: {type: string, enum: [waiting, deciding, decided], description: Where it stands}
  urgent: {type: boolean, description: Before all others}
Y
repo="$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$(command -v flowkit)")"
python3 - "$repo/docs/scenarios/write-operation.md" <<'P'
import pathlib, re, sys
text = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
for path, body in re.findall(r"^<!-- file: (\S+) \S+\n```\w*\n(.*?)^```$", text, re.M | re.S):
    pathlib.Path(path).write_text(body, encoding="utf-8")
P
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit set choices questions.dds question="Какой DDS взять?" status=waiting
flowkit set choices questions.rtos question="Нужна ли RTOS?" status=waiting urgent=true
flowkit approve --path extensions/decisions
flowkit call choices next '{}' --request-id first
flowkit call choices next '{}' --request-id second
-->

## Ошибки

Неверный вход FlowKit отклоняет до запуска кода (`schema_validation`). На опечатку в имени операции отвечает `unknown_operation` и называет имена, которые есть. Ошибки самого обработчика видны после запуска. Добавьте вопрос и сломайте обработчик, чтобы он читал несуществующее поле:

<!-- run: fails -->
```sh
flowkit set choices questions.mqtt question="Нужен ли MQTT?" status=waiting
sed -i 's/questions\[name\]\["question"\]}/questions[name]["title"]}/' extensions/decisions/operations/next.py
flowkit call choices next '{}' --request-id fourth
```

<!-- output -->
```
...
error:
  code: handler_failed
  message: The operation ended with the exit code 1.
  details:
    exit_code: 1
...
```

В `details.stderr` лежит конец стандартного вывода ошибок, не больше 4096 байт. Печатайте туда то, что поможет починить, и ничего секретного. Ответ, который не подходит под контракт результата, отклоняется так же:

<!-- run: fails -->
```sh
sed -i 's/questions\[name\]\["title"\]}/questions[name]["question"]}/; s/"found": True/"found": "yes"/' extensions/decisions/operations/next.py
flowkit call choices next '{}' --request-id fourth
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'next result/found: ''yes'' is not of type ''boolean'''
...
```

Обработчик перевёл вопрос в `deciding`, но ничего из этого не сохранилось, и тот же ключ вызова годится снова:

<!-- run -->
```sh
flowkit state choices questions.mqtt
```

<!-- output -->
```
instance: choices
state:
  questions.mqtt:
    question: Нужен ли MQTT?
    status: waiting
```

| Код ошибки | Что случилось |
|---|---|
| `handler_failed` | процесс завершился с ошибкой |
| `handler_timeout` | не уложился в отведённое время |
| `invalid_proposal` | вывод — не один объект JSON нужной формы |
| `schema_validation` | `result` не подходит под контракт |

## В каком процессе работает код

Что это значит для кода; полный список — в [контракте](../contracts/operation-call.md).

- Python самого FlowKit в изолированном режиме: только стандартная библиотека. Модули рядом с обработчиком и в папке расширения импортируются.
- Переменных окружения нет, кроме [секретов](use-secret-in-extension.md), перечисленных у операции. Значит, нет ни `PATH`, ни `HOME`. Рабочая папка — папка расширения.
- Песочницы нет: у кода права человека, его файлы и сеть. Поэтому его разрешает человек.
- 10 секунд, если операция не задала `timeout:` (до 300). Вывод не больше 1 МиБ.
- Имена `ok`, `saved` и `replayed` в `result` заняты самим FlowKit.

## Проект во время работы не заблокирован

Пока обработчик работает, другие сессии могут менять состояние. Возвращайте только те части, которые меняет этот шаг. Чужие правки других полей сохранятся. Поле, которое изменили обе стороны, отменяет вызов с `state_changed`, и не сохраняется ничего ([повторы и конфликты](../contracts/operation-conflicts.md)). Поэтому не вызывайте `flowkit` из обработчика, а состояние читайте только из запроса.

Записанные обработчиком файлы при неудаче не откатываются. Сначала проверяйте, пишите в конце и делайте так, чтобы повторный вызов не навредил.

## Вызов без экземпляра

У вызова через `ext:decisions` нет экземпляра: `state` пуст, `instance` и `folder` равны null, так что `next` ответил бы там `found: false`. Операция, которая в таком вызове возвращает `state`, завершается ошибкой.
