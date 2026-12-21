# Upgrade an installed package or the FlowKit CLI

## Change a project's package version

Install the exact release you need in each selected workspace. The contents of an exact release are immutable. For a bundled release, use `flowkit install --bundled PACKAGE@VERSION`.

```bash
flowkit upgrade preview --from PACKAGE@OLD --to PACKAGE@NEW --instance PROJECT
flowkit upgrade apply --from PACKAGE@OLD --to PACKAGE@NEW --instance PROJECT --expected-plan DIGEST
```

Repeat `--instance PROJECT` for each selected instance. The preview also lists dependent projects that it checks for impacts. If you have explicitly prepared a manifest, pass `--candidate PROJECT=FILE` to both commands. Review which old references will be preserved, which files will be written, and any conflicts. Keep a saved assignment on its current version if the change would disrupt its active instructions or ongoing work. Return to the upgrade once the obstacle is resolved.

Read the receipt and check the affected entry points with `session open PROJECT --context`. Rollback uses the receipt to restore the previous selection, provided the current assignments and files still allow it.

```bash
flowkit upgrade preview --rollback RECEIPT
flowkit upgrade apply --rollback RECEIPT --expected-plan DIGEST
```

If a later edit or assignment changes the plan, preview it again. A recorded result with `publication_pending` lists the paths still to be written. Resolve the file conflict and use `workspace sync` to apply the recorded intent. If the response was lost, retry with the original inputs and the same request ID.

## Verify and switch to another CLI release

Install the exact wheel in a separate environment and run the installed CLI outside the source tree. Check `--version` and run `workspace inspect` for the relevant workspace. Stop processes using the old CLI before adopting a supported workspace in an older format.

```bash
flowkit workspace inspect
flowkit workspace adopt --expected-schema DIGEST
```

`inspect` shows the schema and any pending writes to on-disk files. Before adoption, the previous compatible CLI can finish writing those files with `workspace sync`. Keep the path and SHA-256 hash of the durable backup returned by `adopt`. Older releases predate format checks; use them only with a verified copy made before adoption. Confirm that the new CLI can read a known state, a plan, and an exact material revision. Package versions in registered projects remain as declared until upgraded separately.
