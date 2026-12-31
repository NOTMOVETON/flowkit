## Try it out

Run the commands from the project root.

1. `flowkit validate <folder>` checks the form: fields, files, contracts, placeholders, handlers. Fix the first error and repeat, because it reports one at a time.
2. Connect it in working mode, which reads the folder directly, so that every edit counts at once: `flowkit connect ./<folder> trial`. Use a scratch project if there is one; a person creates it with `flowkit init`. In a project that is in use, agree with the owner first and remove the trial afterwards: `flowkit disconnect trial`, delete the folder `trial`, and delete the entry with the id of the extension under `extensions` in `flowkit.yaml`.
3. `flowkit brief trial.<skill>` for every skill. Would a caller who sees only this know what to pass and what comes back?
4. `flowkit open trial.<skill> --inputs '<a real brief>'`. Read the answer as the agent that has to work by it, then do the work once on a real example. Correct the instructions where you had to guess.
5. If there are operations, a person runs `flowkit approve --path <folder>` once. Then call each with good inputs, with wrong ones, and twice with the same `--request-id`.
6. Try the likely wrong turn: a brief without the optional fields, and a request that belongs to a neighbouring skill.

Report the id and version, the folder, each skill with its result, what you ran and what you saw. Say plainly what was not tried. To go on using it in this project, connect it to its real folder in the same way. For use in other projects a person runs `flowkit install <folder>`.
