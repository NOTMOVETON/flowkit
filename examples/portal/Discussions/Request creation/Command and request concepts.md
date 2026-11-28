---
id: 6e2ae780-ea8d-4900-9a32-06c027417672
version: 1
type: core.note@0.1.1
relations:
- relation: core.based_on@0.1.1
  target:
    kind: note
    id: 8d2416d5-7c8d-467d-9e9b-ea2db82e91a6
    version: 1
---

# Commands and requests

A command is an attempt to make a change and has a stable ID. A request is a persisted business record. A timeout means no response arrived, so the request may already exist. A retry delivers the same command again. A new command is a separate operation.
