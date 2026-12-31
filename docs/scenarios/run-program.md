# How do I start the page of an extension?

Run `flowkit run <instance> <program>` in your own terminal. The program runs in the foreground until you press Ctrl-C, and a page it serves is at the address it prints. `flowkit programs` shows which programs your project has and which of them run. An agent can see them and cannot start one, except a program that you have [told the system to keep running](keep-program-running.md).

You are the owner. Your project has the instance `robotics.reading` of the extension `reading-list`, which brings one program, `board`: a page in the browser with the works and the queue of things to read.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
flowkit set robotics.reading queue.dds title="Обзор DDS" status=waiting
-->

## See what there is

<!-- run -->
```sh
cd ~/wiki
flowkit programs
```

<!-- output -->
```
programs:
- instance: robotics.reading
  program: board
  description: A page in the browser with the works and the queue
  url: http://127.0.0.1:8321/
  running: []
  service: false
  start: flowkit run robotics.reading board
```

`url` is the address that the extension declares, where the program is found when you start it without arguments. `start` is the command. The list covers all instances of the project; `flowkit programs <instance>` narrows it. A program that cannot start has a `problem`, for example `code_not_approved`.

## Start it

In your terminal:

```sh
flowkit run robotics.reading board
```

It prints `http://127.0.0.1:8321/` and stays. Open the address in a browser. No question is asked: you allowed the code of the extension when you installed it, and typing the command is your decision to start it now. The page is read anew from the state of the instance for every request.

What follows `--` goes to the program. The arguments are its own, so ask it: `flowkit run robotics.reading board -- --help` shows that `board` takes `--port`.

## Check that it runs

The example starts the page on a free port, in the background, and reads it as a browser would:

<!-- run -->
```sh
flowkit run robotics.reading board -- --port 0 > ~/board.log 2>&1 &
board=$!
until grep -q http ~/board.log; do sleep 0.1; done
python3 -c 'import sys, urllib.request; print(urllib.request.urlopen(sys.argv[1]).read().decode())' "$(head -1 ~/board.log)"
flowkit programs robotics.reading
flowkit run robotics.reading board || true
kill -INT $board
wait $board && echo stopped
```

<!-- output -->
```
<!doctype html><meta charset=utf-8><meta http-equiv=refresh content=10><title>robotics.reading</title>
<h1>Works</h1><ul><li>nothing</ul>
<h1>Queue</h1><ul><li>Обзор DDS: waiting</ul>
programs:
- instance: robotics.reading
  program: board
  description: A page in the browser with the works and the queue
  url: http://127.0.0.1:8321/
  running:
...
error:
  code: program_running
...
stopped
```

The goal is reached when the page answers and `running` lists a process with the time it started. A second start of the same program for the same instance is refused with `program_running`, which names the process, unless the extension says that several may run. Ctrl-C, or `kill` of the process of `flowkit run`, stops the program, and the command ends with the exit code of the program.

## What the program gets and does

It starts in the folder of the instance, with your environment, variables that tell it the project, the instance and its settings, and the [secrets](give-secret.md) that you allowed to it. It works in the project through the same commands as an agent, under a session of its own, `program:robotics.reading.board`, so what it writes is registered and merged like anybody's change, and sessions that follow the instance hear of it. It is ordinary code with your rights, and `flowkit run` does not fence it in. The page of this example has no password: whoever can reach this computer's `127.0.0.1` can read it. [What a program may rely on](../contracts/programs.md).

## When it does not start

<!-- run: fails -->
```sh
flowkit run robotics.reading page
```

<!-- output -->
```
error:
  code: unknown_program
  message: reading-list has no program 'page'.
  details:
    program: page
    instance: robotics.reading
    known:
    - board
```

A wrong argument is refused by the program itself, in its own words:

<!-- run: fails -->
```sh
flowkit run robotics.reading board -- --port nine
```

<!-- output -->
```
usage: board.py [-h] [--port PORT]
board.py: error: argument --port: invalid int value: 'nine'
```

The other refusals:

| Error | What to do |
|---|---|
| `code_not_approved` | `flowkit approve <id>@<version>`, or `--path` for a [working folder](try-extension-folder.md) |
| `secret_missing`, `secret_not_granted` | run the command in the message: [giving a key](give-secret.md) |
| `program_failed` | the program named in the manifest is not on this machine; install it |
| `human_required` | the command came from an agent or a script without a terminal; run it yourself |

A port that another process holds is an error of the program, which ends with its own message.

## When it should outlive the terminal

The program stops with the terminal. To have it start at every login and again after a crash, [hand it to the service manager](keep-program-running.md).

Schedules are not part of extensions. Code that you run on a schedule of your own, with cron or the like, calls the `flowkit` command as an agent without a plugin does, with a `--session` key of its own: [working without a plugin](work-without-plugin.md). It can use only what an agent can, so it cannot run `flowkit run`.

Arguments: [`programs`](../reference/commands/programs.md#programs), [`run`](../reference/commands/programs.md#run).
