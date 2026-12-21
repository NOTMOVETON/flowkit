# Minimal package: check a reading note

One skill, `check-excerpt`, in two projects: `reading-print` and `reading-ebook`. Both check whether another reader can find a passage and distinguish quotation from inference. The locator is a local rule, not a package mode.

## Build the package

Use FlowKit CLI 0.7.0 with bundled `core@0.3.6` and `python3` with PyYAML for reading a receipt. Run all Bash blocks in order in the same shell. The commands make a disposable directory with the package, workspace and example projects as siblings.

```bash
set -euo pipefail
cd "$(mktemp -d)"
mkdir -p reading-notes/skills/check-excerpt reading-notes/templates/project projects

cat > reading-notes/extension.yaml <<'YAML'
id: reading-notes
version: '1.0.0'
dependencies: [core@0.3.6]
process: process.yaml
processes:
  check-excerpt:
    when: A reader wants to check an excerpt before sharing it.
    input: Edition, the project's locator, excerpt and reader inference.
    method: Use the check-excerpt skill with this project's locator rule.
    result: A findable citation and separately labeled author statement and reader inference.
    stop: Stop when both checks pass, or name the missing input without guessing.
context:
  views:
    entry:
      render:
        data: {skills: '$process.skills'}
        template: 'pkg:core@0.3.6/templates/skill-catalog.md'
project_templates:
  reading:
    description: Check excerpts without keeping registered notes.
    config: [templates/project/context.yaml]
    files:
      locator.md:
        source: templates/project/locator.md
        description: Citation rule for any edition. Replace the prompt with the locator the project requires.
  reading-with-notes:
    description: Check excerpts and keep selected results as registered notes.
    config: [templates/project/context.yaml, templates/project/notes.yaml]
    files:
      locator.md:
        source: templates/project/locator.md
        description: Citation rule for any edition. Replace the prompt with the locator the project requires.
YAML

cat > reading-notes/templates/project/context.yaml <<'YAML'
context:
  views:
    locator: {file: 'instance:/locator.md'}
YAML

cat > reading-notes/templates/project/notes.yaml <<'YAML'
resources:
  material_map: map.yaml
  roles:
    notes:
      directory: notes
      types: {core.note@0.3.3: {}}
YAML

cat > reading-notes/templates/project/locator.md <<'MARKDOWN'
# Citation rule for {{project}}

State the locator another reader must be given to find the passage.
MARKDOWN

cat > reading-notes/process.yaml <<'YAML'
skills:
  check-excerpt:
    source: skills/check-excerpt/SKILL.md
    views:
      header:
        render:
          data: {skills: '$skill.metadata'}
          template: 'pkg:core@0.3.6/templates/skill-catalog.md'
      brief:
        text: Give the edition, locator, excerpt and inference. Return a citation and two attributed statements, or identify the missing input.
      full:
        assembly: [contract, locator, steps]
        contract: {include: 'skill:/brief'}
        locator: {include: 'context:project/locator'}
        steps: {file: 'skill:/source#/body'}
YAML

cat > reading-notes/skills/check-excerpt/SKILL.md <<'MARKDOWN'
---
name: check-excerpt
description: Check that a passage can be found and that its author's words are distinct from the reader's inference.
---

Check the edition and locator against the project rule. If a required input is missing, name it and stop; do not convert locators between editions. Otherwise return `Citation`, `Author` (the supplied quotation) and `Reader` (the supplied inference). Do not claim to have verified a source you have not seen.
MARKDOWN
```

Both variants place `locator.md` at the project root and use `context.yaml` to expose it as the `locator` view. Choose the `notes.yaml` fragment through `reading-with-notes` only if results should be saved. It declares `map.yaml` at the project root and the `notes/` role; the CLI initializes the map, not any note. Neither variant needs tracked work or a roadmap.

## Create, clarify and register

Here the print reader chooses to keep notes; the ebook reader does not. Either edition could use either template. After creation, fill in each project's locator rule and match its process input to that rule before registering.

```bash
flowkit init ./workspace
flowkit --workspace ./workspace install ./reading-notes
flowkit --workspace ./workspace project templates reading-notes@1.0.0
flowkit --workspace ./workspace project create reading-notes@1.0.0 reading-with-notes reading-print ./projects/print
flowkit --workspace ./workspace project create reading-notes@1.0.0 reading reading-ebook ./projects/ebook

test -f projects/print/map.yaml
test ! -e projects/ebook/map.yaml

set_locator() {
  local path=$1 id=$2 rule=$3 locator=$4
  printf '# Citation rule for %s\n\n%s\n' "$id" "$rule" > "$path/locator.md"
  printf '\nsettings:\n  check-excerpt:\n    input: Edition, %s, excerpt and reader inference.\n' "$locator" >> "$path/instance.yaml"
}
set_locator projects/print reading-print 'Cite the printed page number.' 'printed page number'
set_locator projects/ebook reading-ebook 'Cite the chapter and section title, not a page number.' 'chapter and section title'

flowkit --workspace ./workspace register ./projects/print
flowkit --workspace ./workspace register ./projects/ebook

for project in reading-print reading-ebook; do
  flowkit --workspace ./workspace context "$project"
  flowkit --workspace ./workspace processes "$project" check-excerpt
  flowkit --workspace ./workspace context "$project" --view locator
  flowkit --workspace ./workspace skill describe "$project" check-excerpt
  flowkit --workspace ./workspace session open "$project" --skill check-excerpt
done
```

`processes` declares when a practice applies; `process.yaml` supplies the skill. The patch under `settings.check-excerpt` changes only `input` in each project. Check that the entries name the right projects and advertise the same skill and brief. The process input, locator view and full instructions should require the printed page in print and the chapter and section title in ebook.

Try a fictional *Harbor Log*: the excerpt is “The east gate opens at dawn.” The reader writes “I infer that arrivals are timed.” In print, supply `print 2020` and page `12`; expect `Citation: Harbor Log, print 2020, p. 12`, the quotation under `Author`, and the inference under `Reader`. In ebook, supply `ebook 2021` and `Chapter 2, Arrival`; expect the same attribution and the ebook locator instead. Supplying only page `12` to the ebook project should ask for the chapter and section title, not guess or save a result. Test these inputs with an executor; rendering alone does not prove that it followed the instructions.

## Optional: keep the successful print result

The print template already initialized the map and allowed `core.note@0.3.3` from the core dependency chain. Open the intended path before writing it. This block saves the fictional result above; it does not depend on a manual executor step.

```bash
session=$(flowkit --workspace ./workspace --format yaml session open reading-print |
  python3 -c 'import sys, yaml; print(yaml.safe_load(sys.stdin)["result"]["session"])')
flowkit --workspace ./workspace material open reading-print notes/east-gate.md --session "$session"
mkdir -p projects/print/notes
cat > projects/print/notes/east-gate.md <<'MARKDOWN'
# East gate

Citation: Harbor Log, print 2020, p. 12
Author: “The east gate opens at dawn.”
Reader: I infer that arrivals are timed.
MARKDOWN
flowkit --workspace ./workspace material save reading-print notes/east-gate.md --session "$session"
```

Expect a new `ID@1`, path `notes/east-gate.md` and map revision `2`; keep the exact reference from that receipt. The file is plain Markdown, without supplied identity, version, type or approval fields.
