# FlowKit

FlowKit gives an agent the project, assignment, applicable instructions, contracts, work state, and available next operations through a local CLI. Extensions package skills and rules; instances apply them to projects; runs preserve execution across sessions and delegated work. Your agent environment launches the workers.

Начните с [полного описания, сценариев и карты FlowKit](process/knowledge/system/concepts/FlowKit.md) и [контракта ответов агенту](process/knowledge/system/contracts/Agent%20responses.md). [Рабочая карта](process/map.yaml) связывает точные версии материалов с техническими справочниками и примерами.

- [Installation](#installation) and [quickstart](#quickstart).
- [Commands and operations](docs/cli.md).
- [Extensions, instances, contracts, and delegation](docs/extension.md).
- [State, maps, roadmaps, and materials](docs/workspace.md).
- [The Portal walkthrough and its delegation chain](examples/README.md).
- [Agreed requirements for future versions](docs/design.md).

## Installation

FlowKit requires Python 3.10 or later. The walkthroughs use Bash on Linux. Start from a local clone of the repository.

```bash
git clone https://github.com/NOTMOVETON/flowkit.git
cd flowkit
```

Run the setup commands from the root of your local checkout. With uv, run `uv sync` and invoke the CLI with `uv run flowkit`. To run the commands below without a prefix, activate the environment in Bash.

```bash
uv sync
source .venv/bin/activate
flowkit --help
```

To install with pip in a virtual environment, run the following commands.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
flowkit --help
```

To make the CLI available from any directory, install it as a standalone tool from the checkout root.

```bash
uv tool install .
uv tool update-shell
```

Open a new shell after updating `PATH`. The walkthrough commands use files from your checkout, so run them from its root.

## Quickstart

Run these commands from the repository root. You'll create a workspace and work through a short run by hand to test a hypothesis about retrying a request. The example uses local data and shell commands.

```bash
demo="$(mktemp -d)"
flowkit init "$demo"
fk() { flowkit --workspace "$demo" "$@"; }

fk install examples/prototyping/extension
fk create prototyping@0.1.1 retry-demo "$demo/retry-demo"
flowkit guide
fk instances
fk context retry-demo
fk start retry-demo prototype --input 'Check whether retrying with the same key produces one record in a minimal model.'
```

The `create` command uses the installed version of the extension to write `instance.yaml` and register the new instance. Use `register` when you already have an `instance.yaml`.

Copy the ID from the `start` response to retrieve the context in a new session. If you opened a new shell, set the `demo` path and define the `fk` function again.

```bash
run='<ID from the start response>'
fk resume "$run"

python - <<'PY'
records = {}
for key in ("request-1", "request-1"):
    records.setdefault(key, len(records) + 1)
assert len(records) == 1
print(records)
PY

fk finish "$run" --revision 1 --result 'Two calls with the key request-1 produced one record in a Python dictionary model. The test scope was sequential calls in a standalone model, with concurrency and server behavior outside its scope.'
fk call run.get --args "{run: '$run'}"
```

`resume` reads the context, so the revision stays at 1. After `finish`, the run record has status `completed`, a result, and a new revision. Always use the revision from the latest CLI response when updating a record. Scripts can read the current revision explicitly with `run.get`.

Commands return readable Markdown by default. Instance context gives a concise project map; `context INSTANCE --section SECTION` reads a full section, and `context INSTANCE --source SOURCE` reads a permitted source from its catalog. Skill and run context include the assignment, complete applicable instructions, contracts, project context, and available operations. Use `flowkit guide runs`, `flowkit guide workspaces`, or `flowkit guide materials` for the corresponding reference. FlowKit holds the run state; use its commands to discover instances and load context. For scripts, put `--format yaml` before the command to get the compact context as YAML. Use `--full-context` before the command to request the complete diagnostic YAML record.

Continue with the [Portal walkthrough](examples/README.md) to see delegation, planning context, and result publication.

To revisit a published or mapped note, run `flowkit read INSTANCE ID@VERSION`. Use `flowkit graph INSTANCE ID@VERSION --direction both` to explore its exact sources and dependents.

## Development

From the repository root, run the tests in the locked environment and build the packages.

```bash
uv sync --locked
uv run pytest -q
uv build
```

The tests use temporary workspaces. The `dist/` directory contains an installable wheel and a source archive with documentation, examples, and tests.
