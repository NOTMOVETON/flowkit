# Working in FlowKit

## Product intent

FlowKit gives an agent the instructions, assignment, contracts, project context, and available next operations through its commands. Make this information accessible through FlowKit. Keep ordinary agent responses readable and place diagnostic run records behind an explicit request.

FlowKit is a local CLI for multiple projects and parallel agent processes on one machine. Agents coordinate execution through their own environments. FlowKit assembles explicitly selected instructions, manages project state, and records its own calls under explicit session keys. Use Markdown for human-facing text and YAML for structured descriptions and state. Maintain the base `core.note` type and the six core relations with their established meanings. Let extensions supply domain contracts, ontologies, styles, and workflows through declared configuration.

## Project entry

Run the installed `flowkit` from `PATH`. From the FlowKit workspace root, open the project with `flowkit session open flowkit-dev --context`. From another directory, use `flowkit --workspace <path-to-workspace> session open flowkit-dev --context` and pass `--workspace <path-to-workspace>` before subsequent subcommands.

## Product documentation

Maintain the product canon in [FlowKit](process/knowledge/concepts/flowkit.md) and [Agent responses](process/knowledge/contracts/semantic/agent-responses.md), with exact material versions and relations indexed by [process/map.yaml](process/map.yaml). Structure concepts, contracts, and architecture from general to specific. Give each knowledge note one question and link it to relevant notes. Keep research and rationale in separate, related materials. For behavior changes, update the affected scenario, response contract, implementation status, technical reference, and static input example together. Keep README as the entry into this graph. Publish revised knowledge through the `flowkit-dev` instance, preserving its ID and using the source version as `based_on`. Keep current work and verification evidence in the process work records.

## Collaboration

For the current redesign, finish, publish, and check the complete documentation and specification before implementing the new runtime or extension packages. Preserve unfinished implementation drafts without including them in documentation commits. Documentation authors may work in parallel on separate topics; code work resumes only after this documentation stage is complete.

The root agent orchestrates the work, integrates the results, and verifies delivery. Use only `gpt-6.2-sol` with `medium` or lower reasoning effort for delegated documentation, implementation, and verification. The user explicitly limited all current subagent work to this model and effort. A higher effort or a different model requires a new user instruction. Keep file ownership clear between agents.

## Completing changes

1. Implement the requested change and update its relevant documentation and static input example.
2. Run the checks appropriate to the change and fix failures.
3. Commit the verified changes as `Dmitriy <moveton40@gmail.com>` using Conventional Commits with a past-tense description, such as `feat: added instruction lookup` or `fix: preserved worker context`.
4. Push the commit to the current branch's upstream during the same task. Verify the remote contains the commit. If the push fails, diagnose and retry within the existing authorization, then report the concrete blocker if it persists.

The user's instructions authorize commits and pushes for this work. Keep temporary local experiments out of commits. Leave unrelated user-owned files, including untracked files, untouched.
