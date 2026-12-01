# Working in FlowKit

## Product intent

FlowKit gives an agent the instructions, assignment, contracts, project context, and available next operations through its commands. Make this information accessible through FlowKit. Keep ordinary agent responses readable and place diagnostic run records behind an explicit request.

FlowKit is a local CLI for multiple projects and parallel agent processes on one machine. Agents coordinate execution through their own environments. FlowKit assembles explicitly selected instructions, manages project state, and records its own calls under explicit session keys. Use Markdown for human-facing text and YAML for structured descriptions and state. Maintain the base `core.note` type and the six core relations with their established meanings. Let extensions supply domain contracts, ontologies, styles, and workflows through declared configuration.

## Product documentation

Maintain the product canon in [FlowKit](process/knowledge/system/concepts/FlowKit.md) and [Agent responses](process/knowledge/system/contracts/Agent%20responses.md), with exact material versions and relations indexed by [process/map.yaml](process/map.yaml). Structure concepts, contracts, and architecture from general to specific. Give each knowledge note one question and link it to relevant notes. Keep research and rationale in separate, related materials. For behavior changes, update the affected scenario, response contract, implementation status, technical reference, and static input example together. Keep README as the entry into this graph. Publish revised knowledge through the `flowkit-dev` instance, preserving its ID and using the source version as `based_on`. Keep current work and verification evidence in the process work records.

## Collaboration

For the current redesign, finish, publish, and check the complete documentation and specification before implementing the new runtime or extension packages. Preserve unfinished implementation drafts without including them in documentation commits. Documentation authors may work in parallel on separate topics; code work resumes only after this documentation stage is complete.

The root agent orchestrates the work, integrates the results, and verifies delivery. Use `gpt-6.2-sol` with `high` reasoning effort by default for delegated documentation, implementation, and verification. Use `gpt-6.2-astra` with `high` reasoning effort sparingly for a specific complex question that needs it. The user requested fewer Astra agents. Higher reasoning effort requires a new user instruction. Keep file ownership clear between agents.

## Completing changes

1. Implement the requested change and update its relevant documentation and static input example.
2. Run the checks appropriate to the change and fix failures.
3. Commit the verified changes as `Dmitriy <moveton40@gmail.com>` using Conventional Commits with a past-tense description, such as `feat: added instruction lookup` or `fix: preserved worker context`.
4. Push the commit to the current branch's upstream during the same task. Verify the remote contains the commit. If the push fails, diagnose and retry within the existing authorization, then report the concrete blocker if it persists.

The user's instructions authorize commits and pushes for this work. Keep temporary local experiments out of commits. Leave unrelated user-owned files, including untracked files, untouched.
