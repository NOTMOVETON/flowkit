# What is a project, and what does its border decide?

A project is a folder with `flowkit.yaml`. Everything that belongs together lies under it: the instances, their notes and state, and the list of extensions with their versions. Its border decides what can be linked to what, what a search can reach, which versions of extensions apply and what a person has to approve. Two projects are two separate worlds: FlowKit follows nothing from one into the other.

A project is usually a git repository, and everything in it goes into git except `.flowkit/`, the memory of this machine, and, unless you decide otherwise, `.secrets/`. Which file lies where is in [folders and files](../contracts/folders-and-files.md).

## Which project a command works in

A command takes the nearest folder with `flowkit.yaml`, from the current folder upwards, or the one you name with `--root`. You can run it from any subfolder.

## What the border decides

| | Inside one project | Across two projects |
|---|---|---|
| Links between notes | any note of any instance, as `<address>:<id>`, if its extension is [visible](../contracts/visibility.md) | none |
| Search | one instance, one with those inside its folder, or the whole project | none |
| Addresses | unique | each project has its own; the same address may mean different folders |
| Extension versions | one version of each extension, for all instances | each project chooses its own |
| Approval of the project | one, for the whole project | each needs its own |
| Sessions, what they have been told, assignments, search index | in `.flowkit/` | nothing is shared |

What one user has is shared by all their projects on a machine: the installed extensions, the settings in `config.yaml`, the secrets in the user's store and the downloaded search models.

So the choice is about links. A wiki where a conclusion about one subject may rest on a note about another is one project. Two bodies of work that never refer to each other can be two. When you work on a code repository from your wiki, keep the instance in the wiki and name the code in it (`project: {code: ...}` in [`instance.yaml`](../contracts/instance-yaml.md)); a folder outside the project has to be [approved](../contracts/paths.md). Notes in the code repository that are to be linked have to lie inside the wiki.

## The border in an example

Two projects lie next to each other: a wiki and the repository of a robot arm.

<!-- run -->
```sh
mkdir ~/wiki ~/arm-fw
cd ~/arm-fw
flowkit init --description "Прошивка манипулятора"
flowkit connect core docs --description "Документация"
printf '# Замеры задержки\n' > docs/замеры.md
flowkit register docs замеры.md
cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
printf '# Бюджет задержки\n\nСм. [замеры](../../arm-fw/docs/замеры.md).\n' > robotics/бюджет.md
flowkit register robotics бюджет.md
```

The note of the wiki cannot be linked to the note of the other project, because the wiki has no such address:

<!-- run: fails -->
```sh
flowkit link robotics бюджет based_on docs:замеры
```

<!-- output -->
```
error:
  code: unknown_instance
  message: No instance has the address 'docs'.
...
```

The link in the text stays what it is, an ordinary link for a reader. FlowKit does not report it as broken or as lacking a meaning, and it does not notice when the file it leads to moves:

<!-- run -->
```sh
flowkit problems robotics
```

<!-- output -->
```
instances:
- instance: robotics
  isolated:
  - бюджет
```

(`isolated` only says that no link in any map leaves or reaches the note.)

## Approval is per user and machine

`flowkit init` shows what it is about to create and, when a person types `yes`, approves the new project. A project that arrives by `git clone`, and also a folder that was copied or moved, has to be approved there with `flowkit allow`; the approval is stored with the user, never in the project. Until then FlowKit gives no text of the project to an agent. Here the approval is withdrawn to show the refusal:

<!-- run: fails -->
```sh
flowkit revoke
flowkit open
```

<!-- output -->
```
...
error:
  code: project_not_approved
  message: 'A person must review this project and run: flowkit allow'
...
```

`flowkit status` still answers and says that the project is not approved. After `flowkit allow` everything works as before. The other things a person has to approve on each machine are in [approvals](../contracts/approvals.md); taking a project to another machine is in [open a project elsewhere](../scenarios/open-project-elsewhere.md).
