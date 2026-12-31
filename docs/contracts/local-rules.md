# Which text wins, and what can an instance not change?

The later text wins: first the instructions of the extension, then the rules of the instance and of its repository, then the instructions of an assignment. An instance may add rules, replace texts of the method, switch skills and parts of the state off, and route calls to other skills. It cannot change what a skill takes and returns, what types and relations mean, or what the code of the extension does. It also cannot give away what only a person may approve.

All local rules stand in `instance.yaml` in the folder of the instance. Its fields are described in [What may stand in instance.yaml?](instance-yaml.md); this note says what they do and where they end.

## The order of texts

A skill that is opened says the order itself, before its instructions:

> When these texts disagree, the later one wins: the instructions of the extension, then the rules of the instance and of its repository, then the instructions of the assignment.

| Rank | Text | Heading in the answer |
|---|---|---|
| 1 | instructions of the extension, with the texts that the instance replaces | From the extension `<id>` |
| 1 | what the skill that called this one adds for the route; the sentence above does not name it | From the calling skill |
| 2 | rules for this skill, `add` | Rules of the instance `<address>` |
| 2 | rules for the whole instance, `rules`: given when the instance is opened, and again to an executor who has only the skill | Rules of `<address>` |
| 2 | rules of the repository that the instance names in `project.rules` | Repository rules |
| 3 | what the assignment says beyond the brief | From the assignment |

FlowKit puts the texts in this order and marks where each comes from. It does not compare them and does not remove a rule that a later one contradicts: the agent reads both and follows the later one. Two rules of rank 2 that contradict each other have no order between them; the owner has to decide. When rules of a repository are left out because the environment reads them itself is part of [What does an agent get when it opens the project or an instance?](entries.md)

Rules hold for one instance. An instance that lies inside another does not inherit its rules, and the entry of the inner one says so.

## What an instance can change

| Field | Effect |
|---|---|
| `rules` | text that holds for all work in the instance |
| `settings` | values that the extension offers as settings |
| `skills.<skill>: false` | the skill is not listed and cannot be opened |
| `skills.<skill>.add` | text after the instructions of this skill |
| `skills.<skill>.replace` | another text in the place of a named assembly of the instructions |
| `skills.<skill>.use` | a route: another skill that this one may call under a name |
| `state: {<part>: false}` | the part of the state is not used |
| `types` | own types of notes besides those of the extension |
| `extensions` | which other extensions the instance may use; see [Which other extensions and notes can an instance use?](visibility.md) |
| `places`, `secrets`, `project` | where state and archive lie, which secret serves which need, where code, documents and rules of the project are |

An example with five of these fields:

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect core robotics >/dev/null
flowkit connect reading-list robotics/reading >/dev/null
-->
<!-- file: robotics/reading/instance.yaml -->
```yaml
format: 1
extension: reading-list
rules: Пиши конспекты по-русски.
settings: {length: short}
skills:
  read:
    add: Указывай страницу для каждой цифры.
    replace:
      summary_form: {text: "Три предложения: ответ, основание, чего не хватает."}
  frame: false
```

<!-- run -->
```sh
flowkit open robotics.reading.read
```

<!-- output -->
```
...
### From the extension `reading-list`
...
Три предложения: ответ, основание, чего не хватает.
...
### Rules of the instance `robotics.reading`

Указывай страницу для каждой цифры.
...
```

<!-- run: fails -->
```sh
flowkit open robotics.reading.frame
```

<!-- output -->
```
error:
  code: skill_disabled
  message: The skill frame is switched off in robotics.reading.
  details:
    address: robotics.reading.frame
```

A replacement works as follows:

- It names an assembly that the instructions of this skill really use. Every place where the skill uses it gets the new text, also inside another assembly of the extension.
- It may be a text, a file, or a list of names. Names in it mean the originals, so a list such as `[summary_form, core.write_note]` keeps the original and adds another text of the method after it. New text and original names cannot be mixed in one replacement; to add a line of your own use `add`.
- A text of Core that the skill uses by name, such as `core.write_note`, can be replaced for this skill. Texts inside Core cannot.
- Placeholders in it must be ones that the contract of the skill knows.

A route `use` leads to a skill of another instance (`<address>.<skill>`) or to an extension without an instance (`ext:<extension>.<skill>`). The name of the route must not be one that the skill already uses.

## What an instance cannot change

| Fixed | Why |
|---|---|
| The input and output of a skill | callers rely on them; they do not see the rules of the instance |
| The types and relations of the extension and of Core | the same name must mean the same in every map; own types get names of their own |
| The code of operations and programs, and their contracts | what a person has approved is what runs |
| What only a person decides: approvals, secrets, external services, paths outside the project | the file lies in the project, and agents can write it |

There are no fields for the first three. An attempt is an unknown field or a refused name, and the instance is [disabled](broken-instances.md) until the file is corrected. The fourth has fields that name something, for example `secrets` with the name of a secret or `rules` with a file outside. Naming it gives nothing: the approval of a person is still needed.

A rule in plain text can of course say anything, also "the answer is not needed". It then stands before the agent as a rule, but the result of an assignment is still checked against the contract, and commands for a person still refuse agents. Rules of an instance may move what an agent decides by itself and what it asks about; they never move what is [only for a person](../concepts/who-decides.md).

## Seeing the rules

`flowkit rules <address>` lists everything that can be adjusted, with its present value and where it comes from: `instance.yaml`, `extension` or `default`.

<!-- run -->
```sh
flowkit rules robotics.reading
```

<!-- output -->
```
instance: robotics.reading
file: /home/you/wiki/robotics/reading/instance.yaml
extension: reading-list@1.0.0
...
settings:
  length:
    value: short
    from: instance.yaml
    defaults:
      read: normal
...
skills:
  frame:
    enabled: false
    from: instance.yaml
...
rules:
  text: Пиши конспекты по-русски.
  from: instance.yaml
```

## Changing the rules

An agent edits `instance.yaml` as an ordinary file, after it has asked the owner. There is no command for single rules; only settings also have one, `flowkit settings <address> <name> <value>`, which checks the value before it writes. A change counts from the next command on. A session that has opened the skill before gets the new text when it opens the skill again.

After an edit `flowkit rules <address> --check` tells whether the file is right. It changes nothing, reads the file as it is on disk, also for a broken instance, and exits with 0 even when it finds something: read `valid`.

<!-- file: robotics/reading/instance.yaml -->
```yaml
format: 1
extension: reading-list
settings: {length: huge}
skills:
  read:
    replace:
      summary_shape: {text: "Три предложения."}
```

<!-- run -->
```sh
flowkit rules robotics.reading --check
```

<!-- output -->
```
instance: robotics.reading
file: /home/you/wiki/robotics/reading/instance.yaml
valid: false
problems:
- code: schema_validation
  message: 'setting length: ''huge'' is not one of [''short'', ''normal'', ''long'']'
  details:
    label: setting length
    pointer: ''
    constraint: enum
- code: invalid_replacement
  message: Skill read does not use an assembly 'summary_shape'.
  details:
    field: skills read replace
    assembly: summary_shape
    used:
    - core.framing
    - core.write_note
    - read
    - summary_form
```

`problems` lists all mistakes that can be found at once, each with the field. Some can be seen only when the rest is right, for example a wrong placeholder in a replaced text, so check again after a correction.

| Code | Mistake |
|---|---|
| `invalid_fields` | a field that does not exist, such as `inputs` for a skill |
| `invalid_instance` | a wrong value, a type with a name that the extension or Core has already, or a skill, a part of the state or a secret that the extension does not have |
| `invalid_replacement` | the skill does not use this assembly; the details list those that it uses |
| `unknown_assembly` | a list in a replacement names an assembly that does not exist |
| `invalid_use` | the name of a route is taken, or its target has not the form of an address of a skill |
| `unknown_skill`, `unknown_instance`, `not_visible`, `route_cycle` | a route leads to nothing, to something hidden, or in a circle |
| `unknown_setting`, `schema_validation` | the extension has no such setting, or does not allow this value |
| `invalid_template` | a placeholder that the contract of the skill does not know |
| `missing_file`, `path_not_approved`, `invalid_path` | a file with rules cannot be used |

Two kinds of mistakes in this table do not disable the instance: a route that leads nowhere only makes this route unavailable, and a wrong placeholder in `add` or in a replacement only stops this skill from being opened. All others disable it. For the check both kinds count as `valid: false`.

`warnings` lists what stops nothing, above all a fact of the project that cannot be used:

<!-- file: robotics/reading/instance.yaml -->
```yaml
format: 1
extension: reading-list
project: {code: firmware}
```

<!-- run -->
```sh
flowkit rules robotics.reading --check
```

<!-- output -->
```
instance: robotics.reading
file: /home/you/wiki/robotics/reading/instance.yaml
valid: true
problems: []
warnings:
- code: missing_file
  message: project code names firmware, which does not exist
  details:
    path: /home/you/wiki/robotics/reading/firmware
    field: project code
```

## What is not guaranteed

- **Obedience.** FlowKit delivers the texts and their order. Whether an agent follows a rule can only be seen in its work.
- **A sensible whole.** The check sees whether names and forms are right, not whether the rules contradict each other or the method still makes sense after a replacement.
- **Fit with later versions.** A new version may rename or rewrite what an instance replaces; [What does flowkit upgrade guarantee?](upgrading-extensions.md) says how that is noticed.

The reason for this border is in [Почему навык снаружи неизменен, а внутри экземпляр меняет что угодно?](../decisions/fixed-outside-free-inside.md)
