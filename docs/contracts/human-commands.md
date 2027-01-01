# What does a command for a person guarantee?

It runs only in an interactive terminal, shows there exactly what it is about to allow or change, and goes on only after the person has typed `yes`. Any other answer changes nothing. A few calls need no `yes`, and one program that a person has handed to the service manager may start without a terminal; both are named below. An agent that calls such a command gets the error `human_required` with the line that a person has to run, and no option, setting, extension or local rule turns the check or the question off.

## Which commands are for a person

There are 19 of them. What they do reaches beyond one instance, or lets something happen that agents may not decide: reading a project, running code, using a secret, sending texts.

| Area | Commands |
|---|---|
| The project | `init`, `allow`, `revoke`, `allow-path`, `revoke-path`, `sync` |
| Extensions | `install`, `uninstall`, `approve`, `unapprove`, `upgrade` |
| Settings of the user and search | `config`, `fetch-model` |
| Secrets | `set-secret`, `allow-secret`, `revoke-secret` |
| Programs | `run`, `service-enable`, `service-disable` |

Reading is included where the whole command is for a person: `flowkit config` without a value also needs the terminal, because it shows settings of the user and not of the project. All other commands are open to agents, `connect` and `disconnect` too. What an agent does without asking and what it asks about first is a matter of the texts of Core, not of this check: see [What does an agent decide itself, what does it ask, and what is only for a person?](../concepts/who-decides.md)

## The check for a terminal

The command line accepts a command for a person when its input and its output are both terminals and the process has a controlling terminal (`/dev/tty`) that it can open. A pipe, a redirected output, a tool of an agent without a terminal, a scheduled job and a service do not meet this. The answer is then, for example for a call of `init` from a shell without a terminal:

```
error:
  code: human_required
  message: 'Only a person can run init, in an interactive terminal: flowkit init --description ''Личная вики'''
  details:
    command: init
```

- The exit code is 1.
- The kernel makes this check before it looks at the project or at the meaning of the arguments. An agent therefore gets `human_required` also for a call that would fail for a person. Only the command line itself can refuse earlier, when the line cannot be parsed.
- Nothing was read or changed. Repeating the call from the same place gives the same answer. The agent hands the line in `message` to the person and waits.
- The line repeats the arguments, quoted for a shell. A value that is given for a setting whose name contains `key`, `token`, `secret` or `password` is replaced by `<value>`, and the password in an address is left out, so that neither is repeated into a conversation:

```
error:
  code: human_required
  message: 'Only a person can run config, in an interactive terminal: flowkit config search.http.key ''<value>'''
  details:
    command: config
```

The MCP server does not offer these commands at all. A call by a guessed name is answered as a call of an unknown tool, also when the server itself happens to run in a terminal; see [How do the commands behave as MCP tools?](mcp-server.md) The hooks of the plugins call only commands for agents and wrappers.

## The question

The command writes one block to the terminal: a line with the action, the facts, lists where there are any, and the request to type `yes`.

<!-- setup
mkdir wiki shared && cd wiki && flowkit init >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect reading-list reading >/dev/null
-->
<!-- run -->
```sh
flowkit allow-path ../shared
```

<!-- output -->
```
Let this project use this folder outside it and everything in it:
  project: /home/you/wiki
  path: /home/you/shared

Type yes to go on: yes
root: /home/you/wiki
path: /home/you/shared
allowed: true
```

The part up to the typed `yes` is the question, the rest is the answer of the command. The following holds for every question:

- **It goes to the terminal, not to the output.** Question and answer use `/dev/tty`. A pipe such as `echo yes |` cannot answer it, and a redirected input does not pass the check for a terminal anyway.
- **It names resolved things.** Relative paths are shown as absolute ones, a version is shown when it was left out, and a digest is shown for the files of an installed extension.
- **It shows what will really be used.** `install` copies the files first and describes the copy, and exactly this copy is stored after the `yes`. A source that changes while the person reads has no effect.
- **Texts in it cannot control the terminal.** Descriptions come from projects and extensions. Characters that cannot be printed are shown as `?`, and line breaks become spaces, so a description cannot erase a line or add a false one.

Only `yes` counts, in small letters; spaces around it do not matter. `y`, `Yes`, an empty line, the end of the input and Ctrl+C all mean no:

```
error:
  code: not_confirmed
  message: Not confirmed. Nothing was changed.
```

After `not_confirmed` the project, the settings of the user and the installed extensions are as they were. The command may be repeated.

The `yes` is a consent and not a promise of success. Some conditions are checked only after it, and the command can still refuse. Here nothing was approved:

<!-- run: fails -->
```sh
flowkit allow-path ../missing
```

<!-- output -->
```
error:
  code: missing_file
  message: 'Missing file or directory: /home/you/missing'
  details:
    path: /home/you/missing
Let this project use this folder outside it and everything in it:
  project: /home/you/wiki
  path: /home/you/missing

Type yes to go on: yes
```

In this example the error is printed above the question only because the two went to different outputs; in a terminal the question comes first.

## What each question shows

| Command | Shown before the `yes` |
|---|---|
| `init` | project folder, description, whether git and files with rules are set up |
| `allow` | project folder, description, all instances with their extensions, all extensions with their sources |
| `revoke` | project folder |
| `allow-path`, `revoke-path` | project folder, resolved path; for `allow-path` also whether it is a file or a folder |
| `sync` | project folder, each declared extension with its source |
| `install` | extension, version, description, source, digest, operations with their files, programs with their command lines, secrets that they ask for |
| `approve` | the same without the source; for a working folder the folder instead of the digest |
| `uninstall`, `unapprove` | extension with version, or the folder; for `uninstall` also the source it came from |
| `upgrade` | project folder, version now, version to come, digest, operations and programs of the new version, and how to approve its code if that is not done |
| `config` | setting, value now, new value; for `search.external` the service that would get the texts |
| `fetch-model` | name of the model, address, licence, size |
| `set-secret` | name, store, file, where the content comes from; never the content |
| `allow-secret` | project, instance, extension, need, secret and its store, how it is given, which operations and programs receive it |
| `revoke-secret` | project, instance, need |

`set-secret` asks for a second input, the secret itself, and reads it without showing it. If the terminal cannot hide what is typed, nothing is stored, and the error `human_required` names `--from-file`.

## Commands that go on without a question

A question is asked when something else is about to be allowed or changed. It is left out in these cases; the terminal is still required:

- `run` starts the program at once. Starting it by hand is the consent, and the person sees it run and can stop it with Ctrl+C.
- `service-enable` and `service-disable` hand a program to the service manager and take it back at once. That too is starting and stopping by hand, and the answer says what was set up.
- `config` without a value only shows settings.
- `upgrade` to the version that the project already has changes nothing and answers `status: unchanged`:

<!-- run -->
```sh
flowkit upgrade reading-list
```

<!-- output -->
```
extension: reading-list
from: 1.0.0
to: 1.0.0
status: unchanged
```

There is one way to start a command for a person without a person. `service-enable` stores the consent that one program of one instance may start by itself, and from then on exactly the call `flowkit run <instance> <program>`, without arguments, passes without a terminal. Any argument, another program and another instance need the person again. How long this consent holds is in [What happens when a program is handed to the service manager?](services.md)

## What is not guaranteed

- **A terminal is no proof of a person.** FlowKit checks that there is a terminal, not who types. A program that an agent starts could open a terminal of its own and type `yes`. The rules that agents get forbid this, and the permissions of the agent environment have to prevent it; the kernel cannot.
- **The question does not judge.** It shows what an extension says about itself. That an operation does only what its description says must be read in its files.
- **The same effects by hand are not checked.** Who may write into the home folder of the user can change the files of FlowKit there. The checks on these files, listed in [What must a person approve, and how long does it hold?](approvals.md), notice files that others can write, not a change made with the rights of the user.

## How an agent proceeds

An agent that needs one of these commands says in one sentence what it is for, gives the person the complete line, and goes on after the person reports that it ran. It does not run the files of an extension itself as a way around the refusal: everything that an extension does goes through FlowKit commands, for the reasons in [Почему всё, что делает расширение, идёт через команды FlowKit?](../decisions/commands-only.md)
