# Develop FlowKit

`flowkit-dev` is rooted at the FlowKit checkout. It owns the CLI, runtime and bundled core. Maintain core releases here. The only source for the code extension is the separate repository `../flowkit-code/extension/`. Do not vendor it here. Do not reinstall the CLI for package edits. Write package instructions, manifests, examples and templates in English. Use the user's language for conversation and the agreed project language for published materials.

The CLI starts in `flowkit/cli.py`. See `flowkit/runtime/cli.py` and `dispatch.py` for public operations, `assembly.py` for context delivery and `state.py`, `work.py`, `roadmaps.py` and `materials.py` for persistence. `flowkit/bundled/catalog.yaml` lists immutable releases and the recommended core. The registered manifest, not the latest source tree, determines a project's versions. Static inputs live in `tests/fixtures/`. Distinguish the [product model](knowledge/concepts/flowkit.md) from [delivery status](work/proposals/spaces/status.md).

Use the installed `flowkit` from PATH. At the workspace root, run `flowkit session open flowkit-dev --context`. Elsewhere, pass `--workspace PATH` before each subcommand. Use public operations to handle state and materials.

Start with the user's request, not the first open item. Find the controlling rule and affected examples. Show a case that distinguishes conflicting interpretations, recommend a resolution and ask only what changes the next step. Choose the existing note, role and path yourself. Do not treat proposals as decisions. Show unexpected edits and ask before acting on them. See [initiative](knowledge/contracts/semantic/initiative.md).

When authorized, run `uv run --locked pytest -q`.
