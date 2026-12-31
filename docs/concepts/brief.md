# What is a brief, and who fills which field of it?

A brief is the single input of a skill: one set of named fields that says what is to be done. Only its main field is required, such as `task` in the general brief of Core or `source` in the brief of a reading skill. Every other field is there for when somebody has something to say. Some fields the caller fills, some FlowKit fills, and some are settings that have a value already.

## Three kinds of fields

| Kind | Who fills it | May the caller change it |
|---|---|---|
| ordinary | the caller | yes |
| system | FlowKit | no |
| setting | the caller, else the instance, else the default of the extension | yes |

The caller is whoever opens the skill or hands it over: you, an agent or another skill. A system field is declared next to the others and marked with its source, which is a fact about the instance that does the work (`instance.*`), about the instance that asks for it (`caller.*`), the root of the project or the way of the call (`call.mode`). Only short values come this way, such as a folder or an address. Long texts that an agent needs are part of the instruction, not of the brief.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect reading-list reading
flowkit open reading.read --inputs '{source: dds, question: "Что влияет на задержку?"}'
```

<!-- output -->
```
...
## Brief
...
From the caller:
...
source: dds
question: Что влияет на задержку?
...
Filled by FlowKit:
...
folder: /home/you/wiki/reading
mode: human
...
Default settings of the extension:
...
length: normal
...
```

The agent sees where each value came from. A system field cannot be passed, not even with the right value:

<!-- run: fails -->
```sh
flowkit open reading.read --inputs '{source: dds, mode: agent}'
```

<!-- output -->
```
error:
  code: system_input
  message: 'reading.read inputs: FlowKit fills mode; do not pass them.'
...
```

A field that the brief does not have is refused, and so is a missing main field:

<!-- run: fails -->
```sh
flowkit open reading.read --inputs '{question: "Что влияет на задержку?"}'
```

<!-- output -->
```
error:
  code: schema_validation
...
```

In both cases nothing is opened; correct the fields and call again. When a source of a required system field has no value in this project, the refusal is `missing_system_value` and names the source. How fields are declared is in [contract files](../contracts/contract-files.md); how a setting is stored for an instance is in [adjust an instance](../scenarios/adjust-instance.md). A route from another skill may require more fields than the contract of the called skill; see [call another skill](../scenarios/call-another-skill.md).

## Filling the brief is a job of its own when the job is big

A skill `frame` gives the same brief, filled, without starting the job. It is for a short request that would be costly to get wrong: the agent looks up what can be looked up, asks only what would change the job, and shows you the brief. `ext:core.frame` does this for the general brief. An extension can have a `frame` of its own, whose result is described by the same contract as the input of the skill it prepares. The brief of a job that takes several sessions can be kept as a note among the materials of its [work](work.md) and refined there.

What an agent does with a brief that falls short depends on who sent it, and the field `mode` of the general brief tells it. Which way to take, to do the job at once or to frame it first, is decided by the instruction of the skill. Core has a text for this, `core.framing`, which a skill includes in its instruction:

- a short request of a person for a big job: say what is unclear and propose to frame it first; go on without that if they prefer;
- a job from another agent in an [assignment](assignment.md) (`mode: agent`): go on, fill the gaps with assumptions and state them in the result;
- a brief that cannot be carried out (the main field unclear, fields that contradict each other, a source missing): return it and name the field, what was expected, what was found and what to change.

The same text asks the agent to return the brief as it used it. This is advice to the agent, not a check. FlowKit checks the form of the fields, not whether they make sense.

## The brief comes back

Every result may carry `brief`, the brief that was actually used, `assumptions` and `open_questions`, in addition to what the skill returns. So whoever asked can see where the agent filled a gap, and what it left undecided.

The brief also is where the difference between two situations goes. The same result in another situation is the same [skill](skill.md) with another `context`; the field is free text, best kept in the order: the situation, what we see, what we expect, what was tried, and the history when the job continues an earlier one.
