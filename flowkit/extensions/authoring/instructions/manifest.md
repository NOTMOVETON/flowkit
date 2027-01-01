# extension.yaml

An extension is a folder with `extension.yaml` and the files it names. It holds the method and no data of a user.

```yaml
format: 2
id: research                   # lowercase letters, digits, - and _
version: 1.0.0                 # exactly X.Y.Z
description: Answer questions with evidence
feedback: https://example.org/research/issues  # optional, one line
requires: {core: ">=1.0"}      # comparisons joined by commas
entry: order                   # given when an instance is entered
assemblies:
  order: {file: instructions/order.md}
  method: {file: instructions/method.md}
  delivery: {text: "Give the answer first, then the evidence."}
skills:
  investigate:
    description: Answer a bounded question with evidence and limits
    inputs: contracts/brief.yaml
    outputs: contracts/report.yaml
    instructions: [core.framing, method, delivery, core.write_note]
    use: {check: {target: check, instructions: {text: "Check only the numbers."}}}
    operations: [record]
    delegation: {context: [core.flowkit, core.behaviour, order]}
initialize: setup              # only if the skill has another name than initialize
```

`format`, `id`, `version`, `description` and one skill with `description` and `instructions` are required. The rest is optional. `types`, `relations` and `layout` are explained below; `state`, `operations`, `programs`, `secrets` and `migrate` in the `operations` skill; contract files in the `contracts` skill. `inputs` and `outputs` also accept the contracts of Core, `core.brief` and `core.result`.

## Descriptions

Agents choose by descriptions alone. For a skill say which result it gives, in one line. For the extension say which practice it covers. Lists cut a description after 200 characters.

`feedback` is an optional one-line destination where a person can send a remark about the extension. FlowKit prepares reports for the owner to send.

## Texts and their names

- `instructions`, `entry`, `delegation.context` and each assembly are sections. A section is `{text: ...}`, `{file: ...}`, `{assemble: [names]}` or `{state_fields: [parts]}`.
- Short forms: a string that ends in `.md` is a file, any other string or a list names assemblies.
- `core.<name>` includes a text of Core: `core.flowkit` (how to work with FlowKit), `core.behaviour` (what an agent decides by itself and how it answers), `core.framing` (the brief and when to frame first), `core.write_note`, `core.initialize`.
- `project.description`, `project.instructions`, `project.code`, `project.docs`, `project.rules` and `instance.metadata` insert facts of the project and the instance, and nothing when there are none.
- `{{task.<field>}}` in an instruction inserts a field of the brief. It works only for fields of the skill's own input contract, so do not use it in a text that several skills share. An entry has no brief. The complete brief is shown above the instructions anyway.
- The entry is read by every session that enters an instance. Keep it to the order of work, below 1,500 characters if you can.

## Parts an instance may replace

The owner of an instance changes a method without editing the extension:

```yaml
# instance.yaml
rules: Write in German.
settings: {depth: deep}
skills:
  investigate:
    add: Name the measuring device for every number.
    replace: {delivery: {file: rules/delivery.md}}
    use: {style: writing.review}
  check: false
```

`replace` takes only names that the skill really uses, those of Core included. So put into assemblies of their own the parts where teams differ: form of the answer, style, limits, delivery. Name them by purpose, and treat a renamed assembly as a breaking change. Contracts, the meaning of types and relations, and operation code cannot be changed by an instance.

The owner can also set rules for every instance of the extension on this machine. `flowkit extension-rules <extension>` shows these rules. The file `$XDG_CONFIG_HOME/flowkit/rules/<id>.yaml` uses the same `rules` and `skills` fields as `instance.yaml`. FlowKit applies the extension text, then the user rules for the extension, then the instance rules. The user rules survive upgrades.

## Routes

`use` shows a skill which other skills it may call and with what contract. The target is a skill of this extension or `ext:<extension>.<skill>`. `instructions` go to the skill that is called, `assemble` lists texts for the one that calls, `required_inputs` names fields the caller has to fill on this route. A route is an offer; the instructions say when to take it. When the target is `ext:`, the caller supplies the context, folder structure and note rules. The same applies to a direct `ext:` call or assignment with `--from`. An executor in another session gets the skill and `delegation.context`. Include `core.flowkit` there if needed.

## Types, relations, layout

```yaml
types:
  report:
    description: The finished answer to one question
    when: At the end of an investigation
    template: templates/report.md
    on_change: {hint: "Notes based on this report may need a review."}
relations:
  supports: {description: "The source gives evidence for the target.", from: [source], to: [report, core.note]}
layout:
  reports: Finished reports
```

- `on_change` is explained in the `operations` skill. A change reaches only sessions that follow the instance or wrote the note, so if a method lives on events, let a skill or the entry say when to run `flowkit follow <instance>`.
- A type says what a note is, when to write one and how it looks. It says nothing about the folder. Add a type only if agents search for such notes, link them by rule or treat them differently; otherwise `note` is enough.
- Core has `based_on`, `part_of`, `requires`, `refines`, `illustrates` and `about`. Add a relation only for a meaning they lack, and say in its description which way it points. `from` and `to` accept types of this extension and `core.note`.
- `layout` is the first set of folders. It is copied into the map when an instance is connected and never applied again; from then on the owner decides.
