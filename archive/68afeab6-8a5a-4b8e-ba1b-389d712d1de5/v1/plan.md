---
type: core.note@0.1.4
id: 68afeab6-8a5a-4b8e-ba1b-389d712d1de5
version: 1
relations: []
---

# Plan for agent-context

## Pinned materials and base revision

Slice: read the exact task reference from `process/roadmaps/implementation.yaml`. Baseline: `ea1084f` plus the preserved starting core 0.1.4 diff. Authority and repository conventions: `AGENTS.md` and `process/project.md`. Product knowledge references will be added after their publication and reviewed before acceptance.

## Approach and implementation steps

1. Establish the live instance at repository root and route process state, roadmaps, knowledge, and work artifacts through `process/`.
2. Publish a connected product description, semantic contract, scenarios, and architecture with a full map of the existing documentation, examples, and source. Keep exact material references.
3. Implement agreed readable command behavior and discovery guidance, update relevant docs and the static input example, and preserve immutable core versions.
4. Verify independently against the stated user scenarios and code-process workflow, fix failures, and publish a result and acceptance evidence.
5. Commit verified FlowKit changes and push to its current upstream; verify the remote contains the commit. Report any concrete external blocker.

## Commands and expected check outcomes

Run `.venv/bin/python -m pytest -q` and the relevant adjacent extension tests. Exercise `context`, `resume`, state and roadmap lookup, material reads and graph traversal on this real instance. Expect the ordinary answer contract to be readable, diagnostic mode to expose requested details, and every mapped path and exact relation target to resolve.

## Risks and readiness criteria

Parallel agents share the checkout; file ownership and exact diff review protect existing user work. Core package installations are immutable, so release changed instructions under a new version while retaining the previous snapshot. FlowKit Code has no remote; do not create one. Preparation is ready for execution under the user's accepted outcome; substantive scope changes require a decision and revision of this slice. Final review waits for exact product material references, a tested diff, and independent evidence.
