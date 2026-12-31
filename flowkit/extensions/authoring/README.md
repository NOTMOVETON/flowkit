# authoring

Make FlowKit extensions with the help of an agent.

```
flowkit install bundled:authoring
flowkit connect authoring authoring
```

Then ask the agent for what you want:

- "Make an extension out of the way we review drawings" opens `authoring.create`.
- "Port this skill folder to FlowKit" opens `authoring.port`.

The skills `manifest`, `contracts`, `operations` and `testing` are the reference for the format. New extensions are written to `extensions/<id>` of the project; `template/` is what they start from.
