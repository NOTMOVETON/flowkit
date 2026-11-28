# FlowKit development

## Product and repository

FlowKit gives an agent the instructions, assignment, contracts, project context, state, and available next operations through its commands. A person working in Codex supplies an instance; the agent discovers its project and current work through FlowKit. Ordinary answers must be readable. Run records and diagnostic details are available on explicit request.

This instance is `flowkit-dev`. Its root is the FlowKit repository containing `instance.yaml`; management records are in `process/`. Use the current repository as the workspace. A portable invocation from the repository is `.venv/bin/python -m flowkit`; put `--workspace PATH` before the command when outside it. Product entry points are `flowkit/cli.py` and `flowkit/engine.py`. The adjacent `../flowkit-code/extension/` supplies code-process. Discover accepted knowledge and technical references through `process/map.yaml`; current work is in `process/state.yaml` and the two roadmaps.

## Development and checks

Read `AGENTS.md` supplied in the instance context. Use subagents for independent implementation and verification with `gpt-6.1-sol`, high reasoning, and explicit file ownership. Parallel agents share a checkout; coordinate mutations and preserve unrelated work.

The existing `.venv` contains project dependencies and pytest. Commands:

- `.venv/bin/python -m flowkit --help` checks the local command entry point.
- `.venv/bin/python -m pytest -q` runs the FlowKit suite.
- `.venv/bin/python -m pytest -q tests/test_instance_create.py tests/test_state_files.py tests/test_roadmap_context.py` checks instance creation and project work routing.
- `.venv/bin/python -m pytest -q ../flowkit-code/tests` checks the adjacent extension against this FlowKit source.

The initial local checkout was `ea1084f` on `main`, matching `origin/main`. Existing uncommitted changes updated the bundled core to 0.1.4 with its 0.1.3 archive and affected documentation/tests. Preserve this work and untracked `tmp.md`. FlowKit Code initially has no commits or configured remote; its existing untracked files are user work.

## Authority and accepted constraints

The user defines product intent and substantive scope. Their instructions authorize reversible implementation choices, local process setup, relevant extension improvements, verification, and a verified commit and push to FlowKit's current upstream. Use Conventional Commits with a past-tense description. Verify that the remote contains the pushed commit. Do not create a remote for FlowKit Code. Do not commit unrelated temporary experiments or `tmp.md`.

Do not pass `--actor`. Keep configured extension versions immutable: preserve a published core snapshot before changing its canonical content under a newer version. Do not replace a running workspace to refresh its installed instructions.

Use `code-discuss` for discussion and `code-prepare` for implementation. Publish knowledge and work artifacts through placement; read active and roadmap roles and save related changes in one digest-checked state write. Pin exact material versions and the tested code baseline. The accepted slice basis survives later discussion changes until a revision is authorized.

## Current work and evidence

The current improvement establishes this live development instance, completes a connected description of the product and its scenarios, specifies readable command answers, implements that behavior, updates relevant docs and a static input example, and verifies the result. The instance itself is an executable example of discovery from an instance alone. Source and accepted knowledge remain authoritative for their stated scope; record discrepancies and unresolved questions in the active work.

Onboarding evidence: `.venv/bin/python -m flowkit --help`, instance creation in an isolated temporary workspace, registration at repository root with layout overrides, and `context flowkit-dev --skill code-onboard` succeeded. The latter returns project rules, state, map, roadmaps, selected skill instructions, and material definitions. Scenario-specific check outcomes belong in the slice result.
