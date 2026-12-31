# What happens when an operation is repeated or others change the state meanwhile?

A request with the same `--request-id` and the same content runs once: a repetition gives the first answer with `replayed: true`. While an operation runs, nothing is locked, and other sessions go on working. When it ends, FlowKit merges its new state with what changed in the meantime, field by field; if both changed the same field, nothing is stored and the call ends with `state_changed`, after which it can simply be repeated.

What an operation receives and returns is in [What does an operation receive, and what may it return?](operation-call.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p lab/contracts lab/operations
echo "Подбери поправку операцией fit." > lab/measure.md
cat > lab/extension.yaml <<'Y'
format: 2
id: lab
version: 1.0.0
description: Измерения на стенде
skills:
  measure: {description: Подобрать поправку датчика, instructions: measure.md, operations: [fit]}
state:
  stand: {kind: document, schema: contracts/stand.yaml}
operations:
  fit:
    description: Подобрать поправку датчика
    inputs: contracts/sensor.yaml
    outputs: contracts/fit.yaml
    handler: operations/fit.py
    timeout: 90
Y
echo 'properties: {sensor: {type: string}}' > lab/contracts/sensor.yaml
echo 'properties: {offset: {type: number}, runs: {type: number}, owner: {type: string}}' > lab/contracts/stand.yaml
printf 'required: [offset]\nproperties: {offset: {type: number}}\n' > lab/contracts/fit.yaml
cat > lab/operations/fit.py <<'P'
import json, pathlib, sys, time
request = json.load(sys.stdin)
stand, folder = request["state"]["stand"], pathlib.Path(request["system"]["folder"])
pause, file = folder / "pause", folder / "state" / "stand.yaml"
if pause.exists():
    before = file.read_text()
    pause.unlink()
    end = time.monotonic() + 80
    while file.read_text() == before and time.monotonic() < end:
        time.sleep(0.05)
stand["offset"] = 0.4
stand["runs"] = stand.get("runs", 0) + 1
json.dump({"result": {"offset": 0.4}, "state": {"stand": stand}}, sys.stdout)
P
flowkit connect ./lab robotics/lab
flowkit approve --path ./lab
-->

## The same request twice

The operation `fit` of this example computes a correction for a sensor and counts its runs in the state. The caller sends the same request twice, as an agent does when it does not know whether the first answer got lost:

<!-- run -->
```sh
flowkit call robotics.lab fit '{sensor: left}' --request-id fit-left
flowkit call robotics.lab fit '{sensor: left}' --request-id fit-left
flowkit state robotics.lab stand
```

<!-- output -->
```
offset: 0.4
saved:
- stand
offset: 0.4
saved:
- stand
replayed: true
instance: robotics.lab
state:
  stand:
    offset: 0.4
    runs: 1
```

`runs` is 1. The second call did not start the operation; it returned the stored answer and added `replayed: true`.

**The key.** `--request-id` is chosen by the caller: 1 to 256 printable characters that are not only spaces, otherwise `invalid_request_id` or `schema_validation`. Take a new key for each thing you want done, and the same key only to get a lost answer. Keys belong to the [session](session-keys.md): two sessions may use the same one without disturbing each other. For the same reason a new session cannot fetch the answer of an old one. Keys of operations and keys of [assignments](assignments.md) are separate too.

**The same request** means the same address, operation, inputs and `--from`, and the same version of the extension, for an installed one with the same content. The order of the inputs does not matter. The same key with anything else changed is refused, because the caller would get an answer to another question:

<!-- run: fails -->
```sh
flowkit call robotics.lab fit '{sensor: right}' --request-id fit-left
```

<!-- output -->
```
error:
  code: request_id_conflict
  message: This request_id already belongs to a different request.
  details:
    request_id: fit-left
```

The case where this stops: an edit of an extension in [working mode](../concepts/working-mode.md) is not noticed, because such a folder has no fixed content. As long as the `version` in its manifest is the same, a key that was used before the edit gives the answer of the old code, with `replayed: true`. Take a new key for each trial.

**What the stored answer is.** It is the answer from then. A replay does not compare it with the state of today and does not look for the secrets of the operation. It does check again that the instance is there, that the project and the code of the extension are approved, and that the caller may see the extension.

**What leaves no receipt.** A call that ended with an error is not remembered, whatever the reason was. The same key may be used again and runs the operation anew. The receipt is written together with the state: an answer that said `saved` can be repeated, and a state without its receipt can only come from the computer stopping in that very moment.

Two calls with the same key at the same time do not both run. The second waits until the first has ended and gets its answer; if the first failed, the second runs.

Receipts lie in `.flowkit/store.sqlite3` of the project and do not expire. Whoever deletes that folder deletes them.

## Others change the state while it runs

FlowKit holds the lock of the project only while it reads the state for the operation and while it stores the result. A model that computes for a minute therefore blocks nobody. In the next example the call goes to the background, and another field is changed before it ends:

<!-- setup
touch robotics/lab/pause
-->

<!-- run -->
```sh
flowkit call robotics.lab fit --request-id second > answer.txt &
while [ -e robotics/lab/pause ]; do sleep 0.1; done   # the operation takes this file away when it begins
flowkit set robotics.lab stand owner="Аня"
wait $! && cat answer.txt
flowkit state robotics.lab stand
```

<!-- output -->
```
...
offset: 0.4
saved:
- stand
instance: robotics.lab
state:
  stand:
    offset: 0.4
    runs: 2
    owner: Аня
```

Both changes are there. The operation returned the whole document without `owner`, and still did not delete it: FlowKit compares three versions of each part, **what the operation was given**, **what is stored now** and **what the operation returned**. A field that only one side changed takes that change. The rules for lists, records and nested mappings are those of the merge of two git branches ([How does FlowKit merge maps and state of two branches?](merging.md)). The merged content is checked against the contracts once more before it is stored.

When both sides changed the same field to different values, there is no right answer without a decision:

<!-- setup
touch robotics/lab/pause
-->

<!-- run: fails -->
```sh
flowkit call robotics.lab fit --request-id third > answer.txt 2>&1 &
while [ -e robotics/lab/pause ]; do sleep 0.1; done
flowkit set robotics.lab stand runs=10 > /dev/null
wait $! || { cat answer.txt; false; }
```

<!-- output -->
```
error:
  code: state_changed
  message: Others changed stand.runs while the operation ran. The state is as they left it; repeat the call.
  details:
    instance: robotics.lab
    conflicts:
    - part: stand
      field: runs
      base: 2
      ours: 10
      theirs: 3
```

In `conflicts`, `base` is the value that the operation was given, `ours` the one that is stored now, and `theirs` the one that the operation returned. `field` is a path in the part.

After `state_changed`:

- **no** part of the answer is stored, not even fields without a conflict, and the result is lost;
- the state is as the others left it;
- there is no receipt, so repeat the call with the same key; the operation then works with the new state;
- files that the operation wrote, and anything else it did outside the state, stay done.

<!-- run -->
```sh
flowkit call robotics.lab fit --request-id third
flowkit state robotics.lab stand
```

<!-- output -->
```
offset: 0.4
saved:
- stand
instance: robotics.lab
state:
  stand:
    offset: 0.4
    runs: 11
    owner: Аня
```

The same code comes without `conflicts`, only with `instance`, when the instance itself is no longer the one the operation started for: it was disconnected, connected again, or its extension has another version now or, if it is installed, other content.

An operation that is called often should change few fields and return only the parts it changes. A counter that every run raises, like `runs` here, is a conflict as soon as two runs overlap.

**What the session has seen.** The fields that the operation changed count as seen by the session that called it, so it may replace them with [`set`](set-state.md) without `field_changed`. Other fields of the same part do not.

## Operations that a change rule starts

An operation can also be started because a note changed ([Which change rule applies to a file](change-rules.md)). There is no caller with a key then, and FlowKit uses the text of the note instead: for one text the operation runs once.

- The state is given, merged and stored exactly as above.
- An error does not make the registration of the note fail. It stands under `problem` in the effect that is reported with the change.
- When the change is found by a check, these errors are tried again with the next check, because they go away without a change of the note: `code_not_approved`, `unknown_operation`, `state_changed`, `secret_missing`, `secret_not_granted`, `invalid_secret`.
- Every other error is remembered for this text. The checks do not repeat it; editing the note again, or registering it, does.
- A check does not wait for an operation that another session has started for the same edit; it goes on without it.

## Operations that move the state to a new version

`migrate` of a new version is different, because nobody may change the state while it moves. It runs during `flowkit upgrade`, which holds the lock of the project all the time. Other commands that need the lock wait for it. All migrations of all instances run and are checked before the first file is written, so there is nothing to merge, and an error changes nothing. The rest is in [What does flowkit upgrade guarantee?](upgrading-extensions.md).

## What FlowKit does not guarantee

- **Not exactly once for effects outside.** If an operation sends a message and then fails, or the computer stops before the answer is stored, the next call with the same key sends it again. Give the other service a key of the request too, if it takes one.
- **No order.** Two operations that run at the same time store their results in the order in which they end.
- **No reservation.** That a field was free of conflicts says only that nobody changed it in this time, not that the result still makes sense beside the other changes.
