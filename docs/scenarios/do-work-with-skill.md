# Как агент берёт работу, открывает навык и доводит её до конца?

Агент заводит работу с названием, открывает навык с постановкой и ключом `--work`, пишет заметки обычными файлами, регистрирует и связывает их, а потом закрывает работу с `outcome`. Это продолжение [пути сессии](work-session.md): сессия уже получила вводные тексты проекта и экземпляра `robotics.reading`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
flowkit open
flowkit open robotics.reading
-->

## Сначала работа

Дело занимает не один шаг и может пережить сессию, поэтому агент сначала заводит для него [работу](../concepts/work.md). Новой работе нужно только название.

<!-- run -->
```sh
flowkit set robotics.reading works.dds title="Разобраться с задержками DDS" question="От чего зависит задержка DDS?"
```

<!-- output -->
```
instance: robotics.reading
target: works.dds
status: created
fields:
  title: Разобраться с задержками DDS
  status: open
  question: От чего зависит задержка DDS?
...
```

## Потом навык

Навык, который даёт нужный результат, агент открывает с постановкой в `--inputs` и с работой в `--work`.

<!-- run -->
```sh
flowkit open robotics.reading.read --work dds --inputs '{source: "https://www.omg.org/spec/DDS/", question: "От чего зависит задержка?"}'
```

<!-- output -->
```
## Works
...
- `dds` [open] — Разобраться с задержками DDS

# robotics.reading.read

Read one source for a question and keep a summary of it

## Brief

From the caller:
...
source: https://www.omg.org/spec/DDS/
question: От чего зависит задержка?
...
## Instructions

When these texts disagree, the later one wins: the instructions of the extension, then those of the calling skill, then the user rules for the extension, then the rules of the instance and of its repository, then the instructions of the assignment.
...
## Work `dds`
...
status: active
skill: read
...
```

Ответ начинается с той части вводного текста экземпляра, которая изменилась: с новой работы. Дальше идёт сам навык:

- кто заполняет какое поле [постановки](../concepts/brief.md) и что возвращается;
- инструкция расширения вместе с вашими местными правилами;
- операции, которые навыку можно вызывать;
- запись работы.

Из-за `--work` работа стала `active`, в неё записалось `skill: read`, а эта сессия стала той, которая [ведёт](../concepts/binding.md) работу. Полный порядок текста навыка — [в его контракте](../contracts/skill-text.md).

Агент может выбрать навык по просьбе. Если вы знаете адрес, назовите его прямо. В Claude Code введите `/flowkit:flowkit robotics.reading.read`, в Codex — `$flowkit-v2:flowkit robotics.reading.read`.

Постановку без обязательного поля FlowKit не принимает, и ничего не меняется:

<!-- run: fails -->
```sh
flowkit open robotics.reading.read --inputs '{question: "От чего зависит задержка?"}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'robotics.reading.read inputs: ''source'' is a required property'
...
```

## Агент работает

Агент читает источник и пишет две заметки своими обычными инструментами. Потом записывает их: `register` вносит файл в карту, `link` говорит, что значит ссылка между двумя заметками ([как писать и связывать заметки](write-and-link-notes.md)). В работе он держит свежим поле `now` и называет в `materials` заметки, на которые опирается.

<!-- run -->
```sh
mkdir -p robotics/reading/summaries robotics/reading/sources
printf '# Спецификация DDS\n\nOMG, https://www.omg.org/spec/DDS/.\n' > robotics/reading/sources/dds.md
printf '# Задержка DDS\n\nЗадержка зависит от настроек QoS, см. [спецификацию](../sources/dds.md).\n' > robotics/reading/summaries/zaderzhka.md
flowkit register robotics.reading sources/dds.md --type source --about "Спецификация DDS" > /dev/null
flowkit register robotics.reading summaries/zaderzhka.md --type summary --about "От чего зависит задержка DDS" > /dev/null
flowkit link robotics.reading zaderzhka summarises dds@1 > /dev/null
flowkit set robotics.reading works.dds now="Конспект готов, проверяю цифры" materials+=zaderzhka
```

<!-- output -->
```
instance: robotics.reading
target: works.dds
status: changed
fields:
  now: Конспект готов, проверяю цифры
  materials:
  - zaderzhka
```

## Результат и закрытие

Агент отдаёт вам то, что требует выходной контракт навыка: здесь имя заметки с конспектом и ответ в одном-трёх предложениях. В прямом разговоре FlowKit эту форму не проверяет. Он проверяет её, только когда задание передано [поручением](hand-work-to-subagent.md).

Затем агент закрывает работу. Закрыть законченную работу он решает сам, а для отмены нужно ваше согласие.

<!-- run -->
```sh
flowkit set robotics.reading works.dds status=done outcome="Задержка задаётся настройками QoS"
```

<!-- output -->
```
instance: robotics.reading
target: works.dds
status: closed
fields:
  title: Разобраться с задержками DDS
  status: done
  skill: read
  question: От чего зависит задержка DDS?
  now: Конспект готов, проверяю цифры
  materials:
  - zaderzhka@1
  outcome: Задержка задаётся настройками QoS
...
file: /home/you/wiki/robotics/reading/archive/works.yaml
```

Цель достигнута, когда конспект и источник зарегистрированы и связаны, а работа лежит в архиве с итогом и с редакциями своих материалов (`zaderzhka@1`). Команда `flowkit state robotics.reading works.dds` по-прежнему её покажет. Правила закрытия — [в контракте о работах](../contracts/work-closing.md).
