# Turn a practice into an extension

1. Understand the practice. Read the examples and notes the brief names. Then find out, from a person with at most three questions at a time, otherwise as stated assumptions:
   - what comes out of it, and how one tells a good result from a bad one;
   - what it starts from, and what usually is missing at the start;
   - where people decide, and what they look at when they do;
   - what goes wrong most often;
   - what has to be remembered between sessions.
2. Decide on the skills as described below. Show a person the list, one line for each skill with its result, before you write anything.
3. Run `flowkit new-extension <id> --description "<what it is for>"` from the project root. It creates the smallest valid extension in `extensions/<id>`. Use `--folder` for a different new project folder or `--check` to preview.
4. Write the parts in this order: `extension.yaml` with the skills, the contracts, the instructions. Add types, a layout, state and operations only when the practice cannot do without them.
5. Try it out as described at the end, and report.
