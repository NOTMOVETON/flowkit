# Что делать, если ветки слили в клоне без настройки FlowKit?

Выполнить `flowkit setup-git` и дать git слить файл заново: `git checkout --merge -- <file>`. Ничего не теряется, все три версии у git. В свежем клоне драйвера слияния нет, и git сливает карты и состояние по строкам. Обычный порядок слияния описан в [«слить ветки»](merge-branches.md).

Участвуете вы или агент с git. Начальное состояние: проект в репозитории git, в `robotics.arm` есть активная работа `расчёт`, всё закоммичено.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
flowkit set robotics.arm works.расчёт title="Расчёт задержки" status=active
git add -A && git commit -qm "Start"
-->

## Как это заметить

О недостающей настройке говорят вводный текст проекта и `flowkit status`. Первая команда изображает такой клон:

<!-- run -->
```sh
git config --remove-section merge.flowkit
flowkit open | grep -A3 "^## Git needs a setup"
```

<!-- output -->
```
## Git needs a setup

.gitattributes asks for the merge driver of FlowKit, but git does not know it on this machine, so maps and state would be merged line by line. Run: flowkit setup-git
```

## Что будет, если всё же слить

Если обе стороны изменили соседние строки, git оставит в YAML свои метки конфликта, и экземпляр отключится:

<!-- run -->
```sh
git switch -qc third
flowkit state robotics.arm works.расчёт > /dev/null
flowkit set robotics.arm works.расчёт now="Проверяю"
git commit -qam "Check"
git switch -q -
flowkit state robotics.arm works.расчёт > /dev/null
flowkit set robotics.arm works.расчёт now="Отчёт готов"
git commit -qam "Ready"
git merge third -m "Merge third" 2>&1 || true
flowkit state robotics.arm 2>&1 || true
```

<!-- output -->
```
...
error:
  code: broken_instance
  message: 'robotics.arm is disabled: Unresolved git merge in robotics/arm/state/works.yaml. In the project folder either run flowkit setup-git and then: git checkout --merge -- robotics/arm/state/works.yaml. Or write the three versions (git show :1:./robotics/arm/state/works.yaml, :2: and :3:; without the first, an empty file) into files of the project, run flowkit merge-file <base> <ours> <theirs> robotics/arm/state/works.yaml and put the result in its place. If the marks are committed already, keep what is right in the file and delete the lines with the marks.'
...
```

## Как починить

Настройте драйвер и дайте git слить файл ещё раз:

<!-- run -->
```sh
flowkit setup-git
git checkout --merge -- robotics/arm/state/works.yaml 2>&1 || true
grep now robotics/arm/state/works.yaml
```

<!-- output -->
```
...
      ours: Отчёт готов
      theirs: Проверяю
...
    now: Отчёт готов
```

Теперь файл слит по полям. С обеих сторон изменено только `now`, поэтому закончите как обычно: `set`, `git add`, коммит. `setup-git` может переписать `.gitattributes`, закоммитьте и этот файл.
