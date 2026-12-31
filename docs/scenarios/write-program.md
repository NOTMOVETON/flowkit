# How do I write a program that keeps running?

Declare it under `programs` in `extension.yaml` with a description and the command line that starts it. A person starts it with `flowkit run <instance> <program>` or keeps it running as a service; agents see that it exists and cannot start it. The program runs in the folder of the instance with the environment of that person, finds the project in `FLOWKIT_*` variables, and reads and changes the project only through the `flowkit` command. An operation answers one call and ends; a program is for what keeps running, such as a page in the browser or something that fetches mail ([operation or program](../concepts/operation-and-program.md)). An extension has no schedules.

The author of `decisions` wants a page that shows the open questions, and a way to put a question in from outside, so that an agent hears of it.

## Starting state

The extension has a skill `decide` and no programs.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/programs
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
-->

## The program

The program is an ordinary script. It may use any interpreter and packages that the person has. This one is written for the Python of the standard library:

<!-- file: extensions/decisions/programs/board.py -->
```python
"""Show the works of the instance on a page, or add one, through the flowkit command."""

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import subprocess

INSTANCE = os.environ["FLOWKIT_INSTANCE"]


def flowkit(*words):
    """Run a command of FlowKit in this project and return its answer."""
    command = [os.environ["FLOWKIT_BIN"], *words, "--root", os.environ["FLOWKIT_PROJECT_ROOT"], "--json"]
    answer = json.loads(subprocess.run(command, capture_output=True, text=True, check=False).stdout)
    if not answer["ok"]:
        raise RuntimeError(answer["error"]["message"])
    return answer


def page():
    """Return the page as HTML."""
    works = flowkit("state", INSTANCE, "works")["state"]["works"]
    items = "".join(f"<li>{escape(work['title'])}" for work in works.values())
    return f"<!doctype html><meta charset=utf-8><h1>{escape(INSTANCE)}</h1><ul>{items or '<li>nothing'}</ul>"


class Handler(BaseHTTPRequestHandler):
    """Answers every request with the page."""

    def do_GET(self):
        """Send the page, read anew for every request."""
        body = page().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    """Serve the page until Ctrl-C; with --print show it once, with --add record a question."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print", action="store_true", dest="show")
    parser.add_argument("--add", nargs=2, metavar=("NAME", "TITLE"))
    args = parser.parse_args()
    if args.add:
        flowkit("set", INSTANCE, f"works.{args.add[0]}", f"title={args.add[1]}")
        print("added", args.add[0])
    elif args.show:
        print(page())
    else:
        server = ThreadingHTTPServer(("127.0.0.1", 8322), Handler)
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


main()
```

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
entry: {text: "Run `flowkit follow <instance>` when you wait for new questions."}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md

programs:
  board:
    description: A page in the browser with the open questions
    run: [python3, programs/bord.py]
    url: http://127.0.0.1:8322/

state:
  works: core.works
```

- **`description`** is what a person reads before they start or approve the program.
- **`run`** is the command line as a list of words. No shell reads it. A word with a slash or ending in `.py` is a file of the extension; `python3` is looked up like any program.
- **`url`** is optional and says where the program can be seen. `{{settings.<name>}}` in it inserts a [setting](define-brief-and-result.md), for example a port that the owner may change.

A program may also list [`secrets`](use-secret-in-extension.md), and `several: true` allows a second one beside the first; without it a second start is refused with `program_running`. The exact rules are in [what may stand in extension.yaml](../contracts/extension-yaml.md).

`validate` checks that the files of the command line exist. There is a typing mistake above:

<!-- run: fails -->
```sh
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: missing_file
  message: 'program board run: Missing file or directory: /home/you/wiki/extensions/decisions/programs/bord.py A word with a slash names a file of the extension.'
...
```

## Connect and see it

<!-- run -->
```sh
sed -i 's/bord.py/board.py/' extensions/decisions/extension.yaml
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit programs choices
```

<!-- output -->
```
...
programs:
- instance: choices
  program: board
  description: A page in the browser with the open questions
  url: http://127.0.0.1:8322/
  running: []
  service: false
  start: flowkit run choices board
  problem: code_not_approved
```

`programs` is what an agent sees: what there is, whether it runs, where to look, and the command for a person. The entry of the instance names the programs too.

## A person starts it

A program is code of the extension, so a person has to approve it first:

<!-- run: fails -->
```sh
flowkit run choices board
```

<!-- output -->
```
error:
  code: code_not_approved
...
```

After `flowkit approve --path` for the working folder, or `flowkit install` for an installed version, the person starts it in a terminal. An agent gets `human_required` ([commands for a person](../contracts/human-commands.md)). Here a second session, `agent`, first follows the instance; then the person runs the program with `--add`. Words after `--` go to the program:

<!-- run -->
```sh
flowkit approve --path extensions/decisions
flowkit open choices --session agent > /dev/null
flowkit follow choices --session agent
flowkit run choices board -- --add dds "Какой DDS взять?"
flowkit wait --session agent --timeout 5
```

<!-- output -->
```
...
  programs, which only you start:
    board (python3 programs/board.py): A page in the browser with the open questions
...
added dds
Work `works.dds` of `choices` (Какой DDS взять?) is new.
- status: open

If you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.
```

The agent heard of the new work. That is how a program hands something to an agent: it creates a work with `set`, or saves a note into a folder with a [change rule](react-to-changed-note.md) and registers it. A change of a record of a records part does not reach anybody by itself. The sessions that hear are those bound to the instance, so say in your `entry` or in a skill when to run `flowkit follow` ([what a session hears](../contracts/bindings.md)). FlowKit itself adds to the entry of an instance with programs that `follow` exists, but not when your method needs it.

The page can be checked without the server:

<!-- run -->
```sh
flowkit run choices board -- --print
```

<!-- output -->
```
<!doctype html><meta charset=utf-8><h1>choices</h1><ul><li>Какой DDS взять?</ul>
```

Without arguments the program serves the page on `127.0.0.1` until Ctrl-C. The goal is reached: the person opens `http://127.0.0.1:8322/` and sees the questions, read from the instance for every request.

## What the program gets

To see what FlowKit hands to a program, run one that prints it:

<!-- run -->
```sh
cat > extensions/decisions/programs/env.py <<'P'
import os
for name in sorted(os.environ):
    if name.startswith("FLOWKIT_") and name != "FLOWKIT_HOME":
        print(name, "=", os.environ[name])
print("folder", os.getcwd())
P
sed -i 's/programs\/board.py/programs\/env.py/' extensions/decisions/extension.yaml
flowkit run choices board
```

<!-- output -->
```
...
FLOWKIT_EXTENSION_FOLDER = /home/you/wiki/extensions/decisions
FLOWKIT_INSTANCE = choices
FLOWKIT_INSTANCE_FOLDER = /home/you/wiki/choices
FLOWKIT_PROJECT_ROOT = /home/you/wiki
FLOWKIT_SESSION = program:choices.board
FLOWKIT_SETTINGS = {}
folder /home/you/wiki/choices
```

`FLOWKIT_SETTINGS` holds the settings in effect as a JSON object; it is empty here because no skill declares one. `FLOWKIT_BIN`, left out above, is the full path of the `flowkit` program, and `FLOWKIT_SECRET_...` are the secrets the program lists. All other variables, the terminal and the packages are those of the person, and there is no time limit. The exact guarantees are in [what `run` gives a program](../contracts/programs.md).

## Rules for the author

- Work in the project only with `$FLOWKIT_BIN <command> --root "$FLOWKIT_PROJECT_ROOT" --json`, and never edit maps or state files yourself. The session key in the environment marks the work as that of the program, so it is merged with the work of agents like any other.
- End on Ctrl-C and on SIGTERM; the service manager stops a program with a signal. The exit code reaches the shell.
- A page that listens on `127.0.0.1` can be opened by every user and every program of the machine. Show nothing there that you would not show them, and take no changes from it that you would not take from them.
- The output of a program is not filtered: print no secret.

A misspelled program name is refused with the names there are:

<!-- run: fails -->
```sh
flowkit run choices bord
```

<!-- output -->
```
error:
  code: unknown_program
  message: decisions has no program 'bord'.
  details:
    program: bord
    instance: choices
    known:
    - board
```

How the owner runs it, keeps it running after a restart and stops it is in [starting the page of an extension](run-program.md) and [keeping a program running](keep-program-running.md). A larger page with works and a queue is `examples/extensions/reading-list/programs/board.py` of the FlowKit repository.
