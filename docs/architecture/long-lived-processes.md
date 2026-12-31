# What does a process keep between two commands?

By default nothing: a command builds what it needs and leaves nothing behind. A process that runs many commands can own one object `Kept` and pass it to every `dispatch`. The kernel then puts four kinds of costly things there: loaded models, parsed maps, the word stems of search and the vectors of search. Before it uses the maps or vectors again, it checks that the files behind them are the same. What nobody has asked for during 10 minutes is let go.

Only the MCP server is such an owner today. Every command line call and every hook is a process of its own and ends with its command.

## Why it exists

Everything the kernel does is quick enough from nothing except for one thing: a search by meaning has to load a model first. A search in a fresh process therefore takes about ten times as long as in one that has everything already; the measured times are in [Which search models are there, and what does each need?](../contracts/search-models.md) An agent that searches ten times in a session would wait for the loading ten times.

Keeping things has a price. Every open session has an MCP server of its own, so three sessions would hold three models in memory all day. This is why idle things are let go.

## What is kept

| Thing | Key | How it is known to be current |
|---|---|---|
| Parsed maps of a project | `("maps", <root>)` | The digest of each `map.yaml` is computed for every command and compared |
| Stems of words | `"normalizer"` | The stem of a word never changes |
| Matrix of vectors, and that no chunk lacks one | `("vectors", <index folder>)`, `("complete", <index folder>)` | A stamp from the state of the index: the file, its rows, the number of chunks and the highest chunk |
| A loaded model | its name, revision and number of threads | The files of a revision do not change. Another model or revision has another key |

The object itself is in `flowkit/kernel/io/kept.py` and knows none of these. It has one important method, `get(key, make)`: it gives the thing with this key, and calls `make` if there is none.

- Two threads that ask for the same key at the same time get the same object; the second waits until the first has made it. Threads with other keys are not held up.
- If `make` fails, nothing is kept, and the next caller tries again. A model that was missing is therefore found as soon as a person has fetched it, without a restart.
- A command without an owner gets a `Kept` of its own, which ends with it. The code of the kernel does not have to ask whether somebody owns one.

## What is never kept

The project, its instances, the state, bindings, approvals and settings are read for each command. They can change at any time through another process, an editor or git, they are quick to read, and a stale approval would be a mistake with consequences.

Connections to the database are not kept either. Each access opens the file, does one transaction and closes it, so a server that is only waiting holds no lock and nobody has to wait for it.

There is also no state in modules of the kernel: [Which part of the kernel may use which?](layers.md)

## Seen from outside

The script plays a server. It owns a `Kept` with a limit of 3 seconds instead of 600 and searches; then another process registers a note; then it searches again with the same object.

<!-- setup
flowkit init
mkdir -p robotics/claims && echo "# Захват" > robotics/claims/grip.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics claims/grip.md --about "Why the gripper slips"
flowkit config search.semantic off
bin="$(dirname "$(command -v flowkit)")"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$bin/flowkit")' exec '$(sed -n '1s/^#!//p' "$bin/flowkit")' \"\$@\""; } > "$bin/python"
chmod +x "$bin/python"
-->
<!-- file: server.py -->
```python
import subprocess, time
from flowkit.kernel.api import Kept, dispatch

kept = Kept(idle_seconds=3)

def search():
    answer = dispatch("search", {"query": "sensor", "instance": "robotics"}, session="s-1", kept=kept)
    print("found:", [item["path"] for item in answer["results"]], "- things kept:", kept.release_idle())

search()
with open("robotics/claims/sensor.md", "w") as note:
    note.write("# Which sensor sees the slip\n")
subprocess.run(["flowkit", "register", "robotics", "claims/sensor.md"], stdout=subprocess.DEVNULL, check=True)
search()
time.sleep(4)
print("after a pause:", kept.release_idle())
search()
```

<!-- run -->
```sh
python server.py
```

<!-- output -->
```
found: [] - things kept: 2
found: ['robotics/claims/sensor.md'] - things kept: 2
after a pause: 0
found: ['robotics/claims/sensor.md'] - things kept: 2
```

The note that the other process registered is found, although the maps were kept: the digest of `map.yaml` was another one, so this map was read again. The two things are the maps and the word stems. No model is among them, since search by meaning is switched off here. After the pause both are gone, and the last search made them anew.

## When things are let go

`Kept` looks at the time by itself. As soon as it holds something, a timer is set for the moment at which the oldest thing could have been idle for long enough; nothing runs while nothing is kept. When a thing is let go, a command that is still using it is not disturbed, because it holds the object itself. On Linux the process then hands the freed memory back to the system, which it would otherwise keep: with a model these are hundreds of megabytes.

The time belongs to the owner: the MCP server uses `Kept(600)`. An owner that gives no time keeps everything until it ends, which suits a script that does one long job.

## The server as a process

The MCP server (`flowkit/adapters/mcp/server.py`) reads one message on each line and starts a thread for every tool call, so a `wait` of many minutes does not stop a `read`. All threads share the one `Kept` and nothing else of the kernel: each call has a `Kernel` of its own. Changes to the project are ordered by the project lock in the file system, as between processes. When the environment closes the connection, running calls get 10 seconds to finish; what is still running then ends with the process. A `wait` loses nothing by this, since nothing counts as told before its answer was written.

It keeps two more things of its own, both small: the key and the folder it was started with, for calls that name neither.

A restart loses nothing but time. All that has to survive is in files or in the database: [Where is what stored, and what survives when it is lost?](stored-state.md)

## What can go wrong

**A model does not fit into memory or cannot be loaded.** The search answers by words and names the reason under `unavailable`. The next call tries again.

**A map is changed while a command runs.** The command goes on with the map as it was when it first asked for it. A command that writes reads again inside the project lock, so it never saves on top of a version that it has not seen.

**The program FlowKit is upgraded while a server runs.** The server goes on with the old code until the session ends, while hooks and shell calls already use the new one. If the new version has changed the tables of an area in the database, the old server answers `incompatible_store` for them. Starting the session anew helps.

## Adding something

Before you put another thing there, three questions need an answer. Is it really slow to make? A few milliseconds are not worth it. How will a later command know that it is still right? It needs a digest, a stamp or a key that changes with the content; a time limit is no answer to that question. And who may change it? Threads share the object, so it is either never changed after it was made or it is replaced as a whole under its key.

The nearest thing that fails this test is the loaded project itself. It is made of `flowkit.yaml`, all `instance.yaml`, the manifests of extensions and the approvals. A stamp for all of these would have to read nearly all of them, so it would save little and could be wrong.

Your own program can be such an owner too. It imports `Kept` and `dispatch` from `flowkit.kernel.api` as the example does. A program of an extension should not do that but call `flowkit`, since it does not know in which environment FlowKit is installed: [What does flowkit run guarantee to a program and to its user?](../contracts/programs.md)
