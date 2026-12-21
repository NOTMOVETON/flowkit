# The rule and the example disagree. Should you change the code?

`development@0.1.2` keeps documentation and code in one project but separates discussion from delivery. In `cards`, delivery requires review. In `manual`, work started with the guide, and a local procedure replaces discussion. Delivery remains available through a separate assignment. Compare the two `instance.yaml` files with the [shared rules](extension/extension.yaml).

## Run in a separate copy

You need FlowKit 0.5.0 with `core@0.3.9`. From the directory containing this README, copy the two working directories. `seed` contains archived revisions for restoring the demo history. The working Markdown has no system front matter. The example does not change any active projects.

```bash
demo="$(mktemp -d)"
cp -R cards manual "$demo/"
flowkit init "$demo/workspace"
fk() { flowkit --workspace "$demo/workspace" "$@"; }
fk install extension
fk register "$demo/cards"
fk register "$demo/manual"
fk material restore cards --archive "$PWD/seed" --map-revision 3
fk material restore manual --archive "$PWD/seed" --map-revision 1
fk session open cards --context
fk processes cards discuss
fk processes manual
```

Save the open session's key in the `SESSION` variable. In either project, you can start with documentation or code without changing settings. To hand a step to another agent, use `fk skill brief cards clarify-rule`. The agent reads `fk skill instructions cards clarify-rule`. Opening the session does not load every procedure.

## Find the discrepancy first

Request: “Clarify whether a draft card can be saved without a link to a book. After a decision, update only the contract and the example. Do not change the code.”

```bash
fk material find cards 'ссылк' --session "$SESSION"
fk material impact cards docs/card.md --session "$SESSION"
```

The search uses a Russian word stem because the demo materials are in Russian. In `docs/card.md`, contract `@2` requires a link every time a card is saved. In `examples/draft.md`, scenario `@1` shows a successful save without a link and relies on contract `@1`. The problem is that the rules for the same case disagree, not that the reference is old. Ask the owner: “Should we allow saving a draft without a link but require one to publish it?” Do not edit the files until there is a decision.

## Update two notes after confirmation

```bash
fk material open cards docs/card.md --session "$SESSION"
# If there are no external edits, edit $demo/cards/docs/card.md.
fk material save cards docs/card.md --session "$SESSION"
fk material open cards examples/draft.md --session "$SESSION"
# Update $demo/cards/examples/draft.md and prepare the example's relations.
fk material save cards examples/draft.md --metadata-file "$demo/links.yaml" --session "$SESSION"
```

Record both conditions in the contract. In the example, show that saving the draft succeeds and trying to publish it fails. In `links.yaml`, pass the example's list of relations with the exact target from the first `save`. With the original demo data unchanged before editing the contract, it looks like this:

```yaml
relations:
  - relation: core.illustrates@0.3.0
    target: {kind: note, id: 39bfb34d-07b6-4b79-a128-49fa2aacd1de, version: 3}
```

If `open` shows someone else's edit, stop, show the diff, and ask how to handle it. Normally, `save` manages the version and map. Use `material impact` to verify the relation's new target. In the `talk` work record, record the exact references and the cases you checked. This verifies the documents, not the application. Changing the code requires a separate `deliver` assignment.
