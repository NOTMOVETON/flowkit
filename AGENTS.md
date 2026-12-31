# Working in this repository

FlowKit is a local program that gives agents methods (extensions), and keeps the notes, works and rules of a project (instances). This file is for agents that change FlowKit itself.

## Where to look

- [docs/index.md](docs/index.md) lists the documents by reader. [docs/concepts.md](docs/concepts.md) has the vocabulary: use its words, one word for one thing.
- [docs/design/kernel-spec.md](docs/design/kernel-spec.md) is the exact behaviour of the kernel. [docs/design/decisions.md](docs/design/decisions.md) has the decisions of the owner, in Russian. When code and specification disagree, find out which is wrong; do not adapt one silently.
- [docs/architecture.md](docs/architecture.md) explains the layers and how to add a part.

| Folder | Content |
|---|---|
| `flowkit/kernel/` | The kernel. `api.py` is its only door |
| `flowkit/adapters/` | Command line, MCP server and hooks. They import `flowkit.kernel.api` and nothing else of the kernel |
| `flowkit/extensions/` | The bundled extensions `core` and `authoring` |
| `plugins/claude`, `plugins/codex` | The plugins |
| `examples/extensions/` | Example extensions, used by tests and documents |
| `tests/kernel`, `tests/adapters`, `tests/extensions`, `tests/docs` | Tests |

**Being retired.** `flowkit/runtime`, `flowkit/engine`, `flowkit/codex`, `flowkit/cli.py`, `plugins/flowkit`, `process/`, `archive/`, the other folders under `examples/`, the root files `install.sh` and `instance.yaml`, and `scripts/install-codex.sh` belong to the old generation. Do not extend them, copy from them or describe them. Until they are removed the old command line is installed as `flowkit-legacy`; `flowkit` is the new one.

## The home folder of the user is off limits

Scripts, tests and trials must never write to the real user home. Set a temporary home in every shell call before any FlowKit code runs:

```sh
export FLOWKIT_HOME=$(mktemp -d)
uv run --project . --locked pytest tests/kernel tests/adapters tests/extensions tests/docs
```

Try things in a scratch project outside the repository. Run the current code with `uv run --project . python -m flowkit.adapters.cli`; the installed `flowkit` may be another version. Commands that only a person can run need a terminal; tests call `flowkit.kernel.api.dispatch(..., human=True)` instead. Never use that to approve something in a real project.

## Code

- Python 3.10 or later, type hints, a docstring on every public function, no dead code.
- Small modules with one job. A new part joins through a registry or `setup(kernel)`, not by editing its neighbours.
- Every command has tests through `flowkit.kernel.api.dispatch` in a temporary project. Pure logic has unit tests. No test uses the network.
- Error codes are stable and listed in `flowkit/kernel/errors.py`. A message says what to do next.
- Texts for agents are part of the product: short, exact, without repetition.

## Documents

A change of behaviour changes the specification, the guide and the tests in the same commit.

- After changing a command run `uv run --project . python scripts/gen_command_reference.py`.
- Marked examples in the documents are run by `tests/docs`; the marks are explained in `tests/docs/test_docs_examples.py`. Copy real output, never invent it.
- Each fact has one home. Link to it from elsewhere.

## Commits

- Author `Dmitriy <moveton40@gmail.com>`, Conventional Commits in the past tense: `feat: added search by folder`, `fix: kept links after a move`.
- Commit verified changes, push them to the upstream of the current branch and check that the remote has them. Report what blocks a push.
- Leave files you did not create or were not asked to change untouched, untracked ones too. Keep local experiments out of commits.

Which models and how much effort delegated work may use is set by the owner for each session.
