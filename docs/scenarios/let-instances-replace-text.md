# How do I let an owner replace a part of my instructions?

Give that part a name. Instead of one file, declare named texts under `assemblies` in `extension.yaml` and list the names in the `instructions` of the skill. The owner of an instance can then put another text in place of any of these names in `instance.yaml`, or add a text at the end, without touching the extension. What has no name of its own cannot be replaced alone.

The author of `decisions` expects teams to differ in the criteria of a decision: one weighs effort and risk, another latency. The method itself should stay the same.

## Starting state

A folder `extensions/decisions` with the method in `instructions/decide.md` and a brief in `contracts/question.yaml`, whose main field is `question` and which has a setting `depth` ([briefs and results](define-brief-and-result.md)).

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts
cat > extensions/decisions/contracts/question.yaml <<'Y'
required: [question]
properties:
  question: What has to be decided
  context: The situation, what we see, what we expect, what was tried
  depth: {type: string, enum: [quick, normal, deep], description: How far to compare}
system:
  mode: call.mode
settings:
  depth: normal
Y
cat > extensions/decisions/instructions/decide.md <<'Y'
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
Y
-->

## Name the parts

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
entry: order

assemblies:
  order: {text: "Collect questions first, then decide them one by one with the skill `decide`."}
  method: {file: instructions/decide.md}
  criteria: {text: "Compare by effort, risk and how hard it is to go back."}
  answer: {text: "Answer to \"{{task.question}}\": the recommendation first, then the reasons."}

skills:
  decide:
    description: Compare the options for one question and recommend one
    inputs: contracts/question.yaml
    instructions: [core.framing, method, criteria, answer, core.write_note]
```

The agent gets the texts in the order of the list. This is what the manifest above uses:

- `{text: ...}` is the text itself, `{file: ...}` a Markdown file of the extension, `{assemble: [names]}` a list of other names. A string ending in `.md` is short for `file`, any other string or a list for `assemble`.
- `core.<name>` includes a text of Core. There are `core.flowkit` (how to work with FlowKit), `core.behaviour` (what an agent decides by itself and how it answers), `core.framing` (what to do with a brief; it consists of `core.brief_form` and `core.judge_brief`), `core.write_note` (how to write and register a note), `core.frame` and `core.initialize`. Include them instead of repeating them.
- `entry` is the text that every session gets when it enters an instance. Keep it to the order of work.
- `{{task.question}}` inserts a field of the brief. A field without a value shows as `[task.context not supplied]`; a value of several lines is inserted as JSON. The whole brief is shown above the instructions anyway, so use placeholders only where a sentence needs the value. An entry has no brief and takes no placeholders.

All forms, also the one that [shows state](remember-state.md), and the limits are in [what may stand in extension.yaml](../contracts/extension-yaml.md).

Name the parts by their purpose, such as `criteria`, `answer` or `delivery`, not by their position. These names are part of your interface, as the last section of this scenario shows.

<!-- run -->
```sh
flowkit validate extensions/decisions
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit open choices --full
```

<!-- output -->
```
valid: true
extension: decisions@1.0.0
...
# choices

Extension: decisions@1.0.0, working folder
Folder: `/home/you/wiki/choices`

Решения по роботу

Collect questions first, then decide them one by one with the skill `decide`.

## Skills

- `choices.decide` — Compare the options for one question and recommend one
```

## The owner changes their instance

The team of `choices` weighs latency and reliability, wants the price of an error named, and keeps notes its own way. The owner writes that into the instance file and a file next to it:

<!-- file: choices/instance.yaml -->
```yaml
format: 1
extension: decisions
description: Решения по роботу
settings: {depth: quick}
skills:
  decide:
    add: Для каждого варианта назови цену ошибки.
    replace:
      criteria: {text: "Сравнивай по задержке и по надёжности."}
      core.write_note: {file: rules/notes.md}
```

<!-- file: choices/rules/notes.md -->
```markdown
Запиши решение в `decided/` и зарегистрируй его с типом `note`.
```

`replace` puts a text in place of a name; `file` is a path from the instance folder. `add` is a text that follows the instructions of the extension. `settings` changes the default of `depth`. `flowkit rules <instance> --check` says whether these rules fit the extension:

<!-- run -->
```sh
flowkit rules choices --check
```

<!-- output -->
```
instance: choices
file: /home/you/wiki/choices/instance.yaml
valid: true
problems: []
```

Without `--check`, `flowkit rules choices` shows every part of the configuration with its origin, the extension or `instance.yaml`. Now open the skill:

<!-- run -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?"}'
```

<!-- output -->
```
...
## Instructions

When these texts disagree, the later one wins: the instructions of the extension, then those of the calling skill, then the rules of the instance and of its repository, then the instructions of the assignment.

### From the extension `decisions`

## The brief
...
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.

Сравнивай по задержке и по надёжности.

Answer to "Какой DDS взять?": the recommendation first, then the reasons.

Запиши решение в `decided/` и зарегистрируй его с типом `note`.

### Rules of the instance `choices`

Для каждого варианта назови цену ошибки.
```

The goal is reached: the criteria and the way of keeping the note come from the owner, the method and the form of the answer from you, and the extension folder is unchanged. Other instances of `decisions` still get your texts.

## What a replacement cannot reach

A replacement applies to one skill of one instance and to the names that the instructions of that skill use. The skill above uses `core.framing`, which consists of `brief_form` and `judge_brief` inside Core. The owner can replace `core.framing` as a whole, but not a piece inside it:

<!-- run -->
```sh
sed -i 's/core.write_note: .*/core.write_note: {file: rules\/notes.md}\n      brief_form: {text: "Коротко."}/' choices/instance.yaml
flowkit rules choices --check
```

<!-- output -->
```
instance: choices
file: /home/you/wiki/choices/instance.yaml
valid: false
problems:
- code: invalid_replacement
  message: Skill decide does not use an assembly 'brief_form'.
  details:
    field: skills decide replace
    assembly: brief_form
    used:
    - answer
    - core.framing
    - core.write_note
    - criteria
    - method
```

While the file has such a line, the instance is switched off. Take it out again:

<!-- run -->
```sh
sed -i '/brief_form/d' choices/instance.yaml
```

The same borders hold for more than names. A `replace` does not change the `entry`. An owner cannot change what a skill takes and returns, the meaning of your types and relations, or the code of operations ([which text wins](../contracts/local-rules.md)). If teams have to differ there, that is a setting in the contract or another skill.

## Renaming a part breaks the owner

Suppose you rename `criteria` to `measures`. Your extension is still well formed:

<!-- run -->
```sh
sed -i 's/^  criteria:/  measures:/; s/method, criteria,/method, measures,/' extensions/decisions/extension.yaml
flowkit validate extensions/decisions
```

<!-- output -->
```
valid: true
...
```

But the instance that replaced `criteria` no longer fits it, and it is disabled until its file is changed:

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?"}'
```

<!-- output -->
```
error:
  code: broken_instance
  message: 'choices is disabled: Skill decide does not use an assembly ''criteria''.'
...
```

`flowkit rules choices --check` shows the names that the skill uses now, and the owner writes `measures` instead. Nothing of the notes is lost:

<!-- run -->
```sh
sed -i 's/^      criteria:/      measures:/' choices/instance.yaml
flowkit rules choices --check
```

<!-- output -->
```
...
valid: true
problems: []
```

This happens at once because the project reads your folder. In a project with an installed version nothing breaks by itself: `flowkit upgrade` to the version with the new name is refused with `upgrade_failed`, and the instance goes on with the old one until its owner adapts the file.

So treat a renamed or removed assembly like a removed field of a contract: a breaking change that goes into a [new version](publish-extension.md) with a word to the owners. A changed text under a kept name does not break anything; `flowkit upgrade` lists the replaced parts that changed between the two versions, so that the owner can compare them ([upgrading](../contracts/upgrading-extensions.md)).

A misspelled placeholder, in contrast, is found before anybody uses the extension:

<!-- run: fails -->
```sh
sed -i 's/{{task.question}}/{{task.qestion}}/' extensions/decisions/extension.yaml
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: invalid_template
  message: 'skill decide instructions: answer uses ''task.qestion'', which the contract does not declare.'
...
```
