# How do I change how an extension behaves in one instance?

A value the author of the extension left open is a setting: `flowkit settings <instance> <name> <value>`. Everything else goes into the `instance.yaml` of the instance: your own rules, additions to a skill, another text for a named part of it, a skill switched off. Check the file with `flowkit rules <instance> --check`. The extension itself is not touched, and other instances of it behave as before.

The participant is you, usually asking an agent; the agent changes these things only after you agreed. The goal: the reading list `robotics.reading`, connected from the example extension `reading-list`, writes short summaries in Russian with page numbers, and nobody frames briefs there. The starting state: the instance as `connect` created it.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
-->

## Set a setting

<!-- run -->
```sh
flowkit settings robotics.reading
flowkit settings robotics.reading length short
```

<!-- output -->
```
address: robotics.reading
settings:
  length:
    defaults:
      read: normal
address: robotics.reading
settings:
  length:
    value: short
    defaults:
      read: normal
```

The first call lists the settings and the default each skill has; the second stores a value. It is written into `instance.yaml`, comments in that file stay, and every skill that declares the setting gets it.

A name no skill declares is refused with `unknown_setting`, which lists the known ones, and a value the setting does not allow with `schema_validation`:

<!-- run: fails -->
```sh
flowkit settings robotics.reading length huge
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'setting length: ''huge'' is not one of [''short'', ''normal'', ''long'']'
...
```

## Write the rest into instance.yaml

You or the agent edit the file as any file:

<!-- file: robotics/reading/instance.yaml -->
```yaml
format: 1
extension: reading-list
description: Что прочитать по робототехнике
rules: Пиши конспекты по-русски.
settings:
  length: short
skills:
  read:
    add: Указывай страницу для каждой цифры.
    replace:
      summary_form: {text: "Три предложения: ответ, основание, чего не хватает."}
  frame: false
```

| Line | Effect |
|---|---|
| `rules` | A rule for every skill. It stands in the entry of the instance, which a session gets with the first skill it opens there |
| `skills.read.add` | A rule only for the skill `read`. It stands at the end of its instructions |
| `skills.read.replace` | Another text in place of a named part of the instructions of `read` |
| `skills.frame: false` | The skill `frame` cannot be opened here |

The file can also attach a skill of another extension, switch a part of the state off, add note types and choose which other extensions are visible: [all fields](../contracts/instance-yaml.md).

The names that `replace` accepts are the parts the skill is assembled from. A wrong name is reported with the list of them.

## Check and see the effect

<!-- run -->
```sh
flowkit rules robotics.reading --check
flowkit rules robotics.reading
```

<!-- output -->
```
instance: robotics.reading
file: /home/you/wiki/robotics/reading/instance.yaml
valid: true
problems: []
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

`--check` lists everything that is wrong in the file. Without it `rules` shows what is in effect and where each part comes from: `instance.yaml`, `extension`, or `default` when neither says anything.

The change holds from the next time a skill or the instance is opened. An agent that opened them before opens them again to get the new texts. An [assignment](hand-work-to-subagent.md) that was created before cannot be carried out any more (`assignment_changed`); create a new one.

<!-- run -->
```sh
flowkit open robotics.reading | sed -n '/^## Rules of/,/^## Folders/p'
```

<!-- output -->
```
## Rules of `robotics.reading`

Пиши конспекты по-русски.

## Folders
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
...
```

The goal is reached: `flowkit open robotics.reading.read` now gives instructions with the short length, with your sentence in place of the old form of a summary, and with your rule about page numbers at the end. The rule about the language stands in the entry above.

## If the file is wrong

The same file with the name of the replaced part misspelled. The whole instance is switched off until the file is valid, so that no agent works by half of your rules:

<!-- run -->
```sh
sed -i 's/summary_form:/sumary_form:/' robotics/reading/instance.yaml
flowkit rules robotics.reading --check
```

<!-- output -->
```
...
valid: false
problems:
- code: invalid_replacement
  message: Skill read does not use an assembly 'sumary_form'.
  details:
    field: skills read replace
    assembly: sumary_form
    used:
    - core.framing
    - core.write_note
    - read
    - summary_form
```

<!-- run: fails -->
```sh
flowkit open robotics.reading
```

<!-- output -->
```
error:
  code: broken_instance
  message: 'robotics.reading is disabled: Skill read does not use an assembly ''sumary_form''.'
...
```

Nothing is lost: notes, map and state are not touched, the other instances work, and `flowkit status` lists this one under `broken` with the reason. Correct the file and it is back:

<!-- run -->
```sh
sed -i 's/sumary_form:/summary_form:/' robotics/reading/instance.yaml
flowkit rules robotics.reading --check
```

<!-- output -->
```
...
valid: true
problems: []
```

To take a setting back, remove it; the default of the extension applies again:

<!-- run -->
```sh
flowkit settings robotics.reading length --unset
```

<!-- output -->
```
address: robotics.reading
settings:
  length:
    defaults:
      read: normal
```

## What an instance cannot change

What a skill takes and returns, the meaning of types and relations, and the code of operations stay as the extension has them. That is why a skill is the same for everyone who calls it. When texts disagree, the later one wins: the instructions of the extension, then those of the calling skill, then the rules of the instance and of its repository, then the instructions of one assignment ([which text wins](../contracts/local-rules.md)).

Rules can also move the line between what an agent does by itself and what it asks, for example `rules: Закрывать работы только после моего согласия.` They cannot give away [what only a person may approve](../concepts/who-decides.md). Rules of an instance do not reach the instances [nested in its folder](../concepts/nested-instance.md).
