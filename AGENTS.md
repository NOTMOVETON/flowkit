# Working in this repository

FlowKit is a local program that gives agents methods (extensions), and keeps the notes, works and rules of a project (instances). This file is for agents that change FlowKit itself.

## Where to look

- [docs/index.md](docs/index.md) lists all notes of the documentation by reader. [docs/concepts/words.md](docs/concepts/words.md) has the vocabulary: use its words, one word for one thing.
- [docs/contracts](docs/contracts) and [docs/architecture](docs/architecture) together are the exact behaviour of the kernel: what it guarantees, and how its parts do it. [docs/decisions](docs/decisions) has the decisions of the owner and their reasons. When code and a contract disagree, find out which is wrong; do not adapt one silently.
- [docs/architecture/overview.md](docs/architecture/overview.md) shows the large parts and how they work together. [docs/architecture/layers.md](docs/architecture/layers.md) explains which part may use which, [docs/architecture/code-map.md](docs/architecture/code-map.md) where the code of each part lies, and [docs/architecture/extension-points.md](docs/architecture/extension-points.md) how a part is added or replaced.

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

A change of behaviour changes the contract, every scenario and architecture note that would now lead a reader to a wrong conclusion, and the tests, in the same commit.

The documentation is written in Russian: short plain sentences, as a Russian author would write them. Commands, fields, file names, error codes and the real output in examples stay as they are. One thing has one Russian word, and [docs/concepts/words.md](docs/concepts/words.md) lists them. This file, the texts of the product for agents, the code and the descriptions of commands stay English.

The documentation is made of small notes. A note answers one question of one reader, to the end: the usual path, real output, the deviation, the errors and what to do next, the limits. It fits on about three screens, 100 to 150 lines as they are displayed; a shorter or longer note is fine when its topic needs it. Split by meaning, never in the middle of a topic: two topics are two notes even when both are short.

| Folder | A note there answers | It has to contain |
|---|---|---|
| `docs/concepts` | What is it, and where is the line? | The property that decides, and two close cases on both sides of the line |
| `docs/scenarios` | How does somebody reach a goal? | Starting state, steps with what is seen after each, a sign of success, one condition that changes the course |
| `docs/contracts` | What does FlowKit guarantee? | Condition, obligation, result, refusal with its code and what stays unchanged, how a violation shows; exact names, formats and values |
| `docs/architecture` | Which large parts is it made of, and how do they work together? | What the part is for and promises its neighbours, the data it owns, the path of one action, what happens when a step in the middle fails, the choices that shaped it |
| `docs/decisions` | Why this and not the other? | The closest alternative, the reason, the cost, when to think again |

- The title is the question of the reader, so that they can pick the note by it. The first paragraph answers it.
- An example shows where a rule stops. A rule says who may do what, where the border is and what is not lost, not that something is "handled correctly".
- Each fact has one home. Another note links to it at the place where it needs it, and does not repeat it. A scenario shows a contract in use.
- Keep apart what FlowKit promises, what somebody observed and what is assumed. Say what was not checked live.
- Write for somebody who will not open the code: they have to understand the meaning, the structure and the decisions from the notes alone. Do not retell the code: no functions, classes or reasons for internal names. Point to the folder or file where a reader goes deeper. What only an editor of one file has to know is a comment in that file.
- Draw a `mermaid` diagram where a picture shows the essence faster than text: components, a path through several parties, a life cycle. Keep it to about 15 nodes, label it in Russian, take its facts from the code, and say in the text what to see in it. Nothing important stands only in a diagram.
- No history of discussions and no plans in a note, except the reasons in a decision.
- Not every topic needs all five kinds. Write what a reader needs, and list a new note in [docs/index.md](docs/index.md); a test finds notes that are not listed.

Pages under `docs/reference/commands` are generated below their heads. After changing a command run `uv run --project . python scripts/gen_command_reference.py`.

Marked examples in the documents are run by `tests/docs`; the marks are explained in `tests/docs/test_docs_examples.py`. Copy real output, never invent it.

## Commits

- Author `Dmitriy <moveton40@gmail.com>`, Conventional Commits in the past tense: `feat: added search by folder`, `fix: kept links after a move`.
- Commit verified changes, push them to the upstream of the current branch and check that the remote has them. Report what blocks a push.
- Leave files you did not create or were not asked to change untouched, untracked ones too. Keep local experiments out of commits.

Which models and how much effort delegated work may use is set by the owner for each session.
