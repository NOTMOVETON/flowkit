---
name: flowkit
description: Use for a FlowKit project when opening its instructions, following a registered assignment, consulting its notes or using an extension operation.
---

Work in the requested project only. Use the context already delivered by the startup hook. If context is missing, call `flowkit_open` with the absolute path of the activated project in `project`. If that project is inactive, explain how its owner can activate it with `flowkit-codex activate PROJECT`. Keep activation and code trust under the owner's control.

For an assigned task, provide `assignment_id` to `flowkit_open`. To establish which session should receive an assignment, obtain its ID with `flowkit_identity`. Never reuse a parent's session ID for a child.

Use the supplied catalog to open the relevant skill. When the retained context is uncertain, request a full open. Treat an operation's confirmed receipt as the record of success. Keep the same request ID when retrying an identical operation after a lost response.
