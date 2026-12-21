# Getting started with the project

From the workspace root, run `flowkit session open {{project}} --context`. From another directory, put `--workspace PATH` before `session`. Pass the returned key with `--session` on subsequent calls. Do not look for rules, plans, or assignments by scanning internal files.

Start with the current request. For an assigned work item, run `flowkit work instructions {{project}} WORK_ID`. If the user returns to a topic, find the unfinished result. Do not start another open task just because it appeared in the initial summary.

When first opening the project, use the project boundaries you have already been given. If you are unsure where the source code lives or who can make a decision, consult `flowkit skill instructions {{project}} initialize`. Ask only for information you need to complete the current assignment. Preserve existing local rules when adding to this file.
