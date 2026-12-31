# What does flowkit run guarantee to a program and to its user?

`flowkit run <instance> <program>` starts a program of an extension in the terminal where it is typed, and stays until the program ends. The program finds in its environment which instance it works for, with which settings and secrets, and how to call FlowKit. The person gets the output unchanged, stops the program with Ctrl-C as if it had been started directly, and receives its exit code. FlowKit starts only what the owner approved, and a second time only when the extension allows it.

When a program is the right thing, and when an operation, is in [Is it an operation or a program?](../concepts/operation-and-program.md); how to write one in [How do I write a program that keeps running?](../scenarios/write-program.md).

## Who may start it

Only a person, in a terminal. An agent that runs the command gets `human_required` with the command to pass on ([What does a command for a person guarantee?](human-commands.md)). There is one exception: a program that its owner handed over to the [service manager](services.md).

`run` asks no question, because the person has already answered it: they approved the project and the code, and now they name the program. Before the start FlowKit checks in this order:

| Condition | Otherwise |
|---|---|
| The project is approved | `project_not_approved` |
| The instance exists and is not broken | `unknown_instance`, `broken_instance` |
| The extension has this program | `unknown_program`, with the `known` ones |
| The code of the extension is approved | `code_not_approved` |
| Its required secrets are there and allowed | `secret_missing`, `secret_not_granted`, `invalid_secret`, as for an operation ([How does code get a secret](secret-delivery.md)) |
| It does not run already, or the extension declares `several: true` | `program_running`, with the number of the process |
| The command can be started, and a `flowkit` for `FLOWKIT_BIN` is found | `program_failed` |

With any of these errors nothing was started.

## What the program receives

The extension `lab` of this example has a program `monitor` that watches the current of a stand. With the word `--once` it prints what it was given and ends:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p lab/programs
echo "Измерь ток привода." > lab/measure.md
cat > lab/extension.yaml <<'Y'
format: 2
id: lab
version: 1.0.0
description: Измерения на стенде
skills:
  measure: {description: Измерить ток привода, instructions: measure.md, inputs: brief.yaml}
programs:
  monitor:
    description: Следить за током стенда
    run: [python3, programs/monitor.py]
    url: "http://127.0.0.1:{{settings.port}}/"
Y
printf 'properties: {port: {type: integer}}\nsettings: {port: 8400}\n' > lab/brief.yaml
cat > lab/programs/monitor.py <<'P'
import os, pathlib, sys, time
if "--once" in sys.argv:
    print("words:", *sys.argv[1:])
    print("folder:", pathlib.Path.cwd())
    for name in sorted(os.environ):
        if name.startswith("FLOWKIT_") and name not in ("FLOWKIT_HOME", "FLOWKIT_BIN"):
            print(f"{name}={os.environ[name]}")
    sys.exit(3)
print("Слежу за током", flush=True)
time.sleep(110)
P
flowkit connect ./lab robotics/lab
flowkit approve --path ./lab
-->

```yaml
programs:
  monitor:
    description: Следить за током стенда
    run: [python3, programs/monitor.py]
    url: "http://127.0.0.1:{{settings.port}}/"
```

<!-- run: fails -->
```sh
flowkit run robotics.lab monitor -- --once
```

<!-- output -->
```
words: --once
folder: /home/you/wiki/robotics/lab
FLOWKIT_EXTENSION_FOLDER=/home/you/wiki/lab
FLOWKIT_INSTANCE=robotics.lab
FLOWKIT_INSTANCE_FOLDER=/home/you/wiki/robotics/lab
FLOWKIT_PROJECT_ROOT=/home/you/wiki
FLOWKIT_SESSION=program:robotics.lab.monitor
FLOWKIT_SETTINGS={"port":8400}
```

(The variable `FLOWKIT_BIN` is left out here, because it depends on the installation.)

**The process**

| What | Value |
|---|---|
| Command | The words under `run`, then the words after `--` on the command line, unchanged and without a shell |
| Working folder | The folder of the **instance**. An operation starts in that of the extension; a program works for one instance |
| Standard input, output and error | Those of the terminal. FlowKit reads, stores and masks nothing |

**The environment.** All variables that FlowKit sets; they replace variables of the same name in the terminal:

| Variable | Set | Value |
|---|---|---|
| `FLOWKIT_PROJECT_ROOT` | Always | The absolute path of the project |
| `FLOWKIT_INSTANCE` | Always | The address of the instance |
| `FLOWKIT_INSTANCE_FOLDER` | Always | The absolute path of its folder |
| `FLOWKIT_EXTENSION_FOLDER` | Always | The absolute path of the folder of the extension, for reading its files |
| `FLOWKIT_SETTINGS` | Always, `{}` without settings | One JSON object with every setting that a skill of the extension declares: the value of the instance, else the default |
| `FLOWKIT_BIN` | Always | The full path of `flowkit`: that of the variable `FLOWKIT_BIN` in the terminal if it names a program, else the one of this installation, else the first on `PATH` |
| `FLOWKIT_SESSION` | Always | `program:<address>.<name>`, the session under which its calls run |
| `FLOWKIT_SECRET_<NEED>`, `FLOWKIT_SECRET_<NEED>_FILE` | For each need that the program lists and that was allowed | The text of the secret, or the path of its file ([How does code get a secret](secret-delivery.md)) |
| Every other variable | As in the terminal | Unchanged, such as `PATH`, `HOME` and, if it is set, `FLOWKIT_HOME`. Variables `FLOWKIT_SECRET_…` of the terminal are taken out |

**Which file a word means.** Under `run` a word that contains `/` or ends with `.py` names a file of the extension and becomes its full path; so does a word that is the name of a file in the folder of the extension. Words that begin with `-` or `/`, and addresses such as `http://…`, stay as they are. Every other word is left as it is, and the first one is looked up through `PATH`: `python3` above is the Python of the person with their packages, not the one that runs FlowKit. A missing file of the extension is found when the extension is checked, not at the start.

**Its session key** is the same at every start. So the calls of the program are one session: a repeated `--request-id` is recognized after a restart, and `set` knows what the program saw last time ([Which key does a session have?](session-keys.md)). A subprocess that is to be a session of its own needs another key. What the program changes with these calls is treated like the work of an agent: it is merged by field, and sessions that are [bound to the instance](bindings.md) hear of it.

Settings and secrets are read once, at the start. A change reaches the program only with the next start. The state is not passed at all; the program asks for it with `$FLOWKIT_BIN state`.

## How it ends

FlowKit waits as long as the program runs. There is no time limit.

- **Ctrl-C** and Ctrl-\ reach the program directly from the terminal, once.
- `SIGTERM` and `SIGHUP` that reach `flowkit run` are passed on to it. `SIGINT` and `SIGQUIT` are passed on only when the standard input is no terminal, as under a service manager; in a terminal FlowKit takes them for the keys, which the program has felt already. To stop a program from elsewhere, send `SIGTERM`.
- FlowKit itself does not end before the program has ended, so a program can clean up after itself.
- The **exit code** of the command is that of the program. A program that was ended by a signal gives 128 and the number of the signal, for example 143 for `SIGTERM`, as in a shell.

FlowKit prints nothing itself when the program has ended. With `--json` it adds one last line: `ok`, `instance`, `program` and `exit_code`. `ok: true` means only that the program could be started; look at `exit_code`.

A program that starts others and then ends leaves them alone. FlowKit neither waits for them nor stops them.

## Whether it runs

FlowKit remembers each started process, so everybody can see what runs, also in another terminal:

<!-- run -->
```sh
flowkit run robotics.lab monitor > monitor.log &
while ! grep -q Слежу monitor.log; do sleep 0.1; done 2> /dev/null
flowkit programs robotics.lab
flowkit run robotics.lab monitor || true
kill $! && wait $! || echo "exit code $?"
```

<!-- output -->
```
programs:
- instance: robotics.lab
  program: monitor
  description: Следить за током стенда
  url: http://127.0.0.1:8400/
  running:
...
  service: false
  start: flowkit run robotics.lab monitor
error:
  code: program_running
...
exit code 143
```

| Field of `programs` | Meaning |
|---|---|
| `instance`, `program`, `description` | Which program it is |
| `url` | Where it can be seen, when the extension says so. Settings are filled in, words of the command line are not |
| `running` | The processes with their start in UTC; empty when none runs |
| `service` | Whether it is handed to the [service manager](services.md) |
| `start` | The command for the person |
| `problem` | `code_not_approved`, when the code must be approved first |

An agent may ask this and may pass on `url` and `start`; the overview of an instance tells it that there are programs.

A process counts only while it is alive. FlowKit recognizes it by its number together with its start time and the start of the computer, so after a crash or a restart no foreign process with the same number is taken for it. If the command `flowkit run` itself is killed with `SIGKILL`, the program goes on, and stays in this list until it ends.

`program_running` protects a program that cannot share its port or its files. A program that can run several times says so with `several: true`, and then `running` lists all of them. The check is for each instance: the same program may run for two instances at once.

FlowKit has no command to stop a program and does not watch whether it still answers. End it in its terminal, or with `kill` and the number under `running`.

## What is not guaranteed

- **No sandbox.** A program has all rights of the person, like any program they start.
- **No restart** after a crash, and no start at login. That is what a [service](services.md) is for.
- **No updates.** An upgrade of the extension does not touch a running program; it goes on with the old code.
- **No push from FlowKit.** A program hears of changes when it asks, for example with `$FLOWKIT_BIN wait` ([What do wait and changed return?](waiting.md)).
