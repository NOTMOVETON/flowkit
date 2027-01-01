# Как передать исполнителю порядок работы вместе с навыком?

Перечислите нужные тексты в `delegation.context` навыка. Исполнитель [поручения](../concepts/assignment.md) не входил в ваш экземпляр, поэтому не получает `entry`: ему достаются навык, тексты из `delegation.context` и правила экземпляра.

## С чего начинаем

Навык `decide` расширения `decisions` имеет [маршрут к навыку чтения](call-another-skill.md). В его манифесте стоит `delegation: {context: [core.flowkit, core.behaviour, order]}`, а `order` — тот же текст, что служит `entry`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions
printf '# Decide\n\n1. Name the options.\n2. Compare them with evidence.\n3. Recommend one.\n' > extensions/decisions/instructions/decide.md
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
entry: order

assemblies:
  order: {text: "Collect questions first, then decide them one by one with the skill `decide`."}
  method: {file: instructions/decide.md}
  evidence: {text: "When a claim needs a source, hand the reading to `use.check`. Then decide."}
  before_reading: {text: "Write down the exact question before you hand over the reading."}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: [method, evidence]
    use:
      check:
        target: ext:reading-list.read
        required_inputs: [question]
        instructions: {text: "Read only what bears on the decision."}
        assemble: [before_reading]
    delegation: {context: [core.flowkit, core.behaviour, order]}
Y
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit install ~/flowkit/examples/extensions/reading-list
-->

## Что получает исполнитель

Агент, отдающий `decide` субагенту, создаёт поручение, а исполнитель открывает его:

<!-- run -->
```sh
id=$(flowkit assignments.create choices.decide --inputs '{task: "Какой DDS взять?"}' --request-id a1 --delegate --json | sed -E 's/.*"id": *"([0-9a-f]+)".*/\1/')
flowkit open --assignment $id --session subagent
```

<!-- output -->
```
# Working with FlowKit
...
## What you decide
...
Collect questions first, then decide them one by one with the skill `decide`.

# choices.decide
...
mode: agent
...
## use.check · `choices.decide.check`
...
```

`order` пришёл, потому что назван в `delegation.context`. Без этого поля исполнитель получил бы только навык и правила экземпляра и мог бы не знать, как работать с FlowKit.

Для навыка, который обычно отдают другим, пишите `delegation: {context: [core.flowkit, core.behaviour, <your order of work>]}`. Какие ещё тексты получает исполнитель, описано в [контексте поручения](../contracts/delegated-context.md).
