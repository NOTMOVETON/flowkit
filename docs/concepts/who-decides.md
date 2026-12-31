# What does an agent decide itself, what does it ask, and what is only for a person?

An agent does by itself what can be undone inside an instance and asks you before it does more than that. Some things it cannot do at all: only a person can. The first two are behaviour that Core teaches, and an instance can move things between them. The third is enforced by the kernel, and nothing moves it.

| The agent does by itself | The agent asks first | Only a person can do |
|---|---|---|
| edit, register and link notes | accept or revert a text changed outside the session | create or approve a project, approve the code of an extension |
| keep the state, create works, close finished ones | deal with a missing file | install, upgrade or uninstall an extension |
| choose a skill, call another extension once | delete a note or anything in the archive; cancel a work | start a program, or hand it to the service manager |
| go on with stated assumptions when another agent called it | change rules, settings, layout or visible extensions; connect or disconnect | store a secret, or give one to code |
| | start a big job from a short request | let note texts go to an external service, or change your settings |
| | anything else that cannot be undone or reaches beyond the instance | download a search model, use a path outside the project |

## The first two columns are advice

The line between them is a text of Core that every agent gets when it opens the project. The kernel accepts the commands of the second column from an agent: it cannot know whether you were asked. An instance moves the line in either direction with a local rule, in plain words:

```yaml
# instance.yaml
rules: Закрывать работы только после моего согласия.
```

Some commands of the second column have a guard of their own: an edit made outside the session is not registered until somebody decides about it, and a note that others refer to leaves the map only with `--force`. A guard stops an accident. It is not a question put to you.

Here a person has edited a note before an agent's session came to it. The agent cannot take the text over by simply registering it:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics
printf 'Берём DDS.\n' > robotics/решение.md
flowkit register robotics решение.md --session вчера
printf 'Берём Zenoh.\n' > robotics/решение.md
flowkit open robotics --session сегодня
```

<!-- run: fails -->
```sh
flowkit register robotics решение.md --session сегодня
```

<!-- output -->
```
error:
  code: changed_outside
...
```

The agent is expected to show you the difference and ask. `flowkit accept`, which keeps your text, is a command it may run itself.

## The third column is enforced

These commands refuse to run without an interactive terminal, are not offered to agents as tools, and mostly show exactly what they are about to allow or change and wait for `yes`. An agent that tries gets the command to pass on:

```
$ flowkit upgrade reading-list          # without a terminal
error:
  code: human_required
  message: 'Only a person can run upgrade, in an interactive terminal: flowkit upgrade reading-list'
  details:
    command: upgrade
```

A local rule cannot give any of this away: a line such as "approve code without asking me" changes nothing. Which approvals there are, what each covers and how long it holds, is in [approvals](../contracts/approvals.md); how the commands ask is in [human commands](../contracts/human-commands.md).

## Where the line is

Between the first two columns the question is whether it can be undone inside the instance. Closing a finished work can: `reopen` brings it back. Disconnecting the instance changes the project around it, so the agent asks.

Between the second and the third the question is whether it reaches beyond the content of the project: which projects agents may read, what may run on your machine, what may leave it, which secrets and outside files are used, and what all your projects share. Disconnecting an instance and uninstalling its extension both take something out of use, and both can be undone. The first changes a line in the `flowkit.yaml` of this project, so an agent may do it after asking. The second removes files that all your projects use, so only you can.

## Two things nobody decides for you

**What something means.** FlowKit notices changed files, links in the text and lost references. It does not invent what a link means or judge whether an edit of yours was intended; somebody states it.

**That something runs.** Nothing runs in the background unless you start it. Changes are found when an instance is entered, a note is read or somebody waits for them; a plugin only makes this happen sooner. Programs of extensions run when you start them.
