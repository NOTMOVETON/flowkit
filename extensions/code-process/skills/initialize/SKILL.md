---
name: initialize
description: Set up and verify the entry point for a new or existing project
---

# Set up a working entry point for the project

Check the project goal against the available sources, current instructions, and registration (`flowkit instances`). If a checkout is within the assignment's scope, check its root, base revision, uncommitted changes, and normal entry point; perform only an authorized, safe check. In `project.md`, distinguish verified commands from suggestions. For multiple repositories, record the boundaries and details for each separately. Find out who owns the code and who publishes the project knowledge.

First distinguish three situations: the project does not exist yet, its files exist but it is not registered, or it is already registered. Match the ID to the path, not just to the directory name. If the proposed ID points to a different directory or the target directory already has its own configuration, show the owner both associations and ask which to keep. Do not select a new association just to fix a typo without approval.

## Before registration

For a new project, use `code-process@0.7.3` on `core@0.3.9` with FlowKit 0.8.2. Help is available before registration: `flowkit operations 'project create'` and `flowkit operations register`. From a different directory, put `--workspace WORKSPACE` before the command.

1. Open the description of the `development` variant with `flowkit project templates code-process@0.7.3`. If the language for responses and new project materials has not been agreed, ask the user the question from `language_question` once before creating the project and wait for an answer. Do not infer the language from these instructions or the user's first message, and do not ask again if the choice is already known.
2. Once an available `ID`, the path, and the language are agreed, pass the chosen language name or code to `--language`, for example `flowkit project create code-process@0.7.3 development ID PATH --language English`. The command creates author-maintained files, `instance.yaml`, and initial support resources, but does not register the project. Do not copy the configuration by hand or overwrite files to get around a path conflict.
3. Check `AGENTS.md` and `project.md` against the current rules and verify that `project.md` contains the agreed language. Keep only agreed, persistent settings in `implement.md`: models by role, the default requirement for independent review, and mandatory constraints. Do not turn one-off run parameters into project settings. Do not require roles to be populated with materials in advance.
4. Register the project with `flowkit register PATH`. For an already registered project, do not run `project create` again. Preserve its ID, work history, and settings outside the assignment. Register an agreed manifest change with `--expected-config DIGEST`, using the digest of the current registration.

## After registration

Open `flowkit session open ID --context` and use `--session` with the key from the response. Check the command in `AGENTS.md`, the “Development Boundaries” section, the language rule, and the available processes and plans. Do not ask again for information already obtained when opening the session. For any missing full procedure, consult `flowkit skill instructions ID initialize`.

Follow one route a new participant would take from the working directory to the project context. An open session does not mean the path into development is clear: the context should show where the rules apply, which checkout belongs to the assignment, and how to get the next instructions. If registration succeeded but there is no authorized repository check, report the working project entry point and the unverified code entry point separately; do not present one as proof of the other.

Tell the user the entry command, the chosen language, what you were able to verify, and the next available step. If instructions conflict or authorization is unclear, do not replace the configuration. Return what you verified and take the specific question to the owner.
