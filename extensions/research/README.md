# Research · `research@0.7.3`

An English-language extension for FlowKit 0.8.2 with `core@0.3.9`, which `init` installs. The `investigate` profile answers a bounded question and returns exact versions of the evidence. `inspect-source` checks a source, `prototype` runs an isolated experiment, and `synthesize` compares observations. You can read the skills separately; opening a session does not start an investigation.

## Create a laboratory

Run this in Bash from the package root. The example uses a separate workspace and a new project directory.

```bash
demo="$(mktemp -d)"
flowkit init "$demo/workspace"
fk() { flowkit --workspace "$demo/workspace" "$@"; }
fk install "$PWD"
fk project templates research@0.7.3
fk project create research@0.7.3 laboratory lab "$demo/lab" --language English
# If needed, clarify the owner's conditions in "$demo/lab/method.md".
fk register "$demo/lab"
```

If you already have a workspace, skip `init` and use its path. The `laboratory` template defines where to store observations and reports. `project create` reads the installed snapshot, fills in the ID in `AGENTS.md`, and creates `instance.yaml`, `map.yaml`, and `work/tree.yaml`. The laboratory owns `method.md`: use it to specify which data, environments, and experimental conditions are allowed. The assignment determines the publication destination. In the template, the `observations` role accepts `research.observation@0.7.3` in `observations/`, and the `reports` role accepts `research.report@0.7.3` in `reports/`. `placement context` shows the rules and template for each type; the project template does not create these materials.

## Example: compare the results for `ORWELL` and `Orwell`

```bash
fk processes lab
fk skill children lab investigate
fk skill view lab investigate contract
fk session open lab --skill investigate
```

Save the session key (`Session` in the response) in `SESSION`. Create an assignment with five inputs. The catalog contains only two records, and the application is not being tested.

```bash
cat > "$demo/question.yaml" <<'YAML'
name: comparison
title: Compare the results for ORWELL and Orwell
current_state: The question, data, and criterion are ready for a check in the model.
assignment:
  skill: investigate
  inputs:
    question: {text: 'Do ORWELL and Orwell return the same results?'}
    scope: {text: 'Local model only, not the live library application.'}
    sources: {text: 'Orwell → book-1; Wells → book-2.'}
    criterion: {text: 'Each query returns book-1 as its only result.'}
    destination:
      data: {instance: lab, path: reports/comparison.md, type: research.report@0.7.3}
  result: The model result, its limits, and exact versions of the report and observation.
  return: Return the instance, path, and ID@VERSION of each saved material.
YAML
fk work create lab --id comparison --input-file "$demo/question.yaml" --session "$SESSION"
fk work instructions lab comparison --session "$SESSION"
fk work start lab comparison --session "$SESSION"
fk skill view lab investigate.prototype contract
fk skill instructions lab investigate.prototype --pointer /task
python3 - <<'PY'
catalog = [('Orwell', 'book-1'), ('Wells', 'book-2')]
for query in ('ORWELL', 'Orwell'):
    print(query, [book for name, book in catalog if name.casefold() == query.casefold()])
PY
```

The expected output is `ORWELL ['book-1']` and `Orwell ['book-1']`. This is evidence about two queries in a model that uses `casefold()`, not a check of the live library application. Record the actual outcome after running the experiment.

```bash
fk placement context lab --role observations --type research.observation@0.7.3
fk material open lab observations/casefold.md --session "$SESSION"
mkdir -p "$demo/lab/observations"
cat > "$demo/lab/observations/casefold.md" <<'MD'
# Model results for two case variants of the surname

Dataset: `Orwell → book-1; Wells → book-2`. In Python 3, keep the records
for which `name.casefold() == query.casefold()`.

`ORWELL` returned `['book-1']`, and `Orwell` returned `['book-1']`.
The experiment did not run in the library application.
MD
printf 'attributes: {origin: model}\n' > "$demo/observation.yaml"
fk material save lab observations/casefold.md --metadata-file "$demo/observation.yaml" --session "$SESSION"
```

From the save receipt, put the observation ID and version in `OBS_ID` and `OBS_VERSION`. Do not use a sample ID. Save the report with a relation to that exact version:

```bash
fk placement context lab --role reports --type research.report@0.7.3
fk material open lab reports/comparison.md --session "$SESSION"
mkdir -p "$demo/lab/reports"
cat > "$demo/lab/reports/comparison.md" <<MD
# ORWELL and Orwell found the same book in the model

On the two-record dataset, each query returned book-1 as its only result.
Observation $OBS_ID@$OBS_VERSION shows that the criterion was met.
To reproduce the result, apply casefold() to the query and surname before comparing them.
The result does not apply to the library application, other datasets, or other keyboard layouts.
MD
cat > "$demo/report.yaml" <<YAML
attributes: {evidence_origin: model}
relations:
  - relation: core.based_on@0.3.0
    target: {kind: note, id: '$OBS_ID', version: $OBS_VERSION}
YAML
fk material save lab reports/comparison.md --metadata-file "$demo/report.yaml" --session "$SESSION"
```

From the last save receipt, put the report ID and version in `REPORT_ID` and `REPORT_VERSION`. If the check took place and the requester can access the addresses, return the answer and both exact versions in the work outcome:

```bash
cat > "$demo/answer.yaml" <<YAML
text: 'In the model, both queries found book-1; the application was not checked. In lab, see reports/comparison.md and observations/casefold.md.'
materials: ['$REPORT_ID@$REPORT_VERSION', '$OBS_ID@$OBS_VERSION']
YAML
fk close comparison --project lab --outcome-file "$demo/answer.yaml" --session "$SESSION"
```

To read the contents again, use `fk read lab ID@VERSION --session "$SESSION"`. To verify the version number, use the save receipt rather than rereading the material. Working files do not contain a metadata header. For work status, use `fk work overview lab` and `fk work show lab comparison` instead of reading the `format: 2` tree or the material map.

## What to give a separate investigator

If the same agent runs the experiment, the original assignment and the step's method are enough. When assigning separate work, use `skill view PROJECT PATH contract` for `investigate` or `prototype`, and `skill brief` for `inspect-source` or `synthesize`. Give the child assignment its concrete inputs at the full skill path and specify what to return; do not just point to the parent. Create the separate work item with `--parent WORK`. The investigator uses their own session key and `work instructions PROJECT CHILD --session KEY`. The CLI checks that the fields are present; the investigator checks that they are sufficient and compatible with the rules.

## Invoke the skill from another project

Connecting to the laboratory does not require the requesting project to use any particular package. The requesting project defines its own `baseline`, maps the chosen `connections` alias to a registered laboratory, and declares a skill use with `target: connection:ALIAS/investigate`. Find the full `PATH` with `flowkit skill children PROJECT PARENT_PATH`; read `flowkit skill view PROJECT PATH contract`. Save the assignment in the `PROJECT` tree with that path in `assignment.skill`. To read the full skill instructions, use `flowkit session open PROJECT --skill PATH`. For nested steps, use `skill children PROJECT PATH`: give `inspect-source`, `prototype`, and `synthesize` their own inputs and return requirements at their actual paths.

For an external assignment, the `baseline` and the ancestor path come from the **requesting project**. Its connection rules supplement the method. The laboratory's mandatory conditions come from its own `method.md` and apply to both local and external investigations, including all steps. If the laboratory's branch rules limit external assignments, put those rules in the laboratory's `method.md`, not in the requesting project's rules. Recheck them when the branch changes.

The requesting project does not become the default destination. For a saved assignment, the investigator opens a child session in `PROJECT`, reads `work instructions PROJECT WORK --session KEY`, and uses that session key for authorized actions at the agreed address (for example, `material open lab …` and `material save lab …`). The route does not grant access in the opposite direction or merge knowledge scopes. If the agreed destination does not accept the exact type or path, report the blocker instead of publishing elsewhere.
