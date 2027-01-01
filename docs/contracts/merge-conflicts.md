# Что остаётся в файле после конфликта слияния и как его разрешить?

Файл остаётся обычным YAML без отметок конфликта. Всё, что можно было объединить, объединено, а в спорных полях стоят **наши** значения. git считает слияние незаконченным, а ошибка называет каждое спорное поле со всеми тремя значениями. Экземпляр продолжает работать: состояние можно сразу читать и менять.

Это поведение настроенного репозитория ([что нужно git](git-merge-setup.md)). Какие поля конфликтуют, а какие FlowKit объединяет сам, описано в [слиянии по полям](merging.md).

## Что говорит ошибка

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q -b main
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit set robotics works.noise title="Почему шумит энкодер" now="Собираю измерения"
flowkit setup-git
git add -A && git commit -qm "Начало"
git checkout -qb arm
flowkit state robotics
flowkit set robotics works.noise now="Меняю подшипник"
git commit -qam "Подшипник"
git checkout -q main
flowkit state robotics
flowkit set robotics works.noise now="Пишу отчёт"
git commit -qam "Отчёт"
-->

Обе ветки изменили `now` одной и той же работы:

<!-- run: fails -->
```sh
git merge -q arm
```

<!-- output -->
```
error:
  code: merge_conflict
  message: Both sides changed works.noise.now in robotics/state/works.yaml. Everything else is merged and these fields keep our values. Set them to what is right, or repeat with take.
  details:
    path: robotics/state/works.yaml
    conflicts:
    - field: works.noise.now
      base: Собираю измерения
      ours: Пишу отчёт
      theirs: Меняю подшипник
Auto-merging robotics/state/works.yaml
...
```

`field` — путь внутри файла, `base` — значение общего предка. `null` стоит вместо значения, которого у одной из сторон нет.

## Как закончить слияние

Задайте полям верные значения обычной командой и завершите слияние в git:

<!-- run -->
```sh
flowkit state robotics works.noise > /dev/null
flowkit set robotics works.noise now="Меняю подшипник, потом отчёт"
git commit -qam "Слияние"
```

<!-- output -->
```
instance: robotics
target: works.noise
status: changed
fields:
  now: Меняю подшипник, потом отчёт
```

Если наши значения верны, нужен только последний шаг.

**Прочтите поля до коммита.** git покажет файл несведённым, пока его не добавят, но не знает, о каких полях шёл спор. Когда сообщение слияния потерялось, в самом файле их ничто не называет. `git checkout --merge -- <file>` заново сливает один файл и печатает их ещё раз.

Сессия получает `field_changed` для значений, которые принесли слияние или переход на другую ветку: она их ещё не видела ([когда `flowkit set` отказывает](field-changed.md)). Поэтому сначала прочитайте состояние, как в примере выше.

Можно и не править поля, а сразу взять значения одной стороны: [`merge-file --take`](merge-file.md).

## Особые конфликты в карте

| `field` | Что случилось |
|---|---|
| `files.<path>.id` | Обе ветки зарегистрировали один новый файл, каждая под своим именем. Одно имя должно уйти; исправьте ссылки, которые его называют |
| `files.<id>.path` | Обе ветки переместили одну заметку или зарегистрировали два файла под одним именем. В карте должен стоять путь, где файл лежит на самом деле |
