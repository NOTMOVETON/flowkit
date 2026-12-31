# How do I install the flowkit program?

Clone the repository and run its script: `git clone https://github.com/NOTMOVETON/flowkit.git ~/flowkit`, then `~/flowkit/scripts/install.sh`. It installs the command `flowkit` for your user with `uv` and prints the commands that add the plugin to Claude Code and to Codex, without running them. `flowkit --version` shows that it worked.

You are the owner of the machine and want FlowKit on it. You need:

- Linux or another POSIX system;
- Python 3.10 or later;
- git;
- [uv](https://docs.astral.sh/uv/getting-started/installation/).

## Install

```sh
git clone https://github.com/NOTMOVETON/flowkit.git ~/flowkit
~/flowkit/scripts/install.sh
```

The script installs the program from the checkout it lies in, with `uv tool install`. It needs the network to fetch the repository and the Python packages. It asks nothing, needs no root and writes nothing into your projects. After the line about where the program is, it prints what is left to do:

```
FlowKit is installed: /home/you/.local/bin/flowkit

Add the plugin to Codex, then start Codex again and review the hooks with /hooks:
  codex plugin marketplace add '/home/you/flowkit'
  codex plugin add flowkit-v2@flowkit-local

Add the plugin to Claude Code, then start a new session:
  claude plugin marketplace add '/home/you/flowkit'
  claude plugin install flowkit@flowkit

Approve a project you trust, in its folder:
  flowkit allow        for a project that already has flowkit.yaml
  flowkit init         to create one
```

Keep the checkout: the plugin commands take the plugins from it, and [upgrading](upgrade-flowkit.md) pulls into it. The installed program is a copy, so a change in the checkout takes effect only when you run the script again.

## Options

| Option | Effect |
|---|---|
| `--git [REF]` | install from the git repository, at a branch or tag, instead of from the checkout. This is what happens anyway when the script does not lie in a checkout. The plugin commands it prints then name the repository |
| `--semantic` | also install the packages for [search by meaning](search-by-meaning.md) on this machine, and print the command that downloads its model |
| `--force` | replace a `flowkit` program that is already installed |
| `-h`, `--help` | show the options |

An unknown option prints the usage and ends with exit code 2 before anything is installed.

## Check the result

<!-- run -->
```sh
flowkit --version
```

<!-- output -->
```
FlowKit 0.10.0
```

`flowkit help` lists the commands, and `flowkit help <command>` the arguments of one. The goal is reached when both answer in a new terminal. Nothing else is created by the installation: the [folders for your settings, installed extensions and caches](../contracts/folders-and-files.md) appear when something is first written there.

## When it does not go through

| What you see | What to do |
|---|---|
| `install.sh: uv is required.` | install uv, then run the script again |
| `install.sh: <path> is already installed. Repeat with --force to replace the installation made by uv.` | repeat with `--force`. It replaces what uv installed, not a `flowkit` that you put on `PATH` another way |
| `<folder> is not on PATH, or another flowkit comes first.`, or later `flowkit: command not found` | run `uv tool update-shell` and open a new terminal; `command -v flowkit` shows which program answers |
| a warning that the program the plugins would start is not this FlowKit | remove the other `flowkit` from `PATH`, or set `FLOWKIT_BIN` as below |

A run without `--force` on a machine that has the program changes nothing:

```
install.sh: /home/you/.local/bin/flowkit is already installed. Repeat with --force to replace the installation made by uv.
```

## Which program the plugins start

The plugins start `flowkit` as found on the `PATH` of the agent environment. To make them start another one, set the variable `FLOWKIT_BIN` to its full path, in the environment from which you start Claude Code or Codex. When neither is found, the plugin reports:

```
The FlowKit program was not found: flowkit. Install it with scripts/install.sh or set FLOWKIT_BIN.
```

An application started from a menu may have a shorter `PATH` than your terminal. In that case `FLOWKIT_BIN` or a change of that environment is the way out.

Next: connect [Claude Code](install-in-claude-code.md) or [Codex](install-in-codex.md), or let an agent [work without a plugin](work-without-plugin.md); then [start a project](start-project.md).
