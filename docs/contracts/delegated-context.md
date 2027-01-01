# Which texts does an executor in another session get?

A session that opens an assignment made for it has seen nothing of what its caller has seen. So `flowkit open --assignment <id>` gives it everything the skill needs in one answer: the texts that the skill names for this case, the project of the caller, the skill with its brief and all rules that apply, the instructions of the assignment, and what to do with the result. It does not give the overview of the project or the conversation of the caller.

Who may open an assignment and what happens to the result is in [What does an assignment guarantee to its owner and its executor?](assignments.md). The texts of a skill that a session opens for itself are in [What does an agent get when it opens a skill?](skill-text.md).

## An example

The instance `robotics` works on a repository in `code` and hands the reading of a chapter to a subagent. The instance `robotics.reading` has a rule for all its skills and one for `read`:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
mkdir code
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
printf 'project: {code: ../code}\n' >> robotics/instance.yaml
-->

<!-- run -->
```sh
cat >> robotics/reading/instance.yaml <<'END'
rules: Числа всегда с единицами измерения.
skills:
  read: {add: Назови страницу каждой цитаты.}
END
flowkit assignments.create robotics.reading.read --from robotics --delegate --request-id chapter-5 \
  --inputs '{source: "Глава 5 учебника", question: "Когда фильтр расходится?"}' \
  --instructions "Не больше страницы." | sed -n 's/^id: //p' > ~/id
flowkit --session worker open --assignment $(cat ~/id) > opened.md
grep '^##* ' opened.md
```

<!-- output -->
```
# Working with FlowKit
## What you decide
## What you answer
# Reading list
## The project of the caller
# robotics.reading.read
## Brief
## Inputs
# What to read and what for.
## Outputs
# What reading gave.
## Instructions
### From the extension `reading-list`
## The brief
# Read a source
## Form of a summary
## Writing a note
### Rules of the instance `robotics.reading`
### From the assignment
## operation.next · `call robotics.reading next`
### Inputs
# Nothing has to be passed.
### Outputs
## Assignment
```

`grep` left only the headings; `# What to read and what for.` and the like are the first lines of contract files. The end of the answer, from the rules on, reads:

<!-- run -->
```sh
sed -n '/^### Rules of/,/^## operation/p' opened.md
```

<!-- output -->
```
### Rules of the instance `robotics.reading`

Числа всегда с единицами измерения.

Назови страницу каждой цитаты.

### From the assignment

Не больше страницы.

## operation.next · `call robotics.reading next`
```

## The parts and their order

| Part | Content | Present |
|---|---|---|
| Context of the skill | The texts under `delegation.context` of the skill, in their order. Here the introduction to FlowKit, the rules of behaviour of Core and the general text of the extension | When the skill declares it |
| `## The project of the caller` | Paths of the code, the documentation and the repository rules that the caller works on | When there is a calling instance and it has such facts |
| `# <address>` | The description of the skill | Always |
| `## Brief` | The values, by origin: from the caller, filled by FlowKit, settings. `call.mode` is `agent` | Always |
| `## Inputs`, `## Outputs` | Both contracts | Always |
| `## Instructions` | The sentence which text wins, then the layers below | Always |
| `## use.<name>` | Other skills that this one may call | When there are any |
| `## operation.<name>` | Operations with their contracts | When there are any |
| `## Work` | The record of the work | When the assignment names one |
| `## Assignment` | Id, status, an open `problem`, the attached files, and which command comes next | Always |

The layers of the instructions go from the general to the special, and the later one wins:

1. `### From the extension` – the instructions of the skill, with replacements by the instance.
2. `### From the calling skill` – what the route adds, when the assignment names a [route](skill-text.md) instead of a plain skill.
3. `### Rules of the instance` – the rules for all skills of the instance and those for this skill.
4. `### From the assignment` – the text of `--instructions`.

**Who the caller is.** The route in the address decides: a route that leaves an instance has that instance as the caller. Without a route it is the instance given with `--from`. Without both there is no caller and no such section. The facts are those of the caller, not of the instance of the skill: the subagent above reads a chapter for the project in `code`, which `robotics.reading` knows nothing about.

## What the executor does not get

- **The entries**: the overview of instances, the description of the project and of the instance, the folders, the list of skills, the list of works. The executor has one job and an address for it.
- **What its caller knows**: the conversation, the instructions of the calling skill, the result of earlier steps. What it needs of that belongs into the brief or into `--instructions`.
- **The content of the repository rules** of the caller. It gets their path, and its environment may load them by itself.
- **What the instance of the skill works on**: its own facts and its own repository rules. A skill that needs them names `project.code`, `project.docs` or `project.rules` under `delegation.context` ([What may stand in extension.yaml?](extension-yaml.md)).

An author of an extension closes the most common gap with `delegation.context`: a text that the skill relies on, but that stands in the overview of the instance, is named there ([How does one skill call another?](../scenarios/call-another-skill.md)). Without such a declaration the executor gets only the skill, without a word about FlowKit itself. A skill that is made to be delegated should name at least `core.flowkit` and `core.behaviour`, as `read` in the example does.

These texts may use the placeholders of the brief and show parts of the state of their instance with `state_fields`. A text that a route adds cannot do the latter, because the state is private to the extension of the calling skill: an extension with such a text is refused with `invalid_assembly`.

## Nothing is given twice

A subagent often opens more than its assignment. FlowKit remembers what each session has received ([How does FlowKit avoid telling a session the same twice?](delivery.md)) and treats a text as the same wherever it stands: a text of `delegation.context` that is also a section of an overview counts as that section, and so do the rules of the instance.

Opening the same assignment again leaves out those texts, and always repeats the skill, because it was asked for:

<!-- run -->
```sh
flowkit --session worker open --assignment $(cat ~/id) | grep '^##* ' | head -5
```

<!-- output -->
```
## The project of the caller
# robotics.reading.read
## Brief
## Inputs
# What to read and what for.
```

It works the other way round as well: when the subagent opens the project afterwards, the texts of Core are not repeated, and when it had opened the project first, the assignment leaves them out. `--full` repeats everything, `flowkit reset` makes FlowKit forget what the session has received; both are for a session that lost its context.

Texts count as received only when the answer really arrived. An answer that failed on the way is given again.

## When the answer is too large

With `--budget` sections that do not fit are left out and named, the texts of `delegation.context` before the skill itself ([What happens when an answer of open is too large?](answer-size.md)). If the skill does not fit, or `--limit-bytes` is exceeded, the assignment is not claimed: a subagent without its instructions must not block it for one that could work.

## The owner opens its own assignment

An assignment without `--delegate` and `--child-session` is executed by the session that created it. That session has its overviews already, so it gets the ordinary answer for a skill: the entries it lacks, then the skill, with `mode: agent`, the instructions and the section `## Assignment`.

## A subagent that opens without an assignment

A subagent has a session of its own, so its plain `flowkit open` is answered like that of any new session: with the overview of the project. Which project that is, the plugins decide when the subagent starts. They bind it to the project of its parent, also when the subagent runs in another folder, and never to a second project whose folder it happens to be in.

At its start a subagent gets no overview, only a short message: which project FlowKit serves here, which key it uses, and how an assignment or a skill named in its task is opened. Most subagents have a job that needs nothing of FlowKit, and an overview would only cost them context. How far this works in each environment is in [What works by itself in Claude Code, in Codex and in a shell?](environments.md); without a plugin the subagent has to pass `--session` with a key of its own, and `--root` when it runs outside the project.
