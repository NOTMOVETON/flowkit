# How do I remove FlowKit, and what stays?

Disable the programs you keep running, remove the plugin from your agent environment and run `uv tool uninstall flowkit`. Your projects stay: notes, maps and state are ordinary files. In each git repository also remove the section `merge.flowkit` from the git configuration, because git would go on calling the program that is gone.

You are the owner and want FlowKit off your machine.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q -b main
flowkit init --description "Личная вики" --agents-file
flowkit connect core robotics --description "Робототехника"
printf '# DDS\n' > robotics/dds.md
flowkit register robotics dds.md
git add -A && git commit -qm wiki
git checkout -qb other && printf '# QoS\n' > robotics/qos.md && flowkit register robotics qos.md && git add -A && git commit -qm qos
git checkout -q main && printf '# ROS\n' > robotics/ros.md && flowkit register robotics ros.md && git add -A && git commit -qm ros
cp -a ~/wiki ~/forgotten
-->

## Remove the program and the plugin

Do this in this order, because the first step needs the program:

1. Stop the programs that systemd keeps running for you, because nothing else removes them. `ls ~/.config/systemd/user/flowkit-*.service` lists them, and the line `Description` in each file names the program, the instance and the project. In that project run `flowkit service-disable <instance> <program>`. For an instance that you have [disconnected](disconnect-instance.md), the address in that line works too, and so does its folder.
2. Remove the plugin:
   - Claude Code: `claude plugin uninstall flowkit@flowkit`, then `claude plugin marketplace remove flowkit`
   - Codex: `codex plugin remove flowkit-v2@flowkit-local`, then `codex plugin marketplace remove flowkit-local`
3. `uv tool uninstall flowkit`

In each pair the first command removes the plugin and the second forgets where it came from. They were tried in Claude Code 2.1.358 and codex-cli 0.180.0; the `uv` command was not run for this note. The checkout `~/flowkit` is an ordinary folder that you can delete afterwards.

## Clean up a repository

In each project that lies in git:

<!-- run -->
```sh
cd ~/wiki
git config --remove-section merge.flowkit
sed -i '/^# FlowKit merges these files/,/^# End of the FlowKit list\.$/d' .gitattributes
sed -i '/^This project is managed with FlowKit:/d' AGENTS.md
rm -r .flowkit
git status --short
```

<!-- output -->
```
 M .gitattributes
 M AGENTS.md
```

The first line removes the merge driver from `.git/config`, the second the list of files that FlowKit wrote into `.gitattributes` between its two comment lines, the third the line that sends agents to `flowkit open`; if your `CLAUDE.md` has that line too, remove it there as well. `.flowkit/` holds only the memory of this machine and is ignored by git. Commit the two changes.

`flowkit.yaml`, `instance.yaml`, `map.yaml` and the folders `state/` and `archive/` are your data: ids, links, descriptions and works. Keep them. They are plain YAML, readable without FlowKit, and a later installation picks them up; it asks for `flowkit allow` again if you deleted your configuration folder. `.secrets/` in a project holds the keys you stored for it; delete it when nothing else reads them.

The goal is reached when `command -v flowkit` and `ls ~/.config/systemd/user/flowkit-*.service` find nothing, a new session of your agent mentions nothing of FlowKit, and `git config --get-regexp merge.flowkit` in your repositories prints nothing.

## What is left on the machine

Your own folders are not removed by uninstalling:

| Folder | Holds |
|---|---|
| `~/.config/flowkit/` | your settings, your secrets for all projects, everything you approved |
| `~/.local/share/flowkit/` | installed extensions |
| `~/.cache/flowkit/` | downloaded search models, some hundreds of megabytes each |

With `FLOWKIT_HOME` or the XDG variables set they are [elsewhere](../contracts/folders-and-files.md). Delete them by hand if you do not mean to come back. Deleting the configuration folder deletes your secrets, and nothing brings them back.

## If you forget a service

A service whose program is gone stays enabled. systemd tries to start it at each login, fails, and gives up after five tries. Without `flowkit` remove it with the tools of the system, once for each file that `ls ~/.config/systemd/user/flowkit-*.service` shows:

```sh
systemctl --user disable --now flowkit-board-2e5a060936b0.service
rm ~/.config/systemd/user/flowkit-board-2e5a060936b0.service
systemctl --user daemon-reload
```

These are the steps that `service-disable` takes; they were not run against a real systemd for this note. The permission that `service-enable` stored stays in `~/.config/flowkit/` and goes with that folder.

## If you forget the git configuration

A repository that still names the merge driver calls `flowkit` at the next merge of a map or a state file. The example runs the merge with a `PATH` that does not hold the program, in a second copy of the repository that was not cleaned:

<!-- run: fails -->
```sh
cd ~/forgotten
PATH=/usr/bin:/bin git merge --no-edit other
```

<!-- output -->
```
...
Auto-merging robotics/map.yaml
CONFLICT (content): Merge conflict in robotics/map.yaml
Automatic merge failed; fix conflicts and then commit the result.
```

Among the lines before stands `flowkit did not merge this file, so git merged it by line`. The file has the usual marks of git where both branches changed the same lines, and counts as unmerged even when there are none. You can finish the merge as in any YAML file. To let git do without FlowKit from now on, `git merge --abort` returns the repository to where it was:

<!-- run -->
```sh
git merge --abort
git config --remove-section merge.flowkit
git status --short
```

Now merge again. Without the driver git merges these files line by line and marks what it cannot join. Two branches that both added notes to the same map can then conflict where FlowKit would have joined them; resolve such a conflict by hand, keeping both entries, as in any YAML file. Install FlowKit again and run `flowkit setup-git` to have [merging by record and field](../contracts/merging.md) back.
