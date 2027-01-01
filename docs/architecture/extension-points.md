# Which parts of the kernel can be replaced, and where are they registered?

Three areas can be replaced as a whole: storage, state and search. Beside them there are registries for single parts, such as kinds of state, sources of extensions, search methods or sections of an entry, and lists through which one area hears of what another one does. All of them are attributes of the `Kernel` object. They are filled for each command anew, by the function `setup(kernel)` of the module that brings the part.

Agent environments are the one thing outside: they are listed in `flowkit/adapters/hosts.py`. The rest of the kernel, the foundation and the single implementations above it, is changed by editing it.

## Where a registration stands

A module in `flowkit/kernel/commands/` may have a function `setup(kernel)`. When a command starts, `api.py` builds a `Kernel` with the default parts and calls the `setup` of every module in the order of `AREAS`, and after them the function given to `dispatch(..., setup=...)`, if there is one. The last one wins, so a caller can replace what the modules have registered.

There are two ways to use this, and they reach differently far:

| Where you register | Who gets the part |
|---|---|
| In the `setup` of a commands module, by changing FlowKit | Everybody: command line, MCP server, hooks |
| In the argument `setup=` of `dispatch` | Only the process that makes this call. Tests and own programs use it |

FlowKit's own wrappers pass no `setup=`, and there is no setting and no plugin folder from which the kernel would load foreign Python code. A part that shall work in the daily command `flowkit` has to be in its code. This is intended: code that runs inside the kernel has all its rights and passes none of the approvals that code of extensions needs. For what a method needs, an extension with an operation or a program is the right way, not a part of the kernel.

## Areas replaced as a whole

| Area | Registered as | Protocols | The kernel gives it out as |
|---|---|---|---|
| Storage | `kernel.services.storage` | `StorageFactory`, `StorageService` in `storage/api.py` | `kernel.open_storage()` |
| State | `kernel.services.state` | `StateFactory`, `StateService` in `state/api.py` | `kernel.open_state(storage)` |
| Search | `kernel.services.search` | `SearchFactory`, `SearchService` in `search/api.py` | `kernel.search` |

What is registered is a function that opens the service, not the service. Storage and state are opened anew for each use and see the files as they are at that moment. State works through the storage it is given and never beside it, and search gets a storage with each question. So another storage reaches state and search without a change in them.

A replacement has to keep the files. Hooks, git and people read `map.yaml`, `works.yaml` and the notes directly, and another machine may use the default service for the same project. The formats are promises of their own, for example [What stands in map.yaml?](../contracts/map-yaml.md) What a service does behind them, a database, another index, another cache, is its own affair.

## Parts registered one by one

| What | Registered in | Protocol | Rule when there are several |
|---|---|---|---|
| Kind of state | `kernel.state_kinds["<name>"]` | `Kind` in `state/api.py` | Chosen by `kind:` in a manifest |
| Source of extensions | `kernel.sources.register(kind)` | `SourceKind` in `extensions/sources.py` | The newest is asked first; the first that accepts the text is used |
| Service manager | `kernel.service_managers` | `ServiceManager` in `programs/services.py` | The first in the list that is available |
| Document source, search method, embedder, local model | `kernel.search_parts`: `sources`, `retrievers`, `embedders`, `models` | `search/api.py` | Sources and methods all work together; embedder and model are chosen by settings |
| Chunker, reranker | `kernel.search_parts.chunker`, `.reranker`, `.reranker_model` | the same | There is one |
| Section of an answer of `open` | `kernel.providers.register(name, provider, order=…)` | `Provider` in `context/providers.py` | All, by order; two with one name are a `ValueError` |
| Reader of state for instructions | `kernel.providers.register_state_reader(…)` | the same | There is one |
| Agent environment | `HOSTS` in `flowkit/adapters/hosts.py` | `Host` in `adapters/common/host.py` | Chosen by name on the command line |

For most of these a note shows one that works from beginning to end: [a kind of state](../scenarios/add-state-kind.md), [a source or a service manager](../scenarios/add-source-or-service-manager.md), [a part of search](../scenarios/replace-search-part.md), [an environment](../scenarios/write-wrapper.md) and [a command](../scenarios/add-command.md).

## Lists that carry news between areas

A lower area may not import a higher one, so it calls functions that others have put on a list.

| List | Called | Used by |
|---|---|---|
| `change_observers` | Once for each command, with all changes of notes it registered, after the project lock was released | Search, notices, change rules and events |
| `rename_observers` | With old and new names, when an instance, an id or the instance of a note changes | Notices, bindings, foreign edits |
| `folder_observers` | With the former and the new folder, when an instance is recognized at another place, inside the project lock | Foreign edits, notices, bindings, events and what change rules have done |
| `open_observers` | When an answer of `open` is ready and before it goes out. An error refuses the answer | State, to begin a work; events, to note that a session is there |
| `state_guards` | As a context manager around every change of the state of an instance, inside the project lock | Events about works |
| `reference_sources` | When storage wants to know who refers to a note | State: the materials of works. Such a note is not forgotten and its pinned edition is kept. A file that cannot be read is given as `Unread` and not raised, so that readers go on and name it |
| `reference_rewriters` | When an address or a note got another name | State, to correct these references |

The order in `change_observers` is the order of registration. An observer may return entries, which the answer of the command shows as `effects`. It gets facts that are already saved and cannot refuse them: if it raises a `KernelError`, the answer names the failure under `effects`, and the other observers are called all the same. Whoever wants to prevent something needs `state_guards` or `open_observers`, which run before the end.

## A small part, registered from outside

The script adds two things to a kernel of its own: an observer that writes a line for each registered change, and a section in the entry of an instance. `python` is the interpreter of the environment FlowKit is installed in.

<!-- setup
flowkit init
mkdir -p robotics/claims && echo "# Захват" > robotics/claims/grip.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics claims/grip.md --about "Why the gripper slips"
bin="$(dirname "$(command -v flowkit)")"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$bin/flowkit")' exec '$(sed -n '1s/^#!//p' "$bin/flowkit")' \"\$@\""; } > "$bin/python"
chmod +x "$bin/python"
-->
<!-- file: journal.py -->
```python
from pathlib import Path
from flowkit.kernel.api import dispatch
from flowkit.kernel.context.providers import Section

JOURNAL = Path("journal.txt")

def note_down(changes):
    with JOURNAL.open("a") as journal:
        journal.writelines(f"{item.event}: {item.instance.address}:{item.entry.id}\n" for item in changes)
    return ()

def journal_section(kernel, session, scope):
    if scope.kind == "instance" and JOURNAL.exists():
        yield Section("latest", "## Journal\n\n" + JOURNAL.read_text().splitlines()[-1])

def setup(kernel):
    kernel.change_observers.append(note_down)
    kernel.providers.register("journal", journal_section, order=400)

Path("robotics/claims/sensor.md").write_text("# Which sensor sees the slip\n")
dispatch("register", {"instance": "robotics", "paths": ["claims/sensor.md"]}, session="s-1", setup=setup)
answer = dispatch("open", {"address": "robotics"}, session="s-1", setup=setup)
print(answer["delivered"][-1])
print(answer["text"].partition("## Journal")[2].strip())
```

<!-- run -->
```sh
python journal.py
flowkit open robotics | grep -c Journal || echo "the installed command knows nothing of it"
```

<!-- output -->
```
robotics:journal:latest
new: robotics:sensor
0
the installed command knows nothing of it
```

The section takes part in everything that sections do: it has a slot name, is told once to a session and can be left out when space is short. The last line shows the border: the ordinary command has its own kernel without the two additions. To give them to everybody, the functions would become a module in `flowkit/kernel/commands/` with a `setup` and be named in `AREAS`.

## What is not replaced

| Areas | Why |
|---|---|
| `errors`, `io`, `fields`, `schema`, `config`, `extensions`, `project` | The foundation. Everything else is written in their terms: error codes, safe file access, formats as values. Another one would be another FlowKit. What varies in them has a registry: the sources of extensions |
| `context`, `sessions`, `operations`, `programs`, `hooks` | One implementation each, used directly by higher layers. What varies in them is in the tables above |
| `secrets` | One implementation, and others use only its `api.py`. A second way to hand out secrets would be a second place to check |
| `commands` | A module can be exchanged in `AREAS`, which is an edit of `api.py` |

A registration never changes a check. Approvals, the resolution of paths and the audience of commands are asked by the kernel itself and are on no list.

## When a registered part fails

It depends on whether others can go on without it. A search method that fails is left out of this search and named in the answer. A state kind that nobody has registered makes the instances of the extension that uses it broken, while the rest of the project works. An observer that raises a `KernelError` makes the answer of the command an error although its change is saved: [How does one command go from its caller to its answer?](command-path.md) A mistake in `setup` itself stops every command, because each of them builds a kernel.

Replaceable means tested as such. `tests/kernel/test_kernel_replacement.py` puts another part in the place of nearly every one named here and checks that no other area had to change. If you add a registry, add such a test. The reasons for the whole arrangement are in [the decision about replaceable parts](../decisions/replaceable-parts.md).
