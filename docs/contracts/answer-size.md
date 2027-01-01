# What happens when an answer of `open` is too large?

Without an argument nothing happens: `open` gives the whole answer, however long it is. A caller that has a limit chooses one of two arguments. `--limit-bytes <n>` is all or nothing: a longer answer is refused with `context_overflow`. `--budget <n>` gives as many whole sections as fit, from the first one on, and ends with a line that names what was left out and the call that gives it. FlowKit never cuts a section in the middle, because half a rule or half an instruction would mislead the reader who does not see the cut.

| | `--limit-bytes` | `--budget` |
|---|---|---|
| Counts | UTF-8 bytes | Characters as UTF-16 units; UTF-8 bytes with `--budget-unit bytes` |
| Smallest value | 1 | 1 |
| Answer is too large | Refused with `context_overflow` | Sections from the end are left out |
| Available for | `open` and `brief` | `open` |
| Meant for | A caller that can only use the complete text | A caller that passes on what fits, such as the hook of a plugin |

Both together are refused with `invalid_request`. `--budget-unit` without `--budget` has no effect.

Characters are UTF-16 units because the agent environments that limit a text count it so: a Cyrillic letter is one, most emoji are two. In bytes a Cyrillic letter counts two. The size is that of the finished text with the empty lines between the sections and the line break at its end.

## A budget keeps the beginning

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
-->

<!-- run -->
```sh
flowkit open --session small --budget 1900 | tail -1
flowkit open --session small --budget 1900 --json | grep -o '"delivered".*'
```

<!-- output -->
```
Left out because of the size limit: What you decide, Project, Instances. `open` without a budget gives them.
"delivered": ["context:core:0"], "omitted": ["context:core:1", "context:description", "context:instances"]}
```

The sections stand in the [order of their importance](entries.md), and the budget keeps an unbroken run from the first one. When a section does not fit, all that follow are left out too, even if a later one is short enough. So a reader knows that nothing is missing in front of what they see. The price: one very long section, for example long `instructions` in `flowkit.yaml`, also keeps out the list of instances behind it.

The last line counts too. It names at most 12 sections by their headings, each cut at 60 characters, and the number of the others as `and N more`. The call it gives is `open`, `open <address>` or `open` with the id of the assignment. The complete list of names is in the field `omitted` of the result; `delivered` and `omitted` together are all sections of the answer in order. An answer that fits completely has no such line and an empty `omitted`.

What was left out counts as not told. Only the sections in the text are [confirmed](delivery.md), so the others stand in the next `open` of this session that would hold them. Nothing that is told only once is used up by an answer that left it out.

## A skill is one section

The parts of a [skill](skill-text.md) are not divided. A budget gives the skill whole or not at all, while the entries in front of it are sections of their own.

<!-- run -->
```sh
flowkit open --session large > /dev/null
flowkit open robotics.reading.read --inputs '{source: "Статья об INA228"}' --session large --budget 3000 \
  | tail -1
```

<!-- output -->
```
Left out because of the size limit: robotics.reading.read. `open robotics.reading.read` without a budget gives them.
```

A skill that was left out was not opened. A work named with `--work` is not begun, and an assignment is not claimed, so another session can still take it. An assignment counts in the same way: the texts of entries that its executor gets first are sections of their own, the job itself is one.

The next call has more room without any change, because the entries that were given are left out as known. The line tells how to get the rest: the same call without a budget. The line names only the address; `--inputs` and `--work` have to be given again.

## When not even that fits

A budget too small for the line about what was left out is refused. `required` is the size of the shortest answer there could be:

<!-- run: fails -->
```sh
flowkit open --session tiny --budget 100
```

<!-- output -->
```
error:
  code: context_overflow
  message: Not even the list of what was left out fits into 100 characters.
  details:
    budget: 100
    unit: characters
    required: 131
```

## A limit refuses the whole

<!-- run: fails -->
```sh
flowkit open --session tiny --limit-bytes 1000
```

<!-- output -->
```
error:
  code: context_overflow
  message: The answer exceeds 1000 bytes at :context:core:0.
  details:
    source: :context:core:0
    required_bytes: 1492
    limit_bytes: 1000
```

`source` names the section at which the answer passed the limit, and `required_bytes` is the size up to this section, not that of the whole answer: FlowKit stops there. So `required_bytes` is a lower bound. To learn the full size, measure an answer without a limit. An answer of exactly `limit_bytes` is given.

`brief` knows only this kind of limit. With an assignment `--limit-bytes` works as with an address.

## What a refusal leaves unchanged

After `context_overflow` nothing counts as told, no work was begun and no assignment claimed. The same call may be repeated with another size. What opening does [besides giving the text](entries.md) has happened, however: the files were checked and moved ones followed in the map. The result of an operation that a change rule started during this check is kept and stands in the next entry.

## Who uses it

The plugins give the project entry with a budget when a session starts, because the environments pass on only a part of a longer text; [the limits of each environment](environments.md) are listed there. Tool calls and the command line set no budget by themselves. An environment that cuts a long tool result does this without FlowKit knowing it, so an agent there passes `budget` itself.

## How to detect a violation

For every budget from 1 up, one of two things is true: the call is refused with a `required` above the budget, or `text` is at most as large as the budget, begins with the complete sections named in `delivered`, and names or counts every section of `omitted` in its last line. It would be a violation if a section was given in part, if one was missing from both lists, or if a section of `omitted` did not come later in the same session.
