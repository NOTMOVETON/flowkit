# How do I add a kind of state?

Derive a class from `Kind` in `flowkit/kernel/state/api.py`, write the two methods that every kind needs, `validate` and `commit`, and put an object into the table `KINDS`. Manifests may then say `kind: <name>`, and `set`, `state`, the entries, operations and git merges work with it, because the rest of the kernel asks only the members of `Kind`.

You need this rarely. FlowKit has three kinds: works, records and one document, and a contract checks the form of records and documents. A new kind is worth it only when the rule is about a change and not about a form, such as "this number never gets smaller", or when two versions have to be merged in a special way. Look first at [Which kinds of state are there, and what can each do?](../contracts/state-parts.md)

The example is wear. Each part of a robot arm has a number of cycles, which only grows, and a limit. The entry of the instance shall list the parts whose limit is reached. A contract can say that `cycles` is a whole number; it cannot say that 900 must not follow 1,200. You work in a clone of FlowKit in `~/flowkit` and try it in the project `~/trial`.

<!-- setup
shim="$(command -v flowkit)"
repo="$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$shim")"
python="$(sed -n '1s/^#!//p' "$shim")"
mkdir -p ~/flowkit/tests ~/flowkit/docs/reference
cp -r "$repo/flowkit" "$repo/scripts" "$repo/pyproject.toml" ~/flowkit/
cp -r "$repo/tests/kernel" "$repo/tests/adapters" ~/flowkit/tests/
cp -r "$repo/docs/reference/commands" ~/flowkit/docs/reference/
find ~/flowkit -name __pycache__ -prune -exec rm -r {} +
sed -i "3s|'.*'|'$HOME/flowkit'|" "$shim"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$HOME/flowkit' exec '$python' -B \"\$@\""; } > "$(dirname "$shim")/python"
chmod +x "$(dirname "$shim")/python"
mkdir -p ~/trial && cd ~/trial
flowkit init
mkdir -p robotics/claims
printf '# Захват\n\n## Почему проскальзывает\n\nГладкая накладка.\n\n## Что проверить\n\n### Сила\n' > robotics/claims/grip.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics claims/grip.md --about "Why the gripper slips"
cd ~/flowkit
-->
## 1. Write the kind

This is `flowkit/kernel/state/meters.py`:

<!-- file: flowkit/kernel/state/meters.py -->
```python
"""Parts of the kind ``meters``: named numbers of cycles that never get smaller."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Sequence

from ..errors import KernelError
from .merge import MergeForm, larger
from .parts import Kind, Listed, Part, Update

if TYPE_CHECKING:
    from .api import StateService


class MetersKind(Kind):
    """Records with ``cycles``, a ``limit`` and a ``title``. Entries list those that reached their limit."""

    record = "meter"
    removable = True
    listed = True
    merging = MergeForm(rules={"cycles": larger})

    def validate(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        """Check all meters, as an operation returns them."""
        for name, meter in content.items():
            self._check(name, meter)
        return content

    def commit(self, state: StateService, part: Part, update: Update) -> dict[str, Any]:
        """Write one meter, or remove it when the update has no fields."""
        others = {name: meter for name, meter in state.read(part).items() if name != update.record}
        if not update.after:
            state.write(part, others)
            return {"status": "removed"}
        self._check(str(update.record), update.after)
        before = (update.before or {}).get("cycles", 0)
        if update.after["cycles"] < before:
            raise KernelError("invalid_value", f"cycles of {update.record} cannot fall from {before} to "
                              f"{update.after['cycles']}. For a new part remove the meter and create it again.",
                              field="cycles")
        state.write(part, {**others, str(update.record): update.after})
        return {"left": max(0, update.after["limit"] - update.after["cycles"])}

    def overview(self, content: dict[str, Any]) -> Sequence[Listed]:
        """List what needs attention; the entry of the project shows it too."""
        return [Listed(name, meter, active=True) for name, meter in sorted(content.items())
                if meter["cycles"] >= meter["limit"]]

    @staticmethod
    def _check(name: str, meter: Any) -> None:
        if not isinstance(meter, dict) or not {"cycles", "limit"} <= meter.keys() <= {"cycles", "limit", "title"}:
            raise KernelError("invalid_fields", f"The meter {name} needs cycles and limit and may have a title.",
                              field=name)
        if any(type(meter[key]) is not int or meter[key] < 0 for key in ("cycles", "limit")):
            raise KernelError("invalid_value", f"cycles and limit of {name} are whole numbers.", field=name)
```

`commit` gets one change that the command has already prepared: `update.before` are the fields as they were, or `None` for a new record, and `update.after` as they shall be. The project lock is held. The method checks, writes the whole part through `state.write` and returns what the answer should say besides the usual fields.

`validate` gets the whole content. It is called when an operation returns the part, and it cannot see what was there before. **So an operation may lower the number and `set` may not.** If that matters, say it in the instructions of the extension or let no operation write this part.

## 2. Name it in the table

<!-- run -->
```sh
sed -i 's/^from .parts import Kind$/from .meters import MetersKind\n&/; s/"document": DocumentKind()/&, "meters": MetersKind()/' flowkit/kernel/state/kinds.py
grep Meters flowkit/kernel/state/kinds.py
```

<!-- output -->
```
from .meters import MetersKind
    {"works": WorksKind(), "records": RecordsKind(), "document": DocumentKind(), "meters": MetersKind()})
```

## 3. Use it from an extension

An extension declares a part of this kind as of any other. This is `~/trial/wear/extension.yaml`:

<!-- file: ../trial/wear/extension.yaml -->
```yaml
format: 2
id: wear
version: 1.0.0
description: Count the cycles of parts and say when one is due
skills:
  replace: {description: Replace a worn part, instructions: {text: "Ask the owner, then remove the meter and create it again."}}
state:
  meters: {kind: meters}
```

<!-- run -->
```sh
cd ~/trial
flowkit connect ./wear robotics/arm --name arm --description "The arm at the test bench" > /dev/null
flowkit set robotics.arm meters.pads title="Gripper pads" cycles=1200 limit=1000
flowkit set robotics.arm meters.belt title="Belt of joint 2" cycles=300 limit=5000
cat robotics/arm/state/meters.yaml
flowkit open robotics.arm | grep -A4 "## Meters"
```

<!-- output -->
```
instance: robotics.arm
target: meters.pads
status: created
fields:
  title: Gripper pads
  cycles: 1200
  limit: 1000
left: 0
instance: robotics.arm
target: meters.belt
status: created
fields:
  title: Belt of joint 2
  cycles: 300
  limit: 5000
left: 4700
pads:
  title: Gripper pads
  cycles: 1200
  limit: 1000
belt:
  title: Belt of joint 2
  cycles: 300
  limit: 5000
## Meters

In the order of the queue; `state robotics.arm meters.<name>` shows one completely.

- `pads` — Gripper pads
```

The file, the commands, the memory of what a session has seen, and the section in the entry came with the class. `belt` is not in the list, since `overview` left it out.

**You are done when** the rule holds:

<!-- run: fails -->
```sh
cd ~/trial
flowkit set robotics.arm meters.pads cycles=900
```

<!-- output -->
```
error:
  code: invalid_value
  message: cycles of pads cannot fall from 1200 to 900. For a new part remove the meter and create it again.
  details:
    field: cycles
```

## 4. Decide how two versions are merged

Two people count on their own branches. In one the pads have 1,350 cycles, in the other 1,280, and git calls FlowKit to merge `meters.yaml`. Without a rule this is a conflict, as both changed one field. For a number that only grows the larger one is right, and `merging = MergeForm(rules={"cycles": larger})` says so:

<!-- run -->
```sh
cd ~/trial
for version in "base 1200" "ours 1350" "theirs 1280"; do
  set -- $version
  printf 'pads:\n  cycles: %s\n  limit: 1000\n' "$2" > "$1.yaml"
done
flowkit merge-file base.yaml ours.yaml theirs.yaml robotics/arm/state/meters.yaml > /dev/null
cat ours.yaml
```

<!-- output -->
```
pads:
  cycles: 1350
  limit: 1000
```

The same rule is used when an operation returns the part while somebody else has changed it. A rule gets the name of the field and both records, and not the common ancestor. "Add what both have added" can therefore not be written this way. `MergeForm` has more: `whole` for mappings that are one value, `depths` for content with groups, `load` and `render` for files with a form of their own.

## What a kind can say about itself

Everything has a default that fits a part with one document. Set only what differs.

| Member | Meaning | Default |
|---|---|---|
| `form` | What a manifest says about the part: `contract` is the name of the field with the contract file, `described` allows a list of additional `fields`, `include` a name such as `core.works` by which others include it, `file` the usual file name | only `kind` and `file` |
| `record` | What one record is called. Set it when the part has named records | `None`, one document |
| `nested` | A dot in a field name leads into inner mappings | `False` |
| `removable` | `set --remove` may delete a record; `commit` then gets no fields | `False` |
| `references` | Names of fields with lists of references to notes. Such a note is not forgotten without a question, and the references are corrected when it moves | none |
| `closes` | The records are works: a skill is opened for one, `move` and `reopen` take it, closed ones go to the archive | `False` |
| `merging` | The rules above | every double change is a conflict |
| `listed` | Entries list what `overview` returns | `False` |

| Method | When it is called |
|---|---|
| `load`, `dump` | Between the YAML of the file and the content. Use them for a stable order of keys |
| `record_path` | To find a record in the content, if it does not lie at the top |
| `prepare` | For each change by itself, before the old value is looked at |
| `validate`, `commit` | As above; both are required |
| `overview` | When an entry is built |

A kind that is nearly works should derive from `WorksKind` and change what differs. A part with `closes = True` needs all of their fields and rules.

## 5. Finish it

Write tests in `tests/kernel/state/`: the change that is allowed, the one that is refused, the merge, the entry. `tests/kernel/test_kernel_replacement.py` has three small kinds that show most members. Document the kind in [the contract of state parts](../contracts/state-parts.md).

## When a machine does not know the kind

A project with the extension `wear` comes to a computer with an ordinary FlowKit. The script takes the kind out of its kernel to show what happens there:

<!-- file: ../trial/without.py -->
```python
from flowkit.kernel.api import dispatch, dump

answer = dispatch("status", {}, session="s-1", setup=lambda kernel: kernel.state_kinds.pop("meters"))
print(dump({"working": [item["address"] for item in answer["instances"]], "broken": answer["broken"]}))
```

<!-- run -->
```sh
cd ~/trial
python without.py
```

<!-- output -->
```
working:
- robotics
broken:
- address: robotics.arm
  path: robotics/arm
  extension: wear
  reason:
    code: invalid_manifest
    message: 'state part meters needs a kind: works, records, document.'
```

The instance `robotics.arm` is disabled with the reason, and `robotics` works on. Nothing is lost: the file `meters.yaml` stays as it is and is used again as soon as the kind is there. But nobody can work with the instance until then. An extension with a kind of its own can therefore be used only where the same FlowKit is installed. For an extension that others shall install, keep to the three kinds and put the rule into an operation: [How do I make a method remember something between sessions?](remember-state.md)
