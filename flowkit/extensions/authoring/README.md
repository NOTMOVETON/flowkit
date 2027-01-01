# authoring

Make FlowKit extensions with the help of an agent.

```
flowkit install bundled:authoring
flowkit connect authoring authoring
```

Ask the agent for the result you need.

- "Make an extension out of the way we review drawings" opens `authoring.create`.
- "Port this skill folder to FlowKit" opens `authoring.port`.
- "Fix the recorded remark about the drawings extension" opens `authoring.fix`.

To fix a remark without connecting an authoring instance, install the extension and run `flowkit open ext:authoring.fix --inputs '{target: drawings}'`. To select specific remarks, pass the ids as strings, for example `remarks: ["42"]`.

The skills `manifest`, `contracts`, `operations` and `testing` are the reference for the format. `flowkit new-extension <id> --description "<what it is for>"` writes a new extension to `extensions/<id>` in the project using `template/`.
