# Minimal package: check a reading note

One practice, one skill, two projects: check that another reader can find a passage and tell the author's statement from the reader's inference. The print and ebook projects share instructions but require different locators. Nothing starts a work item or saves a note just because the project is opened.

## Package and projects

Create these files in a disposable directory. Use FlowKit CLI 0.6.0 with the bundled default `core@0.3.5`.

`reading-notes/extension.yaml`

```yaml
id: reading-notes
version: '1.0.0'
dependencies: [core@0.3.5]
process: process.yaml
processes:
  check-excerpt:
    when: A reader wants to check an excerpt before sharing it.
    input: Edition, printed page number, excerpt and reader inference.
    method: Use the check-excerpt skill with this project's locator rule.
    result: A findable citation and separately labeled author statement and reader inference.
    stop: Stop when both checks pass, or name the missing input without guessing.
context:
  views:
    entry:
      render:
        data: {skills: '$process.skills'}
        template: 'pkg:core@0.3.5/templates/skill-catalog.md'
```

`reading-notes/process.yaml`

```yaml
skills:
  check-excerpt:
    source: skills/check-excerpt/SKILL.md
    views:
      header:
        render:
          data: {skills: '$skill.metadata'}
          template: 'pkg:core@0.3.5/templates/skill-catalog.md'
      brief:
        text: Give the edition, locator, excerpt and inference. Return a citation and two attributed statements, or identify the missing input.
      full:
        assembly: [contract, locator, steps]
        contract: {include: 'skill:/brief'}
        locator: {include: 'context:project/locator'}
        steps: {file: 'skill:/source#/body'}
```

`reading-notes/skills/check-excerpt/SKILL.md`

```markdown
---
name: check-excerpt
description: Check that a passage can be found and that its author's words are distinct from the reader's inference.
---

Check the edition and locator against the project rule. If a required input is missing, name it and stop; do not convert locators between editions. Otherwise return `Citation`, `Author` (the supplied quotation) and `Reader` (the supplied inference). Do not claim to have verified a source you have not seen.
```

`print/instance.yaml`

```yaml
id: reading-print
extension: reading-notes@1.0.0
context:
  views:
    locator: {text: Cite the printed page number.}
```

`ebook/instance.yaml`

```yaml
id: reading-ebook
extension: reading-notes@1.0.0
settings:
  check-excerpt:
    input: Edition, chapter and section title, excerpt and reader inference.
context:
  views:
    locator: {text: 'Cite the chapter and section title, not a page number.'}
```

`processes` in the manifest is the profile menu; `process.yaml` supplies the skill, not the profile. A direct patch under `settings.NAME` changes only the supplied fields of an existing profile. The other forms are `enabled: false` to hide an existing profile, `replace` with a complete description for an existing profile, or `add` with a complete description under a new name. Use each of those three forms alone. `review_required`, if present, is a Boolean rule, not evidence of review.

## Run the acceptance case

From the directory containing `reading-notes/`, `print/` and `ebook/`:

```bash
flowkit init ./workspace
flowkit --workspace ./workspace install ./reading-notes
flowkit --workspace ./workspace register ./print
flowkit --workspace ./workspace register ./ebook

for project in reading-print reading-ebook; do
  flowkit --workspace ./workspace context "$project"
  flowkit --workspace ./workspace processes "$project" check-excerpt
  flowkit --workspace ./workspace context "$project" --view locator
  flowkit --workspace ./workspace skill describe "$project" check-excerpt
  flowkit --workspace ./workspace session open "$project" --skill check-excerpt
done
```

Check init for `core@0.3.5` and install/register for `reading-notes@1.0.0`. Keep the print registration's `config_digest` if you will extend its configuration below. The entries should advertise the same skill and expose the process menu; follow the generated skill command and check that it names the project you selected. Both descriptions should give the same brief. The effective profile and the fresh full instructions must ask for a page only in print and a chapter and section title only in ebook.

Try the skill with a fictional *Harbor Log*: the excerpt is “The east gate opens at dawn.” The reader writes “I infer that arrivals are timed.” In print, with edition `print 2020` and page `12`, expect `Citation: Harbor Log, print 2020, p. 12`, the quotation under `Author`, and the inference under `Reader`. In ebook, with edition `ebook 2021` and `Chapter 2, Arrival`, expect the same attribution and the ebook locator instead. Now supply only page `12` to the ebook project: it should ask for the chapter and section title, not guess or save a result. Rendering alone does not prove that the agent followed the instruction; run these inputs separately and record what it actually returns.

## Optional: keep the successful print result

Only if the result should become a registered note, append this to `print/instance.yaml`. Reuse `core.note@0.3.3` from the core dependency chain; no custom type or work tree is needed.

```yaml
resources:
  material_map: map.yaml
  roles:
    notes:
      directory: notes
      types: {core.note@0.3.3: {}}
```

Create `print/map.yaml` once (do not reset an existing map):

```yaml
format_version: 2
revision: 1
files: []
```

Set `config_digest` to the digest from the first print registration, re-register, and open a print session. Use the returned `session` key as `session` below. Open before creating the file: FlowKit can infer the only allowed role and type from `notes/`.

```bash
flowkit --workspace ./workspace register ./print --expected-config "$config_digest"
flowkit --workspace ./workspace session open reading-print
```

```bash
flowkit --workspace ./workspace material open reading-print notes/east-gate.md --session "$session"
mkdir -p print/notes
cat > print/notes/east-gate.md <<'EOF'
# East gate

Citation: Harbor Log, print 2020, p. 12
Author: “The east gate opens at dawn.”
Reader: I infer that arrivals are timed.
EOF
flowkit --workspace ./workspace material save reading-print notes/east-gate.md --session "$session"
```

The save should report a new `ID@1`, path `notes/east-gate.md` and map revision `2`; keep the exact reference from that receipt. The file is plain Markdown, with no supplied ID, version, type or approval fields. Read the exact edition only if you need to inspect saved content, not to rediscover what the receipt already establishes.
