---
id: 9bb592b6-ccdf-4337-b2be-bee281eb1f5e
version: 1
type: core.note@0.1.1
relations: []
---

# Record saved before timeout

This hand-written sample trace uses illustrative data. The service accepted `cmd-42` at 10:00:00 and saved the request at 10:00:01. The response was lost, and the client timed out at 10:00:05. A timeout can therefore occur after a successful write. The observation applies only to this sample trace.
