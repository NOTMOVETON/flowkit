# FlowKit

FlowKit assembles instructions for agents working from a project root. Install an extension once, then use it in multiple projects or spaces with separate settings and progress. Agents can inspect a contract, open a method, delegate work, update state through approved extension code and find evidence in linked notes.

## Engine and Codex integration

FlowKit 0.10 adds a local project engine for `flowkit.yaml`, a Codex plugin and a minimal English `core@1.0.0`. Use Python 3.10+ and [uv](https://docs.astral.sh/uv/getting-started/installation/) on a POSIX machine. Try a temporary project from this checkout.

```bash
project="$(mktemp -d)"
uv run --locked flowkit-engine --root "$project" init
uv run --locked flowkit-engine --root "$project" --session guide open
uv run --locked flowkit-engine --root "$project" --session guide open core.create-extension
```

For Codex, run the following in the same shell with `codex` on your path. Installation changes the selected Codex profile. Activate only the project roots you trust.

```bash
./scripts/install-codex.sh
uv run --locked flowkit-codex activate "$project"
```

Restart Codex in the project directory and review the FlowKit hooks with `/hooks`. Open a fresh session to receive the entry. The plugin serves the agent's requests directly over local MCP. Extension code requires a separate owner approval. To turn off access to this project, run `uv run --locked flowkit-codex deactivate "$project"` from the checkout.

| Goal | Start here |
|---|---|
| Work from one root | [First project and notes](process/knowledge/packages/engine/using.md), [how context is assembled](process/knowledge/packages/engine/context.md) |
| Use a plugin or another client | [Codex setup and recovery](process/knowledge/packages/engine/adapter.md), [public requests](process/knowledge/packages/engine/api.md) |
| Develop an extension | [Build a first skill](process/knowledge/packages/engine/authoring.md), [install and switch versions](process/knowledge/packages/engine/packages.md), [run an example Python operation](examples/engine/README.md) |
| Check the design and coverage | [Engine specification](process/knowledge/packages/engine/index.md), [acceptance scenarios](process/knowledge/packages/engine/scenarios.md), [verification record](process/work/proposals/redesign/engine-status.md) |

## Registered workspaces and design history

The existing `flowkit` command works with registered `instance.yaml` workspaces. Its package catalog and commands below remain separate from `flowkit-engine`. Installing 0.10 leaves existing workspaces on their selected releases. A trial of the project engine belongs in a separate directory.

For the redesign, start with the [discussion map](process/work/proposals/redesign/README.md) and [agreed requirements](process/work/proposals/redesign/decisions.md). Compare [the exact text for each agent and its sources](process/work/proposals/redesign/context.md) with the [project instructions](process/work/proposals/redesign/configuration.md) and [skill contracts](process/work/proposals/redesign/contracts.md). Other static examples cover [ten decisions in one change](process/work/proposals/redesign/process.md), [delegated research](process/work/proposals/redesign/methods.md) and [combined search](process/work/proposals/redesign/search.md).

- Understand [spaces](process/knowledge/concepts/flowkit.md), [knowledge scope](process/knowledge/concepts/knowledge-scope.md) and [process selection](process/knowledge/concepts/process-choice.md).
- Build a reusable package with the [core authoring guide](flowkit/bundled/core-0.4.0/skills/create-extension/SKILL.md) and its [minimal example](flowkit/bundled/core-0.4.0/skills/create-extension/references/minimal-package.md).
- [Read a book with RSVP](examples/rsvp/README.md) or [resolve a documentation conflict](examples/development/README.md). These examples do not require external repositories.
- To work on code and documentation in one project, use the separate `flowkit-code` repository. Install `../flowkit-code/extension` from the FlowKit checkout. Pass the exact key from the receipt to `flowkit project templates`. Ask for the output language once and pass it to `project create` with `--language`.
- See how [discuss](process/knowledge/packages/code-process/discussion.md) helps resolve ambiguity and [implement](process/knowledge/packages/code-process/delivery.md) coordinates workers. Choose models and independent review per project or per run. [Track multiple tasks and defer one](process/knowledge/contracts/technical/12-work-lifecycle.md).

### Release boundaries

- **CLI:** this repository owns the runtime and supported formats. Reinstall only when you want a new CLI build.
- **Core:** maintain the versioned source under `flowkit/bundled/` here. The [catalog](flowkit/bundled/catalog.yaml) chooses what ships with a CLI build. To add a compatible core to an existing workspace, run `flowkit --workspace "$WORKSPACE" install --bundled core@0.4.0`. Older bundled releases are loaded only when requested or required by a package or project. This does not switch existing instances.
- **Code process:** `../flowkit-code/extension/` is the sole source. Its repository owns versions, tests and usage instructions. Do not copy the package into FlowKit or reinstall the CLI for an extension update.
- **Instances:** update explicit selections separately. Wiki and research are not distributed here. The runtime still supports external connections and shared knowledge scopes.

### Install the commands on your path

Run the installer from a local checkout on Linux or macOS.

```bash
git clone https://github.com/NOTMOVETON/flowkit.git
cd flowkit
./install.sh
flowkit --version
```

The [installer](install.sh) makes `flowkit`, `flowkit-engine` and `flowkit-codex` available to the current user. It requires Python 3.10+ and [uv](https://docs.astral.sh/uv/getting-started/installation/). If necessary it installs uv from Astral using curl. uv can download a compatible Python. If PATH changed, open a new terminal or run the printed export command. Run the installer again to update the commands.

## From a question to an edit

In the [cards example](examples/development/README.md), can a draft be saved without a link? Open `flowkit session open cards --context` and save the returned key as `SESSION`. The sample notes are in Russian, so search for the relevant word stem. The availability of `deliver` is not a request to change code.

```bash
flowkit processes cards discuss --session "$SESSION"
flowkit material find cards 'ссылк' --session "$SESSION"
flowkit material impact cards docs/card.md --session "$SESSION"
```

The contract requires a link on every save. The example cites a previous revision. Explain the difference and suggest requiring a link only when publishing. Once authorized, edit the format 2 material:

```bash
flowkit material open cards docs/card.md --session "$SESSION"
# If there is no unexpected change, edit the Markdown directly.
flowkit material save cards docs/card.md --session "$SESSION"
```

FlowKit maintains the index and archive. Check the meaning of the related example. If you encounter an unregistered edit, show the difference and ask what to do. `flowkit-dev` uses format 2 with `code-process@0.8.0` and `core@0.4.0`. Older projects with format 1 maps still use a separate draft and `place`. Installing a newer CLI does not migrate a project.

## Hand off an assignment

Use disposable copies of two test packages. CLI 0.9.0 installs only `core@0.4.0` on `init`. It still supplies `core.note@0.3.9` and the six `@0.3.0` relations. A package version identifies instructions and resources; a definition version identifies a data contract; a note revision identifies its content. Changing instructions alone does not require migrating notes.

```bash
demo="$(mktemp -d)"
cp -R tests/fixtures/v3 "$demo/fixtures"
flowkit init "$demo/workspace"
fk() {
  flowkit --workspace "$demo/workspace" "$@"
}
fk install "$demo/fixtures/mock-beta"
fk install "$demo/fixtures/mock-alpha"
fk register "$demo/fixtures/instances/beta-local"
fk register "$demo/fixtures/instances/alpha"
fk session open alpha --context
```

Save the session key as `SESSION`. The initial reply includes the guide and project rules; `--context` adds entry instructions and current work. The check in `alpha` belongs to the connected `beta-local` project.

```bash
printf '%s' BLUE > "$demo/workspace/blue.txt"
fk skill brief alpha create-marker.check --session "$SESSION"
fk work create alpha --id check-blue \
  --input-file "$demo/fixtures/requests/blue-assignment.yaml" --session "$SESSION"
```

Give the worker the workspace, project, [assignment](tests/fixtures/v3/requests/blue-assignment.yaml) ID and parent session key. Use `--parent-call` to link a specific call when needed. The worker takes `CHILD_SESSION` from the first reply and receives the selected skill, inputs, outcome and return conditions in the second:

```bash
fk session open alpha --parent "$SESSION"
fk work instructions alpha check-blue --session "$CHILD_SESSION"
```

Only after checking the bytes, record the result:

```bash
fk close check-blue --project alpha --revision 1 \
  --note "Read BLUE and confirmed an exact match" \
  --request-id demo-marker-check-close --session "$CHILD_SESSION"
```

The receipt reports `done` at revision 2. If the reply is lost, repeat the same request with the original ID. Use `--format yaml` before a command for structured output. `flowkit operations work.create` describes the operation; `flowkit work create --help` lists its arguments.

## Troubleshooting and upgrades

On request, use `flowkit diagnostic report SESSION --summary --output report.md`. Describe the expected and actual behavior. The summary omits session keys, arguments and text. A full local report includes instructions and sources and may expose private materials, paths or secrets. Review it before sharing. FlowKit does not record actions outside its CLI.

Install new immutable package versions alongside old ones. Preview affected projects, file changes and incompatible assignments. Apply the approved plan digest and retain the rollback receipt. Check [workspace compatibility](process/knowledge/contracts/technical/20-workspace-compatibility.md) before changing binaries. See [package upgrades](process/knowledge/contracts/technical/19-workspace-upgrade.md), [bundled releases](process/knowledge/contracts/technical/21-bundled-releases.md) and [upgrade scenarios](process/knowledge/scenarios/runtime/09-project-upgrades.md).

## Documentation and development

- [Product map](process/knowledge/concepts/flowkit.md), [agent responses](process/knowledge/contracts/semantic/agent-responses.md), [technical contracts](process/knowledge/contracts/technical/00-index.md) and [data formats](process/knowledge/contracts/technical/17-data-format.md).
- [Packages](process/knowledge/packages/index.md), [scenarios](process/knowledge/scenarios/runtime/index.md), [nested delegation](process/knowledge/scenarios/runtime/12-agent-delegation.md), [human acceptance](process/knowledge/contracts/technical/22-human-acceptance.md) and [implementation status](process/work/proposals/spaces/status.md).
- [Historical replay](tests/replay_code_research.py) requires archived `code-process@0.2.0` and `research@0.2.0` sources. Pass their directories as `--code-package` and `--research-package`. Current examples require no sibling repository.
- [Restore flowkit-dev from Git](process/history/README.md). Tests use temporary workspaces.

```bash
uv sync --locked
uv run --locked pytest -q
uv build --out-dir /tmp/flowkit-build
```
