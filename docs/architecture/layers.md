# Which part of the kernel may use which?

A part of the kernel may import only from the parts below it, and the order is one fixed list of 14 layers. A part, called an area here, is a folder or a module directly in `flowkit/kernel/`. Everything above the kernel, the command line, the MCP server and the plugins, may import one module of it: `flowkit.kernel.api`. The test `tests/kernel/test_kernel_architecture.py` holds the list and fails when an import breaks it.

The order answers the question a change begins with: where may the new function live so that everybody who needs it can reach it? It also keeps the areas replaceable. Nothing below an area knows it, so it can be rewritten without a change below.

## The picture

An arrow means "imports". Inside the kernel every area may import from all lines below its own, not only from the next one.

```
 plugins/claude   plugins/codex        manifest, hooks, start scripts, one skill
        │               │              start the program `flowkit`
        └──────┬────────┘
               ▼
 flowkit/adapters                      cli · mcp · claude · codex · common
               │                       import only flowkit.kernel.api
               ▼
 flowkit/kernel/
   14  api                             table of commands, dispatch, Kernel
   13  commands                        one module for each group of commands
   12  hooks                           change rules, events, bindings, waiting
   11  operations · programs           code of extensions: called by agents · started by a person
   10  sessions                        what each session received, assignments, receipts, notices
    9  context                         entries, skills, briefs
    8  state · search                  works and records · finding notes
    7  storage · secrets               notes, map, links, editions · keys for the code of extensions
    6  project                         flowkit.yaml, instance.yaml, addresses, connecting
    5  extensions                      manifests, contracts, sources, installed versions, approvals
    4  config                          settings of the user
    3  fields · schema                 names, versions and fields of descriptions · JSON Schema
    2  io                              files, YAML, paths, git, the project database
    1  errors                          KernelError and the list of codes
```

Areas on one line do not know each other. `state` does not import `search`, and `storage` does not import `secrets`. Within an area the modules may import each other freely; the list says nothing about that.

`flowkit/extensions/core` is not in the picture because it is not code of the kernel. Core is an extension like any other: [What are the kernel, a wrapper and Core?](../concepts/kernel-wrapper-core.md)

## What each area may see

The order permits more than the areas use. This is what they import now, without `errors`, `io`, `fields` and `schema`, which are open to all layers above them:

| Area | Imports from |
|---|---|
| `extensions` | nothing else |
| `project` | `config`, `extensions` |
| `storage` | `extensions`, `project` |
| `secrets` | `extensions`, `project` |
| `state` | `extensions`, `project`, `storage` |
| `search` | `config`, `project`, `storage` |
| `context` | `extensions`, `project`, `storage`, `state` |
| `sessions` | `project`, `storage`, `context` |
| `operations` | `extensions`, `project`, `secrets`, `state`, `context`, `sessions` |
| `programs` | `extensions`, `project`, `secrets` |
| `hooks` | `extensions`, `project`, `storage`, `state`, `context`, `sessions`, `operations` |
| `commands` | every area below |
| `api` | every area below except `sessions`, `operations` and `hooks`, which it reaches through `commands` |

Two entries surprise at first. `search` does not see `state`, although search finds closed works: the module that turns works into documents for search is `commands/closed_works.py`, which may see both, and it joins search through a registry. `storage` does not see `state`, although a note may not be forgotten while a work names it as material: `state` tells storage through a list in the kernel, `reference_sources`.

## Three narrower rules

**Four areas have a door.** From `storage`, `state`, `search` and `secrets` other areas import only the module `api.py`. It holds the data they exchange and, for the first three, the protocol of the service. So `from ..storage.api import Change` is allowed in `hooks`, and `from ..storage.register import register` is not, although `storage` lies below. Only `flowkit/kernel/api.py` is excepted, because it names the default implementations `Storage`, `State` and `Search`. Whoever needs the service gets it from the kernel: `kernel.open_storage()`, `kernel.open_state(storage)`, `kernel.search`, `kernel.secrets`.

**Other areas are imported by module.** `context`, `sessions`, `operations`, `programs`, `hooks` and the shared foundation have one implementation each, so higher layers import the functions they need from the module that has them, for example `from ..sessions.delivery import Delivery`.

**A name with a leading underscore stays in its module.** Another module of the same area may not import it either.

The kernel also imports no other package of FlowKit: no wrapper and nothing of `flowkit/extensions`. A wrapper uses only the names that `flowkit/kernel/api.py` lists in `__all__`: `BUNDLED`, `COMMANDS`, `Command`, `Kept`, `Kernel`, `KernelError`, `Services`, `Setup`, `UserPaths`, `discover`, `dispatch`, `dump`, `load_value`, `text_size`.

## How a lower area learns from a higher one

Imports go down, but news also has to go up. When storage registers an edit, search has to index it, the notes that rely on it need a notice and a change rule may have to fire. Storage knows none of these areas. The way up has three steps:

1. The lower area defines the form of the message. `storage/model.py` has the data `Change` and the type `Observer`, a function that takes changes.
2. The kernel object has an empty list, `kernel.change_observers`, and passes it to the storage it opens.
3. The higher area puts a function on the list in the `setup(kernel)` of its commands module. `commands/search.py` adds one that calls `kernel.search.follow(changes)`; `commands/hooks.py` adds one for notices and one for change rules.

At run time the call goes up, while no import does. All such lists are named in [Which parts of the kernel can be replaced, and where are they registered?](extension-points.md)

The kernel object itself is a special case. Functions of many areas take it as an argument, so they want to name its type, but `api` is the highest layer. Any module may therefore import exactly this name for type hints:

```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..api import Kernel
```

The close case that fails: the same line without the `if`, or `from ..api import dispatch` inside it. The first makes a circle when Python loads the modules, and the second is no type.

## No module keeps state

A module of the kernel holds constants, functions and classes. It never remembers anything between two calls, because several agents work at the same time in threads of one MCP server and a value left by one of them would reach another. The test looks for these forms in every module of the kernel:

- a mutable container at module level, such as `CACHE = {}`, `SEEN = set()` or `ITEMS = [1]`;
- the statement `global`;
- a change of a module-level value, such as `KNOWN[name] = 1` or `TABLE.setdefault(...)`, inside a function or as a statement of the module, also of an imported value;
- `+=` at module level.

A dictionary with content that nothing changes is a constant and is allowed, since a JSON Schema has to be one. Tables that are offered to others are wrapped in `MappingProxyType`, so that a change fails at run time too.

What has to live longer has three homes. Registrations live on the `Kernel` object of one command. Costly objects such as a loaded model live in `Kept`: [What does a process keep between two commands?](long-lived-processes.md) What has to survive the process lies in files: [Where is what stored, and what survives when it is lost?](stored-state.md)

## What a violation looks like

The test parses the source text and does not run it, so it also finds an import inside a function. These three lines were put into a copy of the kernel: `from ..hooks.signals import signal` in `storage/links.py`, `from ..state.service import State` in `hooks/works.py` and `_SEEN = {}` in `storage/refs.py`. Three tests failed, each with the place:

```
AssertionError: assert not ['flowkit.kernel.storage.links imports flowkit.kernel.hooks.signals: signal']
AssertionError: assert not ['flowkit.kernel.hooks.works imports flowkit.kernel.state.service: State']
AssertionError: assert not {'flowkit.kernel.storage.refs': ['_SEEN is a mutable container']}
```

| Test | Rule |
|---|---|
| `test_every_area_has_a_layer` | A new folder or module in `flowkit/kernel/` has a place in the table `LAYERS` |
| `test_an_area_imports_only_lower_layers` | The order |
| `test_a_replaceable_area_is_known_only_by_its_public_module` | The four doors |
| `test_the_kernel_knows_nothing_outside_itself` | No import of another FlowKit package |
| `test_private_names_stay_in_their_module` | Leading underscores |
| `test_wrappers_import_only_the_boundary_of_the_kernel`, `test_wrappers_use_only_the_exported_names` | The door of the kernel |
| `test_no_module_keeps_state` | No memory at module level |

The test sees imports, not intentions. A lower area that receives a service of a higher one as an argument and calls a method that its protocol does not promise passes the test and still breaks the border. The replacement tests in `tests/kernel/test_kernel_replacement.py` find some of these cases, because they put another service in the place of the default one.

## Where a new part goes

Put it into the lowest area that has everything it needs. A new area gets one line in `LAYERS`, below all that will import it. Two signs say that the place is wrong. If the area has to import from its own line or from above, either the function belongs higher or the message belongs into a list of the kernel. If an area below needs only one constant from it, the constant belongs down there. The file for each mechanism that exists already is in [In which file does a mechanism live?](code-map.md), and why the parts are kept replaceable is in [the decision about replaceable parts](../decisions/replaceable-parts.md).
