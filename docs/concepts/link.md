# Why is a link between notes both in the text and in the map?

Because the two say different things to different readers. The link in the text is for whoever reads the note: "see the review". The link in the map says what one note is to the other: the decision is based on the review. FlowKit acts only on the second, and it never invents it. An agent or you state the meaning with `link`; FlowKit points out the links in the text that have none.

| | In the text | In the map |
|---|---|---|
| Written as | an ordinary relative link `[text](path)`, or `[[name]]`, in a Markdown note | `flowkit link <instance> <note> <relation> <target>` |
| Names the target by | path or file name | permanent id, with the address of another instance in front |
| Says what the link means | no | yes, by its relation |
| Survives a move of the target | a path does not; a `[[name]]` does while the name stays | yes, the id does not change |

## What FlowKit does with each

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
printf '# Обзор DDS\n\nЗадержка зависит от настроек QoS.\n' > robotics/обзор.md
printf '# Бюджет задержки\n\nНа обмен отводим 4 мс, см. [обзор](обзор.md).\n' > robotics/бюджет.md
flowkit register robotics обзор.md бюджет.md
```

<!-- output -->
```
...
  unlinked_prose:
  - target: обзор
    link: обзор.md
    line: 3
```

The registration tells that `бюджет` mentions `обзор` and that nobody has said why. It does not guess: the mention could be the ground of the number, an example, a counter-argument or a remark in passing. Once the meaning is stated, the map has the link:

<!-- run -->
```sh
flowkit link robotics бюджет based_on обзор
flowkit links robotics обзор
```

<!-- output -->
```
...
note: обзор
outgoing: []
incoming:
- relation: based_on
  note: бюджет
...
```

The link is stored once, in the map entry of the note it starts from. What leads to a note is collected from all maps of the project. This stored link is what makes FlowKit

- tell those who rely on a note that it changed (see [dependents](../contracts/dependents.md));
- show the linked notes beside a search hit;
- keep a pinned [edition](edition.md);
- refuse to let a note that others point to leave the map, with `note_in_use`, unless you use `--force`.

A link in the text alone does none of this.

## Where the line is

What decides is whether something should happen because of the link: a notice when the other note changes, or the other note shown beside a search hit. Take two notes that mention each other. In one case the budget *takes its number* from the review: if the review changes, the budget may be wrong. That is a link with a meaning, `based_on`. In the other the review only ends with "the budget is discussed elsewhere". Nothing depends on it, and it may stay a link in the text. `flowkit problems` will go on listing it under `unlinked_prose`; the list is information and blocks nothing.

The reverse case is allowed too: a link in the map with no link in the text. FlowKit does not report it.

A link in the text that leads to no file is listed as `broken_prose`, and a `[[name]]` that fits several notes as well. A link to a file that exists but is not registered, or one that leads out of the [project](project.md), is not reported.

## The meanings

Core has six relations, and each has a direction:

| Relation | From, to |
|---|---|
| `based_on` | from a conclusion to its ground: evidence, a decision, earlier content |
| `part_of` | from a part to the whole |
| `requires` | from what cannot be understood or completed without the other, to what it needs |
| `refines` | from a more precise statement to the general one |
| `illustrates` | from an example to the idea |
| `about` | from a text to its main subject |

An extension may add its own relations and restrict which types of notes they join. `flowkit types <instance>` lists those available in an instance with their descriptions. A relation that does not exist or does not fit the types is refused:

<!-- run: fails -->
```sh
flowkit link robotics обзор supports бюджет
```

<!-- output -->
```
error:
  code: unknown_relation
...
```

What `link` and `unlink` guarantee, and every refusal, is in [links](../contracts/links.md).
