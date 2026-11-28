---
id: 09bbee7f-bed2-4eb0-8129-3eecc4fc2aaf
version: 1
type: core.note@0.1.1
relations: []
---

# Retry with a new ID

In this hand-written example, the client sends the same request as `cmd-43` after `cmd-42` times out. Processing them independently produces two request records. What happens when `cmd-42` is delivered again is unspecified. Deduplication, key retention, atomicity, and status lookup are unknown.
