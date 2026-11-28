---
type: code-process.slice@0.1.3
id: 5bee2bfe-805a-481e-b373-8c18898267ad
version: 1
relations: []
---

# Discoverable FlowKit development and readable agent context

## Slice ID and implementation roadmap item

`agent-context`: the first implementation item of FlowKit's own code-process instance.

## Observable result and scenarios

A person supplies the `flowkit-dev` instance in Codex. Through FlowKit the agent discovers the project, current work, roadmap, skills, instructions, actual assignment, contracts, and available operations. Ordinary context and command answers explain those facts in readable text. Explicit diagnostic requests expose run records and details. A connected product description and material graph explain the complete workflow and connect the real technical documentation, examples, and code.

## Boundaries, constraints, and authority

Implement and verify the agreed readable response behavior and project context in FlowKit; improve the neighboring code-process extension when the live workflow requires it. Update relevant product documentation and a static input example. Use independent implementation and verification subagents, `gpt-6.1-sol` with high reasoning and clear file ownership. Preserve existing core 0.1.4 changes, the 0.1.3 archive, user files in FlowKit Code, and untracked `tmp.md`. Use no `--actor`. Keep published package versions immutable, and preserve a snapshot before a version increase. The user authorizes verified Conventional Commits in the past tense and pushes to FlowKit's current upstream. No remote creation for FlowKit Code.

## Accepted knowledge and base code revision

The user's request and root `AGENTS.md` define the outcome and authorization. Product intent is also recorded in `process/project.md`. Base revision: `ea1084f` on `main`, initially matching `origin/main`; the starting working tree already contains the core 0.1.4 and related docs/tests changes. The current task's accepted knowledge will be published by the product mapping agent and pinned in the plan/result before final review. Do not infer acceptance from package scaffolding alone.

## Verification and success criteria

- Instance-only entry through FlowKit exposes the connected project map, active work and plans, skill catalog, and current instructions.
- Requested command behavior has reproducible checks covering assignment, contracts, next actions, and explicit diagnostic access; ordinary output is readable and omits unwanted run internals.
- Map paths resolve within the instance root; exact material versions and relation targets can be read and traversed.
- The complete FlowKit suite and relevant FlowKit Code checks pass; docs and the static input example agree with behavior.
- The result identifies the tested code revision or reproducible diff, check outcomes, limitations, and independent review. The verified FlowKit commit reaches the branch upstream.
