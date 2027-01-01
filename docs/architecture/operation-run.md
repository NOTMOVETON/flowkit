# How does an operation run without holding up the project?

The project lock is held twice for a moment: before the operation, while its state is read, and after it, while its result is written. In between, the code of the extension runs in a process of its own and knows nothing of the lock. It gets a copy of the state on its input and prints a proposal. The kernel then compares three versions, the state that was given, the state as it is now and the proposal, and joins them field by field. If two sides changed the same field, nothing of the proposal is written.

So a calculation of ten minutes stops nobody from working in the same instance, and an operation can never overwrite a change that it has not seen.

## The path of one call

`flowkit call arm count --request-id count-1` goes through `flowkit/kernel/operations/`:

| Step | Where | Lock |
|---|---|---|
| 1. Wait for another call with the same request | `call_operation` in `call.py` | one lock for the request |
| 2. Read the project and the state, find the operation, check that a person approved its code | the same | + project lock |
| 3. Look for a receipt of this request | `sessions/receipts.py` | request only |
| 4. Check the inputs, add system fields and settings, collect secrets | `propose` | request only |
| 5. Run the code | `run_handler` in `handler.py` | request only |
| 6. Check the result against the contract and the proposed state against its schema | `propose`, `run_in_instance` | request only |
| 7. Read the project again. The instance must be the same one, with the same extension | `current_instance` | + project lock |
| 8. Join the three versions, write the parts that changed, keep the receipt | `save_parts`, `_finish` | + project lock |
| 9. Note that this session has seen what it changed | `state.memory` | none |

All that the code of the extension does lies in step 5. Everything before is a check that the call may run, and everything after is a check of what came back. The code itself has no way to write state: it answers with the new content of a part, and the kernel writes it.

## Two changes at the same time

The example shows it. The extension `tally` has one document `summary` with two fields and an operation that counts the notes of its folder. The operation is slow: it sleeps for three seconds. While it works there is a file `running` in the folder, only so that the example can see when it has begun. These are its manifest, `tally/extension.yaml`, and the code of the operation, `tally/count.py`; the three contracts beside them only name the fields.

<!-- file: tally/extension.yaml -->
```yaml
format: 2
id: tally
version: 1.0.0
description: Count the notes of a folder
state:
  summary: {kind: document, schema: contracts/summary.yaml}
operations:
  count: {description: Count the notes, handler: count.py, inputs: contracts/none.yaml, outputs: contracts/counted.yaml}
skills:
  report: {description: Report how many notes there are, instructions: report.md, operations: [count]}
```

<!-- file: tally/count.py -->
```python
import json, pathlib, sys, time

request = json.load(sys.stdin)
folder = pathlib.Path(request["system"]["folder"])
(folder / "running").touch()
time.sleep(3)
(folder / "running").unlink()
total = len(list(folder.glob("claims/*.md")))
json.dump({"result": {"total": total}, "state": {"summary": {**request["state"]["summary"], "total": total}}}, sys.stdout)
```

<!-- setup
mkdir -p tally/contracts robotics/arm/claims
printf 'properties:\n  total: {type: integer}\n  remark: {type: string}\n' > tally/contracts/summary.yaml
printf 'properties: {}\n' > tally/contracts/none.yaml
printf 'required: [total]\nproperties:\n  total: {type: integer}\n' > tally/contracts/counted.yaml
echo "Run the operation count and tell the person the number." > tally/report.md
echo "# Захват" > robotics/arm/claims/grip.md
flowkit init
flowkit approve --path ./tally
flowkit connect ./tally robotics/arm --name arm
-->
The extension is connected to the folder `robotics/arm` with the address `arm`, and a person has approved its code. While the operation runs in the background, somebody else writes the remark:

<!-- run -->
```sh
flowkit call arm count --request-id count-1 > counted.txt &
until [ -e robotics/arm/running ]; do sleep 0.1; done
flowkit set arm summary remark="Ask the owner about the pads" --session other > /dev/null
echo "the remark was written, and the operation still runs: $(jobs -r | wc -l)"
wait
cat counted.txt
flowkit state arm summary
```

<!-- output -->
```
the remark was written, and the operation still runs: 1
total: 1
saved:
- summary
instance: arm
state:
  summary:
    remark: Ask the owner about the pads
    total: 1
```

`count` was given a state without a remark, and its answer has none. Written as it stands, the answer would have deleted the remark. The kernel saw that the remark was not there when the operation began, is there now, and was not touched by the operation, so it kept it. The rules for this are in [What happens when an operation is repeated or others change the state meanwhile?](../contracts/operation-conflicts.md)

Now both sides change the same field:

<!-- run: fails -->
```sh
echo "# Датчик" > robotics/arm/claims/sensor.md
flowkit call arm count --request-id count-2 > counted.txt 2>&1 &
until [ -e robotics/arm/running ]; do sleep 0.1; done
flowkit state arm summary --session other > /dev/null
flowkit set arm summary total=99 --session other > /dev/null
wait $! || { cat counted.txt; exit 1; }
```

<!-- output -->
```
error:
  code: state_changed
  message: Others changed summary.total while the operation ran. The state is as they left it; repeat the call.
  details:
    instance: arm
    conflicts:
    - part: summary
      field: total
      base: 1
      ours: 99
      theirs: 2
```

The value 99 stays, and the call says which field stood in the way. A failed call leaves no receipt, so the same request may simply be repeated. A successful one leaves a receipt, and repeating it gives the first answer without running the code:

<!-- run -->
```sh
flowkit call arm count --request-id count-2
flowkit call arm count --request-id count-2
```

<!-- output -->
```
total: 2
saved:
- summary
total: 2
saved:
- summary
replayed: true
```

## The process

`run_handler` starts the Python of FlowKit with the file of the operation. The process begins in the folder of the extension. Its environment is empty except for the secrets a person has allowed, so a variable that happens to be set in the session of the agent does not reach it. It can import what lies beside its file and in the folder of the extension. The request comes as one JSON object on the input, the answer goes as one JSON object to the output. Each of the two outputs may have 1 MiB. When the operation ends, when the time from the manifest is over and when an output is too large, the whole process group is killed, children included. Its first process is reaped only after that, so the number of the group cannot belong to anybody else by then. On macOS with a Python before 3.13 the order is reversed after a normal end, because the means to wait without reaping is missing there.

What stands in the request and the answer is in [What does an operation receive, and what may it return?](../contracts/operation-call.md)

**This is not a sandbox.** The separate process keeps mistakes apart: a crash, an endless loop or a flood of output ends the call and nothing else. It does not keep a hostile program from anything. The code runs with the rights of the user, it can read and write any file they can, and it can use the network. The barrier against that stands before step 2: no code runs until a person has approved it: exactly this content of an installed version, or a folder of the person's own whatever it contains later.

## Who holds what

| Fact | Owner |
|---|---|
| Whether the code may run | the approval outside the project, checked at every call |
| The state | the kernel; the process has a copy |
| Files that the operation writes into the project | the operation. The kernel learns of them only from the list `files` in the answer |
| That a request was answered | the receipt in the database of this machine |

The receipt is written in the same transaction of the database in which the parts are saved. Which of two calls with one request runs first is decided by the lock of the request: the second waits and then finds the receipt.

## Where only a part is done

| What happens | State | Files | Receipt |
|---|---|---|---|
| The code fails, is too slow or answers wrongly | unchanged | what it had written stays | none |
| Another session changed the same field | unchanged | the same | none |
| The instance was disconnected or got another version of the extension meanwhile | unchanged; `state_changed` | the same | none |
| FlowKit is killed between writing the state and storing the receipt | written | the same | none: a repeated request runs the code again |

The kernel can take back state, because it writes it itself and last. It cannot take back what the code did to files or to a service in the network. An operation that has such effects should be written so that running it twice does no harm.

## Three relatives

**The operation of a change rule** goes through the same functions, `run_in_instance` and `save_parts`. Instead of a request it has the text of the edited file as its identity: one text, one run. If another session is already running it for the same edit, a check does not wait for it. After `state_changed` the next check tries again.

**A call with `ext:<extension>`** has no instance and therefore no state. The result is returned and a receipt written; if the answer has state, it is refused with `invalid_proposal`.

**`migrate`** is the exception to the title. While a project moves to another version of an extension, the state of all its instances is converted, and nobody may write to it in between. The project lock is held during the whole upgrade: [What does flowkit upgrade guarantee?](../contracts/upgrading-extensions.md)

A program is something else. It is started by a person, may run for days and never answers a call. It holds no project lock, and to change anything it calls `flowkit` commands like everybody else: [What does flowkit run guarantee to a program and to its user?](../contracts/programs.md) The decision behind the short locks is recorded in [the decision that operations do not lock](../decisions/operations-do-not-lock.md).
