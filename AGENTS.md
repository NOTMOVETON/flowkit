# Working in FlowKit

## Product intent

FlowKit gives an agent the instructions, assignment, contracts, project context, and available next operations through its commands. Make this information accessible through FlowKit. Keep ordinary agent responses readable and place diagnostic run records behind an explicit request.

## Product documentation

Maintain the product canon in [FlowKit](process/knowledge/system/concepts/FlowKit.md) and [Agent responses](process/knowledge/system/contracts/Agent%20responses.md), with exact material versions and relations indexed by [process/map.yaml](process/map.yaml). For behavior changes, update the affected scenario, response contract, implementation status, technical reference, and static input example together. Keep README as the entry into this graph; publish revised knowledge through the `flowkit-dev` instance, preserving its ID and `based_on` version. Keep current work and verification evidence in the process work records.

## Collaboration

Use subagents for independent implementation and verification tasks. Use `gpt-6.1-sol` with `high` reasoning effort. Keep file ownership clear between agents.

## Completing changes

1. Implement the requested change and update its relevant documentation and static input example.
2. Run the checks appropriate to the change and fix failures.
3. Commit the verified changes using Conventional Commits with a past-tense description, such as `feat: added instruction lookup` or `fix: preserved worker context`.
4. Push the commit to the current branch's upstream during the same task. Verify the remote contains the commit. If the push fails, diagnose and retry within the existing authorization, then report the concrete blocker if it persists.

The user's instructions authorize commits and pushes for this work. Keep temporary local experiments out of commits.
