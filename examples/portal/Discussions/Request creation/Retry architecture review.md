---
id: 4e7095f9-7bcd-4571-a29a-0db8aca3f48d
version: 1
type: slate.spec@0.5.1
relations:
- relation: core.based_on@0.1.1
  target:
    kind: note
    id: 6e2ae780-ea8d-4900-9a32-06c027417672
    version: 1
---

# Retry architecture review

The proposal is for the client to retain the command ID and for the service to associate it atomically with the result. Before making a decision, confirm key retention, atomicity, and how to check status. Research work `research-07` is active, and the architecture decision is still open.
