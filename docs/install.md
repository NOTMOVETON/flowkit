# Installation

You need Linux or another POSIX system, Python 3.10 or later, git and [uv](https://docs.astral.sh/uv/getting-started/installation/).

## The program

```sh
git clone https://github.com/NOTMOVETON/flowkit.git ~/flowkit
~/flowkit/scripts/install.sh
```

The script installs `flowkit` for your user with `uv tool install` and prints the commands for the plugins without running them. It has these options:

| Option | Effect |
|---|---|
| `--git [REF]` | Install from the git repository, at a branch or tag, instead of the checkout |
| `--semantic` | Also install the packages for [search by meaning](#semantic-search), and print the command that downloads its model |
| `--force` | Replace a `flowkit` that is already installed |

Check it with `flowkit --version`. If the shell does not find the program, run `uv tool update-shell` and open a new terminal. If a plugin should use another program than the `flowkit` on `PATH`, name it in the environment variable `FLOWKIT_BIN`.

## Claude Code

```sh
claude plugin marketplace add ~/flowkit
claude plugin install flowkit@flowkit
```

Start a new session in the folder of a project that you [approved](using.md#what-you-approve). `/flowkit:flowkit` shows the instances, `/flowkit:flowkit <address>` opens one or a skill.

## Codex

```sh
codex plugin marketplace add ~/flowkit
codex plugin add flowkit-v2@flowkit-local
```

Start Codex again and run `/hooks`: Codex runs the hooks of a plugin only after you reviewed them, and asks again when an update changes them. `$flowkit` shows the instances, `$flowkit <address>` opens one or a skill.

## Without a plugin

An agent with a shell needs only to know where to begin. This line in `AGENTS.md` of the project tells it:

```
This project is managed with FlowKit: begin a session with `flowkit open` and work by what it prints. `flowkit help` lists the commands.
```

`flowkit init --agents-file` adds the line to `AGENTS.md`, and to a `CLAUDE.md` that does not include `AGENTS.md`. In an existing project `flowkit status` reminds you of it while neither file names FlowKit.

Agents that work at the same time should each pass their own `--session <key>`; see [session keys](reference/commands.md#session-keys).

An environment that speaks MCP but has no plugin can start `flowkit mcp` as a stdio server and gets the agent commands as tools.

## What each environment can do

| | Claude Code | Codex | Shell only |
|---|---|---|---|
| The project entry arrives by itself when a session starts | yes | yes | no, the agent runs `flowkit open` |
| Commands as tools | yes | yes | no, as shell commands |
| Edits made with the editing tools are registered by themselves | yes | yes, those made with `apply_patch` | no, the agent runs `register` |
| An edit is stopped once when you changed the note before | yes | yes, with `apply_patch` | `register` refuses instead |
| Subagents get a session key of their own | yes, filled in by the plugin | yes, told at their start | no, each needs a `--session` key of its own |
| What a session [is bound to](using.md#which-session-hears-of-what) is watched while it is open | yes | no | no |
| An idle agent is woken by it | yes | no | no |
| `flowkit wait` returns at the next event or when a file is saved | up to about 30 minutes for one call | up to 50 seconds for one call, then the agent calls again | up to an hour |

Files changed by shell commands are not registered by themselves in any environment.

Claude Code watches files, and for each session only those that tell of what it is bound to. A new file that a program or another session registers wakes the agent. One that was only saved into a folder with a change rule does so if Claude Code reports changes of folders, which its documentation leaves open; otherwise it is reported with the next event or `wait`.

The table describes what the plugins are built for. They have been tested against the documented messages of both environments, not inside the running programs.

## Semantic search

Search by words needs nothing more. Search by meaning finds notes that use other words, and is off until its parts are there.

**On your machine.** Install the packages, then download the model: 232 MB, without an account. The download works only in your terminal and asks first, because FlowKit runs the files of the model on your computer.

```sh
~/flowkit/scripts/install.sh --force --semantic
flowkit fetch-model
flowkit index sync
```

`flowkit index sync` computes the vectors of all notes and shows how far it is. It uses the processor for a while: about a quarter of a second for each part of a note, so 100 short notes take a minute or two and 1,500 notes with 20,000 parts took 80 minutes. With 8 threads it is about a quarter shorter. Ctrl+C stops it, and the next run goes on from there. Meanwhile you can search: a search does a part of this by itself, for about two seconds, and says how many chunks are `waiting`; those are found by words only. Later only changed notes are computed again.

`flowkit search` and `flowkit index` name what is still missing under `unavailable` or `methods`, together with the command that helps. For the packages this is one that adds them to an installed program; run it as it is printed:

```
  enable: uv pip install --python <python of flowkit> 'numpy>=1.26,<3' 'onnxruntime>=1.23,<2' 'tokenizers>=0.21,<1'
```

After the download nothing uses the network. In a project of a FlowKit checkout the same packages are the extra `semantic`.

The model is a preset. Choose another with `flowkit config search.model <preset>`, then run `flowkit fetch-model` and `flowkit index sync` again; the answer says how long the new vectors will take.

| Preset | Choose it for | Download | Memory | Licence |
|---|---|---|---|---|
| `embeddinggemma-2` (default) | Notes in Russian and English | 232 MB | about 0.4 GB | Apache-2.0 |
| `embeddinggemma-2-full` | Notes in other languages too. Takes 1.4 times as long | 346 MB | about 0.55 GB | Apache-2.0 |
| `multilingual-e5-small` | An old computer: about ten times as fast, but finds clearly less. It was the default before | 136 MB | about 0.5 GB | MIT |

The models are EmbeddingGemma-2 by Google and multilingual-e5-small by Microsoft, converted for the processor by others; the [specification](design/kernel-spec.md#931-default-stack) names the exact files. A model uses four threads of the processor; `flowkit config search.threads 2` leaves more for other programs. In a session of an agent it stays in memory while it is used and is released after ten idle minutes.

**Careful search.** `flowkit search ... --careful` lets a second model read the best 20 hits and order them again, which takes seconds. It is a download of its own, 156 MB, Apache-2.0:

```sh
flowkit fetch-model --reranker
```

**With an external service.** Any service with an OpenAI-compatible `/embeddings` address works. The texts of your notes and your search queries are sent to it, so this takes your decision in a terminal:

```sh
flowkit config search.semantic http
flowkit config search.http.url https://openrouter.ai/api/v1/embeddings
flowkit config search.http.model <model>
flowkit set-secret openrouter-api-key --user
flowkit config search.http.key_secret openrouter-api-key
flowkit config search.external true
```

`key_secret` names a [secret](using.md#secrets) with the key; `key_env` can name an environment variable instead. A project can forbid external services with `search: {external: false}` in `flowkit.yaml`; it can never allow one. All values: [`config.yaml`](reference/formats.md#configyaml).

When the way of indexing changes, the index is rebuilt. If semantic search cannot be used, the search by words goes on and says so.

## Upgrading

```sh
git -C ~/flowkit pull
~/flowkit/scripts/install.sh --force
claude plugin update flowkit@flowkit
codex plugin marketplace upgrade flowkit-local
```

Take the line for your environment, start a new session, and in Codex review the hooks again. If you use semantic search on your machine, add `--semantic` to the second line. The model stays; when a new version prefers another one, `flowkit status` or a search says so once, with the commands to switch or to stay. Extensions are upgraded [per project](using.md#extensions).

## Uninstalling

```sh
claude plugin uninstall flowkit@flowkit
uv tool uninstall flowkit
```

For Codex, `codex plugin marketplace remove flowkit-local` removes the source of the plugin, and `enabled = false` under `[plugins."flowkit-v2@flowkit-local"]` in `.codex/config.toml` switches the plugin off.

Your projects stay as they are: notes, maps and state are ordinary files. What is left on the machine are `.flowkit/` in each project and the [per-user folders](concepts.md#where-things-live). In a repository also remove the FlowKit list from `.gitattributes` and the section `merge.flowkit` from `.git/config`, because git would go on calling the program.
