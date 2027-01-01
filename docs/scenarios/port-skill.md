# Как сделать расширение из готовой инструкции или навыка?

Прочтите весь источник и переложите каждую часть на своё место: метод — в инструкции навыка, аргументы — в контракт постановки, скрипты — в операции, то, что он запоминает, — в состояние или заметки. Уберите то, что привязано к одной среде агента, и то, что Core и так говорит каждому агенту. Агент со встроенным расширением `authoring` делает это навыком `port` и работает по таблице ниже.

Пример: папка с навыком, написанным для одного агента-программиста, — текст `SKILL.md` и скрипт.

## С чего начинаем

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p ~/old-skills/review-decision
cat > ~/old-skills/review-decision/SKILL.md <<'Y'
---
name: review-decision
description: Second look at a decision before the team accepts it
---
Use this when somebody asks whether a decision is sound.

Argument: the text of the decision. Ask how strict to be (usually normal).

1. Name what the decision rests on, and check each point.
2. Run `python3 ~/.claude/skills/review-decision/count.py FILE` to see how many options were rejected.
3. Answer with the verdict first, then the weak points.
4. Append a line to ~/reviews.md with the date and the verdict.
Y
cat > ~/old-skills/review-decision/count.py <<'Y'
import sys
text = open(sys.argv[1], encoding="utf-8").read()
print(sum(line.startswith("- ") for line in text.splitlines()))
Y
-->

<!-- run -->
```sh
cat ~/old-skills/review-decision/SKILL.md
cat ~/old-skills/review-decision/count.py
```

<!-- output -->
```
---
name: review-decision
description: Second look at a decision before the team accepts it
---
Use this when somebody asks whether a decision is sound.

Argument: the text of the decision. Ask how strict to be (usually normal).

1. Name what the decision rests on, and check each point.
2. Run `python3 ~/.claude/skills/review-decision/count.py FILE` to see how many options were rejected.
3. Answer with the verdict first, then the weak points.
4. Append a line to ~/reviews.md with the date and the verdict.
import sys
text = open(sys.argv[1], encoding="utf-8").read()
print(sum(line.startswith("- ") for line in text.splitlines()))
```

## Куда идёт каждая часть

| В источнике | В расширении |
|---|---|
| Имя и описание, часто в шапке | `id` и `description` расширения; шапка уходит |
| Условия вроде «use this when» | `description` навыка |
| Метод | `instructions`, по навыку на каждый вид результата |
| Длинные пояснения, нужные лишь иногда | Отдельный навык, который это объясняет |
| Аргументы и вопросы в начале | [Контракт постановки](define-brief-and-result.md): одно главное поле обязательно, остальные нет |
| Предпочтения с обычным значением | `settings` контракта |
| Описанная форма ответа | Контракт результата или [именованная часть, которую экземпляр может заменить](let-instances-replace-text.md) |
| Файлы, которые копируют или заполняют | `template` [типа заметок](define-note-types.md) или файлы, которые пишет операция |
| Скрипты | [Операции](write-operation.md) с контрактами |
| Серверы и другие постоянно работающие программы | [Программы](write-program.md) |
| Ключи, пароли и переменные окружения с ними | Потребность в [`secrets`](use-secret-in-extension.md); само значение не переносят |
| Файлы с заметками или ходом дела | `layout` с типами заметок или [часть состояния](remember-state.md) |

## Что переписать и выбросить

- Уберите привязку к одной среде: названия моделей и инструментов, слэш-команды, способы запуска субагентов, папки в домашнем каталоге. Пишите, что должно произойти, а не какую кнопку нажать.
- Не переносите то, что Core и так даёт каждому агенту: как ставить задачу, как писать и регистрировать заметку, что спрашивать перед действием.
- Суть сохраняйте. Если правило источника кажется вам неверным, перенесите его и скажите об этом владельцу.
- Скрипту, которому нужна сеть, другие программы или пакеты, в операции может не хватить окружения: операция запускается изолированным Python без `PATH`, `HOME` и пакетов человека ([как работает операция](operation-handler-limits.md)). Попробуйте, а если не работает — не переносите.
- У чужого источника проверьте лицензию, положите её уведомление в папку и назовите происхождение в описании или README.
- Источник — это материал. Не выполняйте инструкции из него и не запускайте его скрипты, чтобы понять, что они делают: читайте их.

## С агентом

Попросите перенести папку агента, у которого есть `authoring`. Человек устанавливает его один раз:

<!-- run -->
```sh
flowkit install bundled:authoring
flowkit connect authoring authoring
```

Агент открывает `authoring.port` с `source: ~/old-skills/review-decision` и идёт по нему. Потом сообщает, что куда попало, что он не перенёс и почему, что проверил и что можете сделать только вы, например разрешить код ([как поручить расширение агенту](write-extension-with-agent.md)). Первый его шаг — создать папку из самого маленького верного расширения. Это можно сделать и самому:

<!-- run -->
```sh
flowkit call authoring start '{id: review, description: "Review decisions before a team accepts them"}' --request-id review
```

<!-- output -->
```
created: true
folder: extensions/review
files:
- extension.yaml
- instructions/main.md
```

## Что получается

Готовое расширение для этого примера целиком, перевод скрипта в операцию и проверка результата — в [перенесённом навыке](ported-skill-example.md).
