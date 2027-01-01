# How is an answer of `open` put together?

`open` collects sections from several areas in a fixed order, leaves out those this session has confirmed before, and cuts the rest to a given size by whole sections. Nothing is noted as told while the text is being built. The answer carries a token, and only the command `ack` with this token makes the kernel remember the sections as received.

The area `context` owns the building. It does not know works, notices or programs: each area adds its own sections through a registry. The area `sessions` owns the memory of what arrived.

## The steps

1. **The command** `_open` in `commands/context.py` checks that a person approved the project, reads what the session has confirmed, unless `full` was given, and calls the builder.
2. **The builder** in `context/render.py` opens notes and state once and decides what the address means. Without an address it is the project, with an instance its entry, with a skill or an assignment the skill.
3. **Providers** add sections to a `Document`. A section that the session has already is dropped here, unless it was asked for.
4. **The skill**, if one was opened, is appended after the entries.
5. **Fitting** in `context/fitting.py` leaves out sections from the end until the text is within `budget`.
6. **Observers** of the opening run: a work begins, the session is noted as present in the project. If one refuses, for example because the work waits for another one, there is no answer.
7. **What is told once is used up**: each section that is really given out may have a callback, and it runs now.
8. **The token** is written with the names and digests of the given sections.
9. The wrapper delivers the text and calls `ack`.

The order of the last four is what protects the reader. A section that did not fit starts no work, uses up no message and is not in the token.

## Who adds what

A provider is a function `(kernel, session, scope) -> sections`. The scope says what is opened: the project, an instance or a skill. A provider that has nothing to say for a scope returns nothing.

| Order | Name | Registered in | Sections |
|---|---|---|---|
| 100 | `context` | `context/entry.py` | Texts of Core, description, instructions, instances; for an instance also folders, skills, extensions, rules, facts |
| 200 | `state` | `commands/state.py` | Active works and other state; the opened work |
| 290 | `git` | `commands/state.py` | That git needs a setup |
| 300 | `storage` | `commands/storage.py` | Files that need attention; what change rules did |
| 310 | `notices` | `commands/hooks.py` | Notes whose material changed |
| 320 | `programs` | `commands/programs.py` | Programs a person can start |
| 330 | `following` | `commands/following.py` | How to hear of changes here |

The order is also the order of importance, since fitting drops from the end. What the reader sees in each entry is a contract of its own: [What does an agent get when it opens the project or an instance?](../contracts/entries.md)

One provider does more than read. `storage` compares files with the maps and may carry out change rules, so it takes the project lock for a moment. The other providers only look.

## The name of a section

A section has a slot, and the name of the slot is `<address>:<provider>:<slot>`. For the project the address is empty, and `delivered` and `omitted` show the name without the colon in front: `context:core:0`. This is how the kernel recognises the same section later. For each slot it keeps the SHA-256 of the text, not the text. If the description of an instance changes, the digest differs and the section comes again; the others do not.

The project below has the instance `robotics` with one note. The script calls the kernel as a wrapper does; `python` is the interpreter of the environment FlowKit is installed in.

<!-- setup
flowkit init
mkdir -p robotics/claims && echo "# Захват" > robotics/claims/grip.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics claims/grip.md --about "Why the gripper slips"
bin="$(dirname "$(command -v flowkit)")"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$bin/flowkit")' exec '$(sed -n '1s/^#!//p' "$bin/flowkit")' \"\$@\""; } > "$bin/python"
chmod +x "$bin/python"
-->
<!-- file: opening.py -->
```python
from flowkit.kernel.api import dispatch

def opened(title, address, **options):
    answer = dispatch("open", {"address": address, **options}, session="s-1")
    print(title)
    for state in ("delivered", "omitted"):
        for name in answer[state]:
            print(f"  {state} {name}")
    return answer

entry = opened("1. instance", "robotics")
skill = opened("2. a skill, nothing confirmed", "robotics.frame")
dispatch("ack", {"token": skill["token"]}, session="s-1")
opened("3. the skill again", "robotics.frame")
opened("4. the instance again", "robotics")
# Room for the entries and one more line. A fixed number would mean something else in a folder with a longer path.
opened("5. the skill in little space", "robotics.frame", full=True, budget=len(entry["text"]) + 200)
```

<!-- run -->
```sh
python opening.py
```

<!-- output -->
```
1. instance
  delivered context:core:0
  delivered context:core:1
  delivered context:description
  delivered robotics:context:description
  delivered robotics:context:skills
2. a skill, nothing confirmed
  delivered context:core:0
  delivered context:core:1
  delivered context:description
  delivered robotics:context:description
  delivered robotics:context:skills
  delivered robotics.frame
3. the skill again
  delivered robotics.frame
4. the instance again
  delivered robotics:context:description
  delivered robotics:context:skills
5. the skill in little space
  delivered context:core:0
  delivered context:core:1
  delivered context:description
  delivered robotics:context:description
  delivered robotics:context:skills
  omitted robotics.frame
```

Five things can be read from this. Answer 2 repeats the entries although answer 1 had them, because nobody confirmed answer 1. After the confirmation, answer 3 is the skill alone. Its instructions come every time: a skill has no slot. Answer 4 leaves out the project part, which only precedes the instance, but gives the sections of the instance itself, since these were asked for. In answer 5 the skill did not fit. It is one section and is given whole or not at all, because half of its instructions would mislead, so in this answer the skill was not opened.

## What a skill consists of

The builder turns the address into a skill in `context/routing.py`, following routes that extensions and instances declare. A route may lead to a skill of another extension; at most 100 crossings are followed. Then it adds, in this order:

1. the address and description;
2. the brief, sorted by where each value came from (`context/inputs.py`);
3. both contracts as their author wrote them;
4. the instructions in layers (`context/bindings.py`): the extension, the calling skill, the rules of the instance, the assignment. Where they disagree, the later layer wins, and the text says so;
5. the skills and operations it may use, with their contracts and without their code;
6. sections of providers for a skill, such as the record of the work.

Named parts and placeholders in texts are expanded in `context/parts.py`, at most 96 levels deep and 4,096 references in one text. Beyond that the answer is an error and never a cut text. The rules for authors are in [What does an agent get when it opens a skill?](../contracts/skill-text.md)

If a layer of instructions has a text that the entry of this session gave already word for word, it is left out. For an assignment the builder does the opposite step: its executor has seen no entry, so the texts it gets are remembered as if the entry had given them.

## Who holds what

| Fact | Owner | Kept |
|---|---|---|
| The texts | extensions, `flowkit.yaml`, `instance.yaml`, maps, state | in the project and the installed extensions; read anew for each answer |
| Which section is told once | the provider, by giving it a slot | nowhere, it follows from the code |
| What a session has received | `sessions/delivery.py` | digests in the database of this machine |
| What an unconfirmed answer contained | the same | at most 256 tokens for a session, the oldest are dropped |
| The result of an operation of a change rule | `hooks/log.py` | in the same database, until an answer with it is confirmed under the same token |
| How much the environment passes on | the wrapper | as `budget` in the call |

The memory can always be thrown away. `reset` does it for one session, and a wrapper calls it when the environment has cleared or compacted the history. The texts are then given once more.

## When something goes wrong

**The answer never arrives.** There is no `ack`, so the next `open` gives the same sections. Told twice is the harmless side, and it is chosen everywhere here. A late `ack` may add a missing slot but never replaces the digest of a newer text. An unknown token changes nothing, and the answer is `acknowledged: false`; a text that cannot be a token is refused with `invalid_delivery`.

**The call is cancelled.** The kernel asks after the text is built and before the observers run. The answer is `cancelled`, no work has begun and no token exists.

**One instance is broken.** The entry of the project names it with the reason and goes on with the others. Opening the broken instance itself ends with `broken_instance`.

**Nothing fits.** If not even the line about what was left out fits, the answer is `context_overflow`. With `limit_bytes` instead of `budget` nothing is ever left out: a longer answer is refused with the section at which it became too long, and with `required_bytes` up to there. Giving both is `invalid_request`. How to choose is in [What happens when an answer of open is too large?](../contracts/answer-size.md)

**A provider fails.** An error in a provider refuses the whole answer. Providers therefore turn expected trouble into a line of text, for example "cannot be checked" with the reason.

## What is not a section

What an environment needs to know beside the texts of FlowKit belongs to the wrapper: after the project entry it adds a short paragraph about the names of the tools and, where the environment does not fill in the key, the key of this session. The paragraph has no slot, and the kernel does not count it; the wrapper subtracts its size from the budget before it asks.

`brief` uses the same builder and leaves out the rest. It has no entries, no providers, no token and no observers, so it can be called as often as wanted without a trace. A new area that wants to be seen when an agent starts registers a provider: [Which parts of the kernel can be replaced, and where are they registered?](extension-points.md)
