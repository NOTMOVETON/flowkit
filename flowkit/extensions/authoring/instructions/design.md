## Cutting a practice into skills

- A different result is a different skill. The same result in another situation is the same skill with another `context`.
- A step nobody would ask for by itself is not a skill. It is a paragraph of the instructions.
- A method for writing the brief of a big skill is a `frame` skill. Its `outputs` and the `inputs` of the big skill name the same contract file.
- A skill named `initialize` is offered right after an instance is connected. Add one only if there is something to ask or to set up; `ext:core.initialize` covers the rest.

## Writing instructions

- Write to the agent that does the work: what to look at, how to decide, what to do when something is missing, how to check the result. Leave out what any capable agent does anyway.
- The skill does not know who calls it. What a caller wants differently belongs in the brief or in the rules of the caller.
- Give every part that a team may want to do its own way a name in `assemblies`, such as `style` or `delivery`. An instance can replace named parts and only those.
- Include texts of Core instead of repeating them: `core.framing` for skills with a big brief, `core.write_note` for skills that write notes.
- Name commands in the form `flowkit <command>`. Name no agent environment, model or tool.
