# How do I keep a program running after a restart?

Run `flowkit service-enable <instance> <program>` in your own terminal. FlowKit writes a unit of your user's systemd, starts the program now, and systemd starts it again with your sessions and after a crash. `flowkit service-disable <instance> <program>` stops it and removes the unit. Only systemd is supported; elsewhere you start the program with [`flowkit run`](run-program.md) yourself.

You are the owner. The page `board` of your instance `robotics.reading` should be there every day without a terminal that holds it.

The outputs below are of real runs in which a stand-in took the place of `systemctl`. That systemd then starts the program at a login and after a crash is its own work and was not exercised for this note.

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

## Enable it

<!-- run -->
```sh
cd ~/wiki
flowkit service-enable robotics.reading board
```

<!-- output -->
```
instance: robotics.reading
program: board
...
manager: systemd
...
```

No question is asked: you typed the command, and that is the consent. It gives this program of this instance a standing permission to be started without a terminal. The answer names the unit (`service`, `unit`), the full command that it starts (`command`) and the command that shows its log (`log: journalctl --user -u <unit>`).

If `flowkit run` is holding the same program in a terminal, `service-enable` answers `program_running`: stop that one first.

## What was written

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

The goal is reached when `programs` shows `service: true`, the page answers and `running` lists its process.

The lines left out set two variables, `PATH` and `FLOWKIT_HOME` as they are in your shell now, and `ExecStart`, which is `flowkit run <instance> <program> --root <project>` with full paths. The unit holds no secret: `flowkit run` hands the program its [secrets](give-secret.md) at each start. The unit is named `flowkit-<program>-<12 characters>.service`, so two projects never share one.

How it behaves, as the unit says:

- a program that ends with an error is started again after 5 seconds, at most 5 times in 300 seconds;
- a program that ends with exit code 0 is not started again;
- it runs under your user's service manager. Whether that manager runs while you are logged out is a setting of your system (`loginctl enable-linger`).

## Afterwards

- **You changed something the program reads at start** — installed and [upgraded](upgrade-extension.md) the extension, or stored another secret: restart the unit with `systemctl --user restart <unit>`. The running process keeps what it started with.
- **The permission of the code is gone**, for example after `flowkit unapprove`: the next start fails with `code_not_approved`, and the log says so.
- **The address of the instance changed**, because an instance around it was connected or disconnected: run `service-enable` again with the new address. The service still names the old one, and its next start fails with `unknown_instance`.
- **You moved the folder of the instance**: disable the service of the old folder with the command that `flowkit disconnect` names, and enable it for the new place. FlowKit takes it for another service.
- **An agent** may now run `flowkit run robotics.reading board` without arguments, because you enabled exactly that. With arguments it still needs you.

## Stop it

<!-- run -->
```sh
flowkit service-disable robotics.reading board
ls ~/.config/systemd/user
flowkit service-disable robotics.reading board
```

<!-- output -->
```
instance: robotics.reading
path: robotics/reading
program: board
...
changed: true
...
changed: false
```

The unit is stopped and removed, and the permission to start without a terminal is withdrawn. A second time answers `changed: false`.

`flowkit disconnect` does not stop the service of an instance, because an agent may run it. It names what stays, with the command for you:

<!-- run -->
```sh
flowkit service-enable robotics.reading board > /dev/null
flowkit disconnect robotics.reading
flowkit service-disable robotics/reading board
flowkit connect reading-list robotics/reading > /dev/null
```

<!-- output -->
```
address: robotics.reading
path: robotics/reading
connected: false
services_left:
  programs:
  - board
  commands:
  - flowkit service-disable robotics/reading board
  hint: The service manager still keeps these programs, but cannot start them again without the instance. Only a person can remove the services, with these commands.
extension_removed: reading-list
instance: robotics/reading
path: robotics/reading
program: board
...
changed: true
```

The address that the instance had works too: `flowkit service-disable robotics.reading board`. When nothing fits, the command says so and lists the services of the project. Disable all of them before you [remove FlowKit](remove-flowkit.md).

## Where there is no systemd

On a system without systemd, and in many containers, where `systemctl --user` does not answer:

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

Nothing was written and no permission was given. Start the program from a terminal. Another service manager cannot start it for you: without a terminal `flowkit run` needs the standing permission that only `service-enable` gives. When `systemctl` answers but refuses a step, the error is `service_failed` with its message, and the unit and the permission are taken back.

Details of units and of the permission: [services](../contracts/services.md). Arguments: [`service-enable`](../reference/commands/programs.md#service-enable), [`service-disable`](../reference/commands/programs.md#service-disable).
