# Как сделать, чтобы программа работала и после перезагрузки?

Выполните `flowkit service-enable <instance> <program>` в своём терминале. FlowKit напишет файл службы для systemd вашего пользователя и сразу запустит программу, а systemd будет запускать её снова при ваших сессиях и после падения. `flowkit service-disable <instance> <program>` останавливает её и удаляет службу. Поддерживается только systemd; в других системах программу запускают сами через [`flowkit run`](run-program.md).

Вы владелец. Страница `board` экземпляра `robotics.reading` должна быть доступна каждый день, без терминала, который её держит.

Вывод ниже получен в настоящих запусках, но вместо `systemctl` стояла заглушка. Что systemd действительно поднимет программу при входе и после падения, здесь не проверялось: это его работа.

<!-- setup
bin=$(dirname "$(command -v flowkit)")
test "$(ls "$bin")" = flowkit
printf '#!/bin/sh\nif [ -f "$HOME/no-systemd" ]; then echo "Failed to connect to bus" >&2; exit 1; fi\nexit 0\n' > "$bin/systemctl"
chmod +x "$bin/systemctl"
test "$(command -v systemctl)" = "$bin/systemctl"
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
-->

## Включите

<!-- run -->
```sh
cd ~/wiki
flowkit service-enable robotics.reading board
```

<!-- output -->
```
Keep a program running: start it now and whenever you log in:
  project: /home/you/wiki
  instance: robotics.reading (robotics/reading)
  extension: reading-list@1.0.0
  description: Keep a queue of things to read and turn each into a short summary
  digest: <digest>
  program: board: A page in the browser with the works and the queue
  service manager: systemd
...
Type yes to go on: yes
instance: robotics.reading
program: board
...
manager: systemd
...
```

Вопрос показывает и полную команду службы, а ответ называет службу (`service`, `unit`) и команду для его журнала (`log: journalctl --user -u <unit>`). Ответив `yes`, вы даёте этой программе этого экземпляра постоянное разрешение запускаться без терминала.

Если эту программу уже держит `flowkit run` в терминале, `service-enable` отвечает `program_running`: сначала остановите её.

## Что записано

<!-- run -->
```sh
cat ~/.config/systemd/user/flowkit-board-*.service
flowkit programs robotics.reading
```

<!-- output -->
```
# Written by flowkit service-enable; flowkit service-disable removes it.
[Unit]
Description=FlowKit: board of robotics.reading in /home/you/wiki
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
Type=exec
...
KillMode=mixed
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
programs:
- instance: robotics.reading
  program: board
...
  service: true
  start: flowkit run robotics.reading board
```

Цель достигнута, когда `programs` показывает `service: true`, страница отвечает, а в `running` стоит её процесс.

В пропущенных строках файла службы заданы две переменные, `PATH` и `FLOWKIT_HOME`, какими они сейчас в вашей оболочке, и `ExecStart`: это `flowkit run <instance> <program> --root <project>` с полными путями. Секретов в файле нет: [секреты](give-secret.md) `flowkit run` отдаёт программе при каждом запуске. Имя файла — `flowkit-<program>-<12 characters>.service`, поэтому два проекта никогда не делят один.

```mermaid
stateDiagram-v2
    state "Не включена" as off
    state "Работает" as on
    state "Упала, ждёт 5 с" as failed
    state "Остановилась сама" as done
    [*] --> off
    off --> on: service-enable
    on --> failed: ошибка
    failed --> on: до 5 раз за 300 с
    on --> done: код 0
    on --> off: service-disable
    done --> off: service-disable
    failed --> off: service-disable
```

Так ведёт себя служба. После ошибки программа перезапускается, а после кода 0 — нет. Работает ли диспетчер служб, пока вы не в системе, решает настройка самой системы (`loginctl enable-linger`).

## Потом

- **Изменилось то, что программа читает при запуске** (вы [обновили](upgrade-extension.md) расширение или сохранили другой секрет): перезапустите службу, `systemctl --user restart <unit>`. Работающий процесс держит то, с чем стартовал.
- **Разрешения на код больше нет**, например после `flowkit unapprove`: следующий запуск кончится `code_not_approved`, это будет в журнале.
- **Служба больше не совпадает с тем, что вы разрешили.** Разрешение дано папке экземпляра и расширению, а служба называет экземпляр по адресу. Адрес сменился (подключили или отключили экземпляр вокруг него), экземпляр отключили или в нём теперь другое расширение: следующий запуск кончится `human_required`, потому что без терминала и без подходящего разрешения `flowkit run` запрещён. При новом адресе или расширении выполните `service-enable` снова.
- **Вы переместили папку экземпляра**: отключите службу по старой папке, как ниже, и включите по новому адресу. FlowKit считает её другой службой.
- **Агент** теперь может выполнить `flowkit run robotics.reading board` без аргументов: вы разрешили именно это. С аргументами по-прежнему нужны вы.

## Остановите

<!-- run -->
```sh
flowkit service-disable robotics.reading board
ls ~/.config/systemd/user
flowkit service-disable robotics.reading board
```

<!-- output -->
```
Stop keeping a program running:
  project: /home/you/wiki
  folder: robotics/reading
  program: board

Type yes to go on: yes
instance: robotics.reading
program: board
...
changed: true
...
changed: false
```

Служба остановлена и удалена, постоянное разрешение отозвано. Повторный вызов отвечает `changed: false`.

`flowkit disconnect` службу экземпляра не останавливает. Отключайте её до отключения экземпляра. Если экземпляра уже нет, назовите вместо адреса папку: `flowkit service-disable robotics/reading board`. Со старым адресом команда отвечает `changed: false`, и служба остаётся. То же самое сделайте перед тем, как [удалить FlowKit](remove-flowkit.md).

## Где нет systemd

В системе без systemd и во многих контейнерах `systemctl --user` не отвечает:

<!-- run: fails -->
```sh
touch ~/no-systemd
flowkit service-enable robotics.reading board
```

<!-- output -->
```
error:
  code: service_unavailable
  message: 'This machine has no service manager that FlowKit can use. Start the program yourself: flowkit run robotics.reading board'
  details:
    command: flowkit run robotics.reading board
```

Ничего не записано, разрешение не выдано. Запускайте программу из терминала. Другой диспетчер служб сделать это за вас не сможет: без терминала `flowkit run` требует постоянного разрешения, а его даёт только `service-enable`. Если `systemctl` отвечает, но отказывает на каком-то шаге, ошибка — `service_failed` с его сообщением, а служба и разрешение отменяются.

Подробности о службах и разрешении — в [службах](../contracts/services.md). Аргументы: [`service-enable`](../reference/commands/programs.md#service-enable), [`service-disable`](../reference/commands/programs.md#service-disable).
