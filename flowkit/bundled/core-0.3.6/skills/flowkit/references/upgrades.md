# Change an installed package or the FlowKit binary

## Change the selected package

Install the target exact release in each intended workspace. An exact release supplies immutable bytes. For a built-in release use `flowkit install --bundled PACKAGE@VERSION`.

```bash
flowkit upgrade preview --from PACKAGE@OLD --to PACKAGE@NEW --instance PROJECT
flowkit upgrade apply --from PACKAGE@OLD --to PACKAGE@NEW --instance PROJECT --expected-plan DIGEST
```

Repeat `--instance PROJECT` for each selected instance. The preview also lists dependent projects that it checks for effects. Use `--candidate PROJECT=FILE` with both commands for an explicitly prepared manifest. Read the preserved old references, planned files and conflicts. Keep a saved assignment on its current selection when the proposed change would break its effective instructions or workflow. Revisit the upgrade after the blocker changes.

Read the receipt and verify the affected entries with `session open PROJECT --context`. The rollback commands use the receipt to recover the previous selection if current assignments and files still permit it.

```bash
flowkit upgrade preview --rollback RECEIPT
flowkit upgrade apply --rollback RECEIPT --expected-plan DIGEST
```

If a later edit or assignment changes the plan, inspect it again. A committed result with `publication_pending` carries the pending paths. Resolve the file conflict and use `workspace sync` to apply the saved intent. A lost response can be replayed with the original inputs and request ID.

## Verify and select another CLI binary

Install the exact wheel in a separate environment and invoke that binary from outside the source checkout. Check `--version` and `workspace inspect` on the intended workspace. Stop processes using an older binary before adapting a supported legacy workspace.

```bash
flowkit workspace inspect
flowkit workspace adopt --expected-schema DIGEST
```

Inspect reports the schema and pending projections. The previous compatible CLI can finish pending file projections with `workspace sync` before adoption. Keep the durable backup path and SHA-256 printed by adoption. Older binaries were released before the format gate and should only be used with a verified pre-adoption backup. Check that the selected new binary reads a known state, plan and exact material. Package versions in the registered projects remain as declared until a separate upgrade is applied.
