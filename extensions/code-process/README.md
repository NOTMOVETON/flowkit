# Project documentation and development · `code-process@0.7.3`

A single project supports both documentation and verifiable implementation changes. You can start with either kind of assignment and switch between them without reconfiguring the project or needing a complete set of project notes. Permission to edit documentation does not authorize code changes, and an implementation assignment does not authorize changes to project documentation.

## First session

Run this from the repository root with FlowKit CLI **0.8.2** on your `PATH`. `extensions/code-process` is the single source for the package; there is no sibling repository. `init` installs `core@0.3.9`; if the workspace already has this version, you can skip `init`.

```bash
flowkit --version
W=$(mktemp -d)
fk() { flowkit --workspace "$W" "$@"; }
flowkit init "$W"
fk install extensions/code-process
fk project templates code-process@0.7.3
fk project create code-process@0.7.3 development cards "$W/cards" --language English
fk register "$W/cards"
fk session open cards --context
```

When creating a project, ask once which language to use for replies and new materials. The example uses English. For your own project, choose an unused ID and a path that does not conflict with existing files. `project create` creates `AGENTS.md` (with the ID filled in), `project.md`, `implement.md`, `instance.yaml`, and empty `map.yaml`, `work/tree.yaml`, `plans/talk.yaml`, and `plans/ship.yaml` files. It does not create notes or work assignments. `register` connects the prepared project to the workspace. The template is not intended for upgrading an existing project in place.

Before registering, you can use `fk operations 'project create'`, `fk operations register`, and `fk instructions pkg:code-process@0.7.3 skills/initialize/SKILL.md#/body`. After opening the session, save the session key from the response as `SESSION` and run:

```bash
fk skill instructions cards initialize --session "$SESSION"
fk processes cards --session "$SESSION"
fk skill children cards discuss --session "$SESSION"
fk skill children cards implement --session "$SESSION"
```

## What to fill in for each template

| `development` template file | When it is needed and what to fill in |
|---|---|
| [`resources.yaml`](templates/project/resources.yaml) | At creation time, sets the paths to internal resources and defines all roles with their material template locations. Do not fill it in manually: it is included in the generated `instance.yaml`. |
| [`context.yaml`](templates/project/context.yaml) | At creation time, adds the `flowkit` skill and `implement.md` to the full `implement` instructions. Do not fill it in manually: it adds to `instance.yaml` without repeating fields from the first fragment. |
| [`AGENTS.md`](templates/project/AGENTS.md) | The agent's entry point. After registration, check the open command with the ID filled in and add any applicable local rules. |
| [`project.md`](templates/project/project.md) | The overall scope of development. As details are confirmed, record the purpose, users, sources of knowledge, source roots, working commands, and who is responsible. Keep information for different repositories separate and flag any gaps. Agents working on assignments can read this file, so do not store sensitive data in it. |
| [`implement.md`](templates/project/implement.md) | Delivery instructions for the lead agent. Record agreed standing model choices by role, whether a separate review is required by default, and any mandatory constraints. If these have not been set, keep the original instruction to ask for missing details. |

When creating a material, look up its template with `placement context PROJECT --role ROLE --type TYPE` (for example, `code-process.contract@0.7.3`). A template provides questions to answer in ordinary Markdown, not a required set of headings. Use only the roles needed for the current work.

| Role | Template | When it is needed and what to fill in |
|---|---|---|
| `concepts` | [`concept`](templates/knowledge/concept.md) | To clarify the boundaries of a concept: the definition, the closest case that does not fit, and the practical consequence. |
| `scenarios` | [`scenario`](templates/knowledge/scenario.md) | To show an observable outcome: the participant, goal, starting conditions, steps, result, and a significant failure case. |
| `contracts` | [`contract`](templates/knowledge/contract.md) | To record a verifiable promise: the conditions, responsible party, result, and failure behavior. When saving, set `attributes.level`: `semantic` for a promise to a participant, `technical` for an interface. |
| `architecture` | [`architecture`](templates/knowledge/architecture.md) | To explain how something is built: the diagram's level of detail, the request path, responsibilities, and significant failure boundaries. |
| `decisions` | [`decision`](templates/knowledge/decision.md) | To explain a choice: its status, author, scope, alternatives, rationale, and when to revisit it. |
| `tasks` | [`slice`](templates/work/slice.md) | When preparing a work slice: exact references, working copy, criteria, scope, and authority. Set both Boolean flags for review and acceptance in `attributes`. |
| `plans` | [`plan`](templates/work/plan.md) | For an agreed slice: the exact revision of the assignment, the sequence, dependencies, and verification methods. |
| `implementation-results` | [`implementation-result`](templates/work/implementation-result.md) | After execution: exact references, the verified revision or a reproducible diff, commands, results, and limitations. |
| `review-results` | [`review-result`](templates/work/review-result.md) | For an independent implementation review: the snapshot reviewed, findings by criterion, comments, and limits of the review. |

[`navigation.md`](instructions/navigation.md) shows navigation in the entry context. FlowKit fills it in using the open project's ID; there is no need to copy it.

## What the agent handles

**“Can I save a draft without an ISBN?”** The agent checks the current contract, the example, and the distinction between saving and publishing. If the answers differ, it points out the discrepancy and its consequences, and proposes a resolution. Permission to analyze does not authorize document edits. Once a change is agreed, the agent updates the existing source of the rule and the affected example without opening a coding task.

| Request | Skill to read | Where the result goes |
|---|---|---|
| Find out how the project is organized | `initialize` | Verified project instructions and open questions |
| Make a decision | `discuss` | A reasoned decision or a clear account of what remains disputed in the work record |
| Check a choice against a scenario or assign responsibilities | `discuss.scenarios`, `discuss.architecture` | An observable outcome or an account of how the parts interact |
| Update project knowledge | `document` or `discuss.document` | Concepts, scenarios, architecture, decisions, and contracts in `knowledge/` |
| Set priorities | `roadmap` | `talk` for open questions and a separate `ship` plan for deliveries |
| Deliver a change | `implement`; for a separate assignment, `prepare`, `execute`, or `review` | The assignment, plan, implementation result, and review result if needed, in separate `work/` directories. Acceptance applies to the revision that was checked. |

The available direct steps depend on the open occurrence: check with `skill children PROJECT PATH`, not the table. To hand off a step, read `skill view PROJECT PATH contract` or, if there is no separate contract, `skill brief PROJECT PATH`.

## Making a change

In the `cards` project session, save the key as `SESSION`. The example below creates a **new**, agreed contract in an empty copy of the template. For an existing file, first compare the text and the references it is based on. If an unregistered edit appears, stop, show the user the difference, and ask how to handle it.

```bash
fk placement context cards --role contracts --type code-process.contract@0.7.3 --session "$SESSION"
fk material open cards knowledge/contracts/publication.md --session "$SESSION"
mkdir -p "$W/cards/knowledge/contracts"
printf '# When is an ISBN required?\n\nYou can save a draft without an ISBN. Publishing without one is rejected.\n' > "$W/cards/knowledge/contracts/publication.md"
printf 'attributes: {level: semantic}\n' > "$W/contract.yaml"
fk material save cards knowledge/contracts/publication.md --metadata-file "$W/contract.yaml" --session "$SESSION"
```

`level: semantic` is a promise to a participant; `technical` is an interface contract. When editing text without changing its attributes, you do not need to pass them again. FlowKit manages IDs and versions. Templates provide questions for the text, not metadata headers. If you supply a `relations` list, it replaces the entire list. [How a note is selected](instructions/writing.md).

## When asked to change the implementation

For example, say: “Implement draft saving according to the agreed contract. No separate review this time.” The agent leading `implement` checks the basis, scope, working copy, and authority for the assignment. If no subagent models have been selected, the lead asks for them along with any other missing inputs **before the first launch**. It does not look for a reviewer or wait for a review. Once everything is known, it starts without asking for confirmation again.

### What to set once

In your copy of [implement.md](templates/project/implement.md), replace the original text with something like this:

> Use Sol 6.2 medium by default for preparation and execution. Use a separate reviewer on Sol 6.2 low unless otherwise specified. Mandatory constraint: work only with synthetic cards.

`occurrences.implement.instructions` adds this file only to the lead agent's full instructions. Check with `flowkit skill instructions cards implement`. The lead passes only the applicable conditions to each child assignment. “Use Sol 6.2 low for execution today, with no review” does not change preparation, constraints, or the settings for the next job. When work resumes, use the choice saved in the current work record.

A saved assignment requires `basis`, `scope`, and `authority`. For one-off parameters, use the optional `assignment.inputs.run.data`: see the [example with models by role](contracts/implement.md). In the CLI, run `flowkit skill view cards implement contract`. For a specific step, use `implement.prepare`, `implement.execute`, or `implement.review`, or use `implement.discuss` to clarify the work without changing code.

### Which checks are required

The `attributes` of a `code-process.slice@0.7.3` assignment have two required Boolean fields. Strings and `null` are not valid. The table applies both to full delivery through `implement` and to individual assignments.

| `independent_review` | `review_required` | What else is needed after self-checks |
|---|---|---|
| `false` | `false` | Nothing, if the profile and local rules allow it |
| `true` | `false` | An assessment by another agent |
| `false` | `true` | A human decision on this exact revision |
| `true` | `true` | Both an independent assessment and a human decision |

**By default, the profile requires human acceptance.** If the project owner allows different conditions for different assignments, you can set `settings: {deliver: {review_required: false}}` in `instance.yaml` before registration. To require an independent assessment, record a local rule and set `independent_review: true`. If there is a conflict with the profile or assignment, revise the assignment rather than weakening the rule. The CLI checks the fields, but does not establish people's authority or prove that a review was independent.

For `implement.prepare`, add `checkout`; for `implement.execute`, also add `task` and `plan`; for `implement.review`, add `implementation-result` as well. Standalone `execute` and `review` follow their own contracts. Pass documents as exact material references, for example `task: {material: {instance: cards, ref: ID@VERSION}}`. An agent gets only its own assignment through `work instructions`; creating a work record does not launch an agent. When a defect leads to a new revision of the implementation result, repeat any applicable checks and obtain any required acceptance again. Do not report work as complete while waiting for a decision.

For the current summary, use `flowkit work overview cards`; for details, use `work show` or `roadmap show`. Do not read the internal YAML files. A `work` link connects a plan item to a work record; changing the work status does not require making the same edit in the plan. For format help, use `fk operations 'work create'`.
