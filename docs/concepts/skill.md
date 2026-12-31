# What is a skill, and what about it never changes?

A skill is what an agent opens to get one kind of result. It has a name, a description, the form of its input (the [brief](brief.md)), the form of its result and an instruction. The name, the input and the result are the same in every instance of an extension, so whoever calls the skill can rely on them. What happens in between, each instance may shape for itself.

An agent chooses a skill by its `description` alone. That is why a description names the result the skill gives ("Suggest a name for a thing, with the reason and the names that were rejected"), not the activity.

## Fixed outside, free inside

| An instance may | An instance may not |
|---|---|
| add a rule to the skill (`add`) | change the name of the skill |
| replace a named part of its instruction (`replace`) | change what it takes or returns |
| attach another skill at a step (`use`) | change the meaning of the types and relations it works with |
| set values for its settings | change the code of operations |
| switch it off | |

How each of these is written, and which text wins when two disagree, is in [local rules](../contracts/local-rules.md).

Two instances of one extension show the line. One of them adds a rule to `read`:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics
flowkit connect reading-list reading
flowkit connect reading-list robotics/reading
printf 'skills:\n  read:\n    add: Конспект пиши по-русски.\n' >> robotics/reading/instance.yaml
flowkit open robotics.reading.read --inputs '{source: dds}'
```

<!-- output -->
```
...
## Inputs
...
required: [source]
...
## Instructions
...
Конспект пиши по-русски.
...
```

The instructions of `robotics.reading.read` now have that line, under the rules of the instance, and those of `reading.read` do not. Both take a `source` and both return a `summary` and an `answer`: the contracts under `## Inputs` and `## Outputs` are the same text in both. A caller that hands work to "a reading skill" does not need to know which instance it talks to.

A switched-off skill is not a changed one: it is simply not there.

<!-- run: fails -->
```sh
printf 'skills:\n  read: false\n' >> reading/instance.yaml
flowkit open reading.read --inputs '{source: dds}'
```

<!-- output -->
```
error:
  code: skill_disabled
  message: The skill read is switched off in reading.
...
```

## Where one skill ends and another begins

The result decides. A skill that reads a source and returns a summary, and a request to compare three summaries, give different results: they are two skills. A summary for a quick decision and a summary for a study give the same kind of result in different situations: it is one skill, and the caller describes the situation in the brief. When a caller always needs something more, such as a field filled in or a rule of its own, it says so at the point of the call; the author of the called skill need not know who calls it.

The rule that the outside is fixed holds across the instances of one version. A new version of an extension may change what a skill takes or returns; `upgrade` moves all instances of a project at once.

## A process is not a thing of its own

FlowKit has skills and nothing above them that could be started or could be "at step 3". What looks like a process consists of

- the skills, one for each kind of result;
- what each needs as input, which is how one step depends on another: a review needs the thing to review;
- a text about their order, which an agent gets when it enters the instance.

Nothing forbids opening the skills in another order. Where the course of one job has to be remembered, that is a [work](work.md).

What an agent gets on opening a skill is in [the text of a skill](../contracts/skill-text.md).
