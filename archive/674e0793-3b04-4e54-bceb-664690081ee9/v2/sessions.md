---
id: 674e0793-3b04-4e54-bceb-664690081ee9
type: core.note@0.3.9
version: 2
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: e233b9d3-48b4-4d3b-a7a2-3d374da4614a
    version: 1
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 0dafe11c-7b5e-45ab-8b77-4632de962fb2
    version: 27
- relation: core.based_on@0.3.0
  target:
    id: 674e0793-3b04-4e54-bceb-664690081ee9
    kind: note
    version: 1
---
# How does a session resume the right assignment?

A session identifies an agent's active history. An assignment identifies one execution of a skill. One session can own several assignments. A human or host launches workers, chooses models and transports messages. FlowKit records assignments and results, including the exact parent assignment for each child.

## Deliver instructions

Use the host's distinct thread identity where available. Otherwise the worker reports its explicit session key to the caller. Reusing the parent's session for a worker would mix their instructions and their assignment access. Session keys route local work and do not authenticate users against the operating system.

Opening a skill or previewing a contract creates no assignment. Direct entry adds the required [context](context.md). Delivery in one session only suppresses repeat delivery of matching automatic fragments in that session. An explicit skill request still includes the skill. A preview never satisfies an execution request.

The adapter acknowledges the opaque delivery token only after the complete response reaches its observable transport boundary. An error, interrupted write or missing acknowledgement leaves the new fragments eligible for delivery. Acknowledgements belong to the issuing project and session. A late acknowledgement cannot overwrite a newer confirmed fragment. Use `reset` when history retention is uncertain. This invalidates outstanding tokens and clears remembered fragments without deleting assignments. Use `full` for one complete delivery.

## Start and recover work

1. Call `assignments.create` with a full skill `address`, complete `inputs` and a stable `request_id`. The current session owns the request and is the default executor. To delegate, supply the worker's `child_session`. For nested work, also give the exact `parent_id` whose executor is making the request. The service validates the effective contract and assigns an ID and revision 1.
2. Pass the ID to the worker. The worker calls `open` with `assignment_id` to receive its own instructions and validated values. Delegation uses only the declared worker context plus local rules for that path. The assignment pins the selection. If the bound definition changes, FlowKit reports `assignment_changed` and leaves the saved assignment intact.
3. Call `assignments.resume` without an ID to find assignments for this session. With an ID, the executor sees that assignment and its immediate children, including saved results and open work. Pending work describes a record. The host checks whether a process is running. `assignments.get` returns the named record for its owner or executor. Unrelated sessions cannot retrieve it.
4. Call `assignments.complete` with the ID, `outputs`, `expected_revision` and a fresh `request_id`. FlowKit checks the output contract and records the result atomically. The immediate caller assesses the meaning of the evidence. Replies from two invocations of the same skill can arrive in either order. The parent decides when to use them.

## Request a correction

Every change after creation carries the assignment ID, its expected revision and a request ID. Retry a lost reply with the same request ID and the same effect. A conflicting reuse fails. A new accepted change increments the assignment revision once.

| Current status | Actor and operation | Next status |
|---|---|---|
| `open` | Executor reports an input issue with `assignments.problem` | `needs_input` |
| `needs_input` | Owner provides complete replacement `inputs` through `assignments.correct` | `open` |
| `open` or `needs_output` | Executor submits valid `outputs` through `assignments.complete` | `completed` |
| `completed` | Owner requests a substantive correction with `assignments.problem` | `needs_output` |

A `problem` contains `field`, `expected`, `actual` and `request`. Invalid input or output shapes fail validation before any transition. A problem remains attached to the same assignment. A valid submission is available for review. It does not imply human acceptance or close the parent.

## Share a source

Only a contract that explicitly declares a file or path input selects file handling. A string stays literal. A closed object with one required string `path` refers to a live, accessible project-relative file. A corresponding `file` object captures the file at assignment registration. A later source edit leaves the copy intact. `assignments.attachment` retrieves a bounded part of the selected source for the owner or executor. Neither a link nor an assignment expands filesystem access.

For example, a declared input `scope: {file: design/scope.md}` produces attachment metadata with pointer `/scope`. Pass the assignment `id`, that `pointer` and an optional zero-based `offset` and `limit` to `assignments.attachment`. Continue at `next_offset` until it is null. Each UTF-8 input can contain up to eight MiB. A read defaults to 8,192 characters and accepts a limit from 1 to 65,536. A task may carry multiple file inputs. Internal `.git` and `.flowkit` files, symbolic links and hard-linked files are excluded.

[Static session cases](../../../../examples/engine/sessions-cases.yaml) exercise two parallel replies, correction and failed delivery. [Operation receipts](operations.md) cover extension-owned state independently of assignment progress.
