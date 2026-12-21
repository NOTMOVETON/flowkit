# Minimal package: Check a reading note

One `check-excerpt` skill serves two projects: `reading-print` and `reading-ebook`. Both check whether another reader can find a passage and distinguish the quotation from the reader's conclusion. How to locate a passage in an edition is a project rule, not a package mode. The template variants differ only in whether checked notes are kept in the material map.

## Build the package

You need FlowKit CLI 0.8.2 with bundled `core@0.3.9`, and `python3` with PyYAML to read the receipt in the last block. Run the Bash blocks in order in the same shell. The first block creates a temporary directory with separate, sibling directories for the package, workspace, and projects.

```bash
set -euo pipefail
cd "$(mktemp -d)"
mkdir -p reading-notes/skills/check-excerpt reading-notes/templates/project projects

cat > reading-notes/extension.yaml <<'YAML'
id: reading-notes
version: '1.0.0'
dependencies: [core@0.3.9]
process: process.yaml
processes:
  check-excerpt:
    when: A reader wants to check a passage before sharing it.
    input: The edition, the location required by the project rule, the quotation, and the reader's conclusion.
    method: Use the check-excerpt skill with this project's rule for locating a passage.
    result: A reference that lets another reader find the passage, with the quotation and the reader's conclusion labeled separately.
    stop: Stop when both checks pass. If a required input is missing, name it and stop without guessing.
context:
  views:
    entry:
      render:
        data: {skills: '$process.skills'}
        template: 'pkg:core@0.3.9/templates/skill-catalog.md'
project_templates:
  reading:
    description: Check passages without registering notes.
    language_question: What language should the project use for responses and new materials?
    config: [templates/project/context.yaml]
    files:
      locator.md:
        source: templates/project/locator.md
        description: The rule for locating a passage in an edition. Specify how to find the passage and keep the language rule.
  reading-with-notes:
    description: Check passages and register selected results as notes.
    language_question: What language should the project use for responses and new materials?
    config: [templates/project/context.yaml, templates/project/notes.yaml]
    files:
      locator.md:
        source: templates/project/locator.md
        description: The rule for locating a passage in an edition. Specify how to find the passage and keep the language rule.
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
      types: {core.note@0.3.9: {}}
YAML

cat > reading-notes/templates/project/locator.md <<'MARKDOWN'
# Citation rule for {{project}}

Language for responses and new materials: {{language}}.

Specify what location information will help another reader find the passage.
MARKDOWN

cat > reading-notes/process.yaml <<'YAML'
skills:
  check-excerpt:
    source: skills/check-excerpt/SKILL.md
    views:
      header:
        render:
          data: {skills: '$skill.metadata'}
          template: 'pkg:core@0.3.9/templates/skill-catalog.md'
      brief:
        text: Provide the edition, location, quotation, and conclusion. Return the reference and label the quotation and conclusion separately. If a required input is missing, name it and stop.
      full:
        assembly: [contract, locator, steps]
        contract: {include: 'skill:/brief'}
        locator: {include: 'context:project/locator'}
        steps: {file: 'skill:/source#/body'}
YAML

cat > reading-notes/skills/check-excerpt/SKILL.md <<'MARKDOWN'
---
name: check-excerpt
description: Checks whether another reader can find the passage and tell the author's words apart from the reader's conclusion.
---

Check the edition and location against the project rule. If a required input is missing, name it and stop. Do not reuse location information from another edition or save an unverified result.

Respond in the project's chosen language. Return the reference to the passage, the author's words (the supplied quotation), and the reader's conclusion (the supplied conclusion) separately. For an English response, use the labels “Reference,” “Author,” and “Reader.” Do not claim to have checked a source you have not seen.
MARKDOWN
```

Both variants create `locator.md` in the project root. The `context.yaml` fragment exposes it as the `locator` view, so both the language and the location rule are available in the project context and in the full skill instructions. Only `reading-with-notes` includes `notes.yaml`, which declares the `map.yaml` map and the `notes` role. The CLI creates an empty map but no notes. No work tree or plan is needed here.

## Create, customize, and register the projects

In this example, the print reader wants to save notes and the ebook reader does not. Either variant works with either edition. After `project templates`, the agent takes the question from the selected variant and asks the user if the answer is not already known. Here, both projects have chosen English. In actual use, replace `English` with the agreed language. For an older variant without a language question, omit `--language`.

```bash
flowkit init ./workspace
flowkit --workspace ./workspace install ./reading-notes
flowkit --workspace ./workspace project templates reading-notes@1.0.0
flowkit --workspace ./workspace project create reading-notes@1.0.0 reading-with-notes reading-print ./projects/print --language English
flowkit --workspace ./workspace project create reading-notes@1.0.0 reading reading-ebook ./projects/ebook --language English

test -f projects/print/map.yaml
test ! -e projects/ebook/map.yaml

set_locator() {
  local path=$1 id=$2 rule=$3 locator=$4
  local prompt='Specify what location information will help another reader find the passage.'
  local language_rule='Language for responses and new materials: English.'
  local text
  text=$(<"$path/locator.md")
  [[ $text == *"# Citation rule for $id"* && $text == *"$language_rule"* && $text == *"$prompt"* ]]
  printf '%s\n' "${text/"$prompt"/"$rule"}" > "$path/locator.md"
  printf '\nsettings:\n  check-excerpt:\n    input: The edition, %s, the quotation, and the conclusion drawn by the reader.\n' "$locator" >> "$path/instance.yaml"
}
set_locator projects/print reading-print 'Give the page number in the print edition.' 'the page number in the print edition'
set_locator projects/ebook reading-ebook 'Give the chapter and section title, not a page number.' 'the chapter and section title'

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

The function replaces only the prompt line in `locator.md` and preserves the generated project ID and language. The `settings.check-excerpt` addition changes only the process `input`. Compare the output: both projects offer the same skill and `brief`, but `processes`, the `locator` view, and the full instructions ask for a page number for the print edition or a chapter and section title for the ebook. Both projects show English in `locator`.

Try the fictional *Harbor Log*. Quotation: “The east gate opens at dawn.” Reader's conclusion: “I think arrival times are scheduled in advance.” For the print project, provide the 2020 print edition and page 12. Expect “Reference: Harbor Log, 2020 print edition, p. 12” and separate lines labeled “Author” and “Reader.” For the ebook project, provide the 2021 ebook edition and “chapter 2, ‘Arrivals’ section.” Expect the same order, with the location for that edition. If you give the ebook project only page 12 instead of the chapter and section, the required location is missing. The worker should name it and stop without guessing or saving a note. Verify this with a worker: showing the instructions does not prove the response is correct.

## Optional: Save the result for the print edition

The print project's template has already created the map and enabled `core.note@0.3.9` from the dependency. First open the path with `material open`, then write and save the file. This block saves a ready-made fictional result regardless of whether you ran the example manually with a worker.

```bash
session=$(flowkit --workspace ./workspace --format yaml session open reading-print |
  python3 -c 'import sys, yaml; print(yaml.safe_load(sys.stdin)["result"]["session"])')
flowkit --workspace ./workspace material open reading-print notes/east-gate.md --session "$session"
mkdir -p projects/print/notes
cat > projects/print/notes/east-gate.md <<'MARKDOWN'
# The east gate

Reference: Harbor Log, 2020 print edition, p. 12
Author: “The east gate opens at dawn.”
Reader: I think arrival times are scheduled in advance.
MARKDOWN
flowkit --workspace ./workspace material save reading-print notes/east-gate.md --session "$session"
```

Expect a new revision `ID@1`, the path `notes/east-gate.md`, and map revision `2`. Keep the exact reference from the receipt. The file itself is ordinary Markdown: do not put the ID, version, type, or acceptance marker in it. Saving does not mean a person has accepted the result.
