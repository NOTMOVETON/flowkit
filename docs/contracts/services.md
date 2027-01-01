# What happens when a program is handed to the service manager?

`flowkit service-enable <instance> <program>` writes a small service file for the service manager of the user, starts the program at once, and lets it start again at every login and after a crash. FlowKit then does nothing itself: it has no process of its own that watches the program. That a person ran the command is kept as a standing permission for exactly this program without further words, and `flowkit service-disable` takes back both the service and the permission.

The steps for the owner are in [How do I keep a program running after a restart?](../scenarios/keep-program-running.md). What the program receives when it starts is the same as after a start by hand: [What does flowkit run guarantee to a program and to its user?](programs.md).

The commands in this note change the services of a real user account, so their output is described and not taken from a run. The tests of FlowKit check them against a replacement of `systemctl`, not against a real service manager.

## What is checked first

`service-enable` is a command for a person in a terminal ([What does a command for a person guarantee?](human-commands.md)). Typing it there is the consent, so it asks no question. Before it changes anything, it makes sure that

| Condition | Otherwise |
|---|---|
| the project and the code of the extension are approved | `project_not_approved`, `code_not_approved` |
| the instance and the program exist | `unknown_instance`, `unknown_program` |
| this computer has a service manager that answers | `service_unavailable`, with the `command` to start the program by hand |
| the program is not running already by hand, unless it declares `several: true` | `program_running`, with the process to stop |

Secrets are **not** checked here. If a required one is missing or not allowed, the service is set up, but each start fails; the reason is in the log.

## What is written

On Linux with systemd the service is a unit in `~/.config/systemd/user/`, or in `$XDG_CONFIG_HOME/systemd/user/`. For the program `board` of the instance `robotics.reading` it looks like this:

```ini
# Written by flowkit service-enable; flowkit service-disable removes it.
[Unit]
Description=FlowKit: board of robotics.reading in /home/you/wiki
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
Type=exec
Environment="PATH=/home/you/.local/bin:/usr/local/bin:/usr/bin:/bin"
ExecStart="/home/you/.local/bin/flowkit" "run" "robotics.reading" "board" "--root" "/home/you/wiki"
KillMode=mixed
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

- **Name.** `flowkit-<program>-<12 hexadecimal digits>.service`. The digits come from the folder of the project, the folder of the instance and the program, so the same program of two instances gives two services, and enabling twice gives one.
- **Command.** It is `flowkit run` with the full path of this installation. All rules of `run` therefore hold at every start: approvals, secrets, settings, the record of the running process.
- **Environment.** Only `PATH` and `FLOWKIT_HOME` of the terminal are copied, as far as they are set. **No secret is ever written into the unit**; the program gets its secrets from `flowkit run`. Other variables of your shell are missing in the service. That concerns `XDG_CONFIG_HOME` and the like too: if you move the folders of FlowKit with them, set them for the service manager as well, or use `FLOWKIT_HOME`.

Then FlowKit runs `systemctl --user` with `daemon-reload`, `enable` and `restart`, each for at most 60 seconds. If one of them fails, the error is `service_failed` with the message of systemd; the unit is removed and the permission is taken back. This holds also for a service that was there before and was only to be renewed.

The answer:

| Field | Meaning |
|---|---|
| `instance`, `program` | As given |
| `service` | The name of the service without its ending |
| `manager` | `systemd` |
| `command` | The complete command that the service manager starts |
| `unit` | The file that was written |
| `log` | The command that shows the output: `journalctl --user -u <unit>` |

`service-enable` for a service that is there already writes the unit anew and restarts the program. This is the way to take over a new path of `flowkit` or a changed address.

The permission is noted together with the folder and the address of the instance, so that the service can be found again when the instance has left the project.

## What the service manager does

These things are done by systemd because of the unit above, not by FlowKit:

| Event | Effect |
|---|---|
| Login of the user | The program starts |
| It ends with an error or is killed | It starts again after 5 seconds, at most 5 times in 300 seconds; then systemd gives up |
| It ends with the exit code 0 | It stays ended: a program that has finished its job is not started again |
| Logout of the last session of the user | It ends, unless the user is set to linger (`loginctl enable-linger`) |
| Its standard output and error | Go to the journal, unmasked |

After systemd has given up, `systemctl --user reset-failed <unit>` and `systemctl --user restart <unit>` start it again, once the cause is gone.

A start fails, for example, when the approval of the code was withdrawn, a working folder was moved, or a secret is no longer allowed. The journal then shows the same error that `flowkit run` would print.

FlowKit has no schedules. A program that should run at certain times either waits by itself, or is started by a timer that the owner writes for `flowkit run`; such a timer has no terminal, so it needs the permission of the next section.

## The standing permission

`flowkit run` normally needs a person in a terminal. A service has none, so `service-enable` stores the consent for later starts. It covers

- this program, of the instance in this folder, of this very project folder,
- of the extension with this id, installed or in this working folder,
- **without words of the command line**. `flowkit run <instance> <program> -- --port 9000` still needs a person.

Within these limits **every** process of the user may start the program with `flowkit run`, not only the service manager. So an agent can do it too. That is the price of a check without a terminal; a program that must never be started without its owner should not be made a service.

| Change | Permission |
|---|---|
| A new version of the extension | Holds, but its code has to be approved like any code. Until then each start fails with `code_not_approved` |
| An edit in a working folder | Holds, as does its approval |
| Another extension in the instance, or a change between installed and working folder | Ended |
| The project folder is moved or copied | Ended for the new place |
| `service-disable` | Ended |

**The address is part of the command.** The unit names the instance by its address, the permission by its folder. When the address changes, for instance because another instance was connected around it, the next start does not find it (`unknown_instance`). Run `service-enable` again with the new address: the service keeps its name, because the folder is the same.

An upgrade does not restart the program. It runs with the old code until the service is restarted.

## Taking it back

`flowkit service-disable <instance> <program>` stops the program, removes the unit and forgets the permission, without a question. The answer has `instance` as given, `path`, which is the folder of the instance whose service was meant, `program`, `service` and `changed`.

**Disconnecting an instance does not remove its service.** `disconnect` is open to agents, and only a person ends what a person has allowed. The unit and the permission stay, the running program goes on, and its next start fails. The answer of `disconnect` names these programs under `services_left`, each with the command that removes its service ([connecting](connecting.md)).

The address of a connected instance always means this instance. For one that is no longer connected, `<instance>` may be

| Given | Means |
|---|---|
| the address, `robotics.reading` | the service that was enabled while the instance had this address |
| the folder relative to the root of the project, `robotics/reading` | the service of the instance that lay there. Write `./reading` for a folder in the root, because a word without `/` may also be an address |

| Found | Answer |
|---|---|
| one service, or what is left of it | It is removed. `changed` is `true` when there was a unit. A unit that was deleted by hand leaves the permission in place; the command removes that too, with `changed: false` |
| none, but the instance is connected and has this program | `changed: false`: the service is gone already |
| none | `unknown_instance`, or `unknown_program` for a connected instance. The message and `commands` list the services that are noted for this project |
| several folders had this address, or the instance that has it now keeps no such service, but another folder does, for example the place from which it was moved | `invalid_request`, and nothing is removed. `commands` names each service by its folder |

**A moved folder** is another place for FlowKit: the service of the old folder does not start the program in the new one, although the address may be the same. Remove the old service and run `service-enable` again.

Disable services before you delete a project or uninstall FlowKit.

## Whether a program is a service

`flowkit programs` shows `service: true` when the unit exists. That is a look at the file only: whether the program runs at the moment is under `running`, and why it does not run is in the journal. `service: false` with a running process means that somebody started it by hand.

## Other systems

FlowKit brings support for systemd with user sessions. Where that is missing, such as on macOS or in most containers, the answer is `service_unavailable`, and `flowkit run` in a terminal still works. Support for another service manager is an entry in a list of the kernel, described in [How do I add a source of extensions or a service manager?](../scenarios/add-source-or-service-manager.md). A unit or start script of your own can call `flowkit run` only with the standing permission above, and that is given by `service-enable` alone.
