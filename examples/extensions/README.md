# Example extensions

- [`minimal`](minimal/extension.yaml) is the smallest valid extension: a manifest and one instruction. The skill takes the brief of Core and returns the result of Core.
- [`reading-list`](reading-list/extension.yaml) is small but complete: a queue of things to read and summaries of what was read. It has a brief with a `system` field and a setting, a `frame` skill that fills the same brief, two note types with a relation and a change hint, a layout, works and a queue in the state, an operation, a [program](../../docs/scenarios/write-program.md) that shows both in the browser, and an `initialize` skill.
- [`signature`](signature/extension.yaml) signs a text with a key: the smallest operation that uses a [secret](../../docs/scenarios/use-secret-in-extension.md).

Try one in a project of your own. An example outside the project needs your approval first, and so does its code:

```
flowkit approve --path <path to reading-list>
flowkit connect <path to reading-list> reading
flowkit open reading
```

To write your own, install the extension for authors with `flowkit install bundled:authoring`.
