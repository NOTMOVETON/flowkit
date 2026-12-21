# Wiki for FlowKit

`wiki@0.7.3` for FlowKit `0.8.2` provides shared knowledge for a registered subtree, mandatory rules, and librarian skills. The package requires `core@0.3.9` (which FlowKit 0.8.2 installs during `init`) and uses `core.note@0.3.9`. It does not declare any processes.

## Installation

From the package root, create a new workspace and a new data directory. Use paths outside the package directory:

```sh
demo=$(mktemp -d)
W="$demo/workspace"
flowkit init "$W"
flowkit --workspace "$W" install .
flowkit --workspace "$W" project templates wiki@0.7.3
flowkit --workspace "$W" project create wiki@0.7.3 space library "$demo/library" --language English
flowkit --workspace "$W" register "$demo/library"
flowkit --workspace "$W" session open library --context
```

For an existing workspace, skip `init` and use the path to that workspace. If the language is not yet known, ask “Which language should I use for replies and new materials?” once before creating the project. `project create` reads the installed `space` template, fills in the chosen ID in `AGENTS.md` and the language in `rules/local.md`, and creates `instance.yaml`, `map.yaml`, and `work/tree.yaml`. It does not update existing projects. Before running `register`, tailor `rules/local.md` to the library and `rules/shared.md` to the entire branch. A project without `parent` becomes a root. For a descendant, add `parent: ID` to the generated `instance.yaml` before registering it for the first time. Choose an unused ID and a new path for each additional node.

## Working in the tree

For an ordinary question, start with `orient`. Use `curate` to look for an existing answer, identify the owner, and work only on agreed materials. Use `create-instance` to set up an independent area of work, `edit-guidance` to change a rule within an agreed scope, and `review-space` to review the setup when specifically asked.

The `space` template defines a required `baseline`, provides its own `shared` view for descendants, and exports `curate` and `create-instance`. Put `books` under `library` and open a session in `books` with the full `library::curate` skill. Give the descendant a different language to check which language applies where:

```sh
flowkit --workspace "$W" project create wiki@0.7.3 space books "$demo/books" --language Portuguese
printf '\nparent: library\n' >> "$demo/books/instance.yaml"
flowkit --workspace "$W" register "$demo/books"
flowkit --workspace "$W" session open books --context --skill library::curate
flowkit --workspace "$W" session open library --context
flowkit --workspace "$W" placement context library --role notes --type core.note@0.3.9
```

In the `books` session, check that the shared rules from `library` appear and that the local language is Portuguese. The library's local English rule is available in its own session. If `books` requests a note in `library`, reply to `books` in Portuguese and write the note in English. Set `SESSION` to the session key for `library` from the last `session open` response. In `space`, the `notes` role allows `core.note@0.3.9` in `notes/`. The `templates/note.md` file provides the body template; it does not create a note.

```sh
flowkit --workspace "$W" material open library notes/isbn.md --session "$SESSION"
mkdir -p "$demo/library/notes"
cat > "$demo/library/notes/isbn.md" <<'MD'
# ISBN requirements for published records

A published record must have an ISBN.
Source: the publishing rule in this example.
This rule does not establish whether an ISBN is required for a draft.
MD
flowkit --workspace "$W" material save library notes/isbn.md --session "$SESSION"
flowkit --workspace "$W" material find books ISBN
flowkit --workspace "$W" material find books ISBN --wiki
```

Local search in `books` should not find this note. A search with `--wiki` should identify `library` as its owner. `--wiki` searches the registered shared wiki tree, not projects reachable only through `connections`. Replace `ID@VERSION` in `flowkit --workspace "$W" read books ID@VERSION --wiki` with the exact reference from the result. If the question is only about publication, return the answer with its reference rather than creating a duplicate. If it is about drafts, point out what the rule does not cover instead of extending it.

The material map and work tree use format 2. To check registered information, use `instances`, `context`, `work overview`, and `work show`. Do not read the map, work tree, or archive directly, or edit the map by hand.
