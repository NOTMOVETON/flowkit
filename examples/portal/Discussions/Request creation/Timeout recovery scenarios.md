---
id: 8d2416d5-7c8d-467d-9e9b-ea2db82e91a6
version: 1
type: core.note@0.1.1
relations:
- relation: core.based_on@0.1.1
  target:
    kind: note
    id: c88a42c5-f0fd-4c52-9ca5-062339bdaf83
    version: 1
---

# Scenarios for recovery after a timeout

Three scenarios are agreed. Show the request number when the response arrives, show that the outcome is unknown when the response is lost, and check the original command when the user returns. A resubmission must keep the original ID by default.

```mermaid
flowchart TD
 A[Submit request] --> B{Response received?}
 B -->|Yes| C[Show request number]
 B -->|No| D[Show that the outcome is unknown]
 D --> E[Check the original command]
```
