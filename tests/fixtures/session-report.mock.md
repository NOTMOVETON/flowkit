# Итог сессии · макет

Сценарий записан с тестовыми пакетами. Пути временного запуска приведены к каталогу примера. Разметка источников относится к отчёту. Блоки «Дословный stdout» показывают выдачу команды.

```text
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Сессия 4ad6f52ab1e845798f61fe4f024c1888 (alpha) ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
├── 1  flowkit session open alpha --context
├── 2  flowkit --format yaml work create alpha --id w1 --input-file blue-work.yaml
├── 3  flowkit work start alpha w1
├── 4  flowkit skill instructions alpha create-marker.marker --pointer /task
├── 5  flowkit --format yaml work create alpha --id w2 --parent w1 --input-file check-bytes.yaml
│   └── ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
│       ┃ Сессия 7ea1642aa52c46b9ab32f681de66852f (alpha) ┃
│       ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
│       ├── 5.1  flowkit session open alpha --skill create-marker.marker.inspect.check
│       ├── 5.2  flowkit work show alpha w2
│       ├── 5.3  flowkit work start alpha w2
│       ├── 5.4  flowkit skill instructions alpha create-marker.marker.inspect.check --pointer /task/body
│       ├── 5.5  flowkit skill brief alpha create-marker.marker.inspect.check.compare
│       │   └── ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
│       │       ┃ Сессия eb044c17d5b140399b71866cc8c79499 (alpha) ┃
│       │       ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
│       │       ├── 5.5.1  flowkit session open alpha --skill create-marker.marker.inspect.check.compare
│       │       └── 5.5.2  flowkit work show alpha w2
│       └── 5.6  flowkit close w2 --note 'Прочитаны четыре байта BLUE, значение совпало'
├── 6  flowkit work update alpha w1 --revision 2
├── 7  flowkit work show alpha w1
└── 8  flowkit work list alpha
```

## Указатель ответов

- alpha · [1](#call-1) → [2](#call-2) → [3](#call-3) → [4](#call-4) → [5](#call-5) → [6](#call-6) → [7](#call-7) → [8](#call-8)

- alpha · [5.1](#call-5.1) → [5.2](#call-5.2) → [5.3](#call-5.3) → [5.4](#call-5.4) → [5.5](#call-5.5) → [5.6](#call-5.6)

- alpha · [5.5.1](#call-5.5.1) → [5.5.2](#call-5.5.2)

<details open>
<summary>Сессия 4ad6f52ab1e845798f61fe4f024c1888 (alpha)</summary>

Исходный маршрут · mock-root → mock-branch → alpha

<a id="call-1"></a>

<details>
<summary>1 · flowkit session open alpha --context</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/extension`
- `instance:alpha/instance.yaml#/resources`

</details>

<details>
<summary>Полная инструкция с комментариями об источниках</summary>

````markdown
<!-- Шаблон и данные · pkg:core@0.3.0/templates/skill-catalog.md · pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/name · pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/description · pkg:core@0.3.0/process.yaml#/skills/flowkit -->
- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume saved work, coordinate an assigned collaborator, and read or publish exact material versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session 4ad6f52ab1e845798f61fe4f024c1888

<!-- Источник · pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/input/text -->
Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.

<!-- Источник · pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/output/text -->
Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.

<!-- Источник · pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/rules/text -->
Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое исполнение проверяются отдельно.
<!-- Источник · pkg:core@0.3.0/skills/flowkit/SKILL.md#/body -->

# Work with FlowKit

FlowKit delivers a project's declared instructions, assignments, and information in readable answers. It manages saved work, plans, and versioned materials while you carry out external work using your agent environment.

Find the workspace and instance specified by the user or handoff. Run from that workspace or put `--workspace PATH` before the command. `flowkit instances` lists registered IDs, exact packages, paths, and entry commands. Match the project before acting. `flowkit operations` lists public operations, and `flowkit operations NAME` and `flowkit COMMAND --help` show inputs and errors. Use the default readable output for ordinary work and global `--format yaml` when you need fields such as the session key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.

## Open the project and select the instruction

- Open a session with `flowkit session open PROJECT`. Read the project route, the FlowKit guide, the inherited space rules and the project baseline in the first reply. Add `--context` when you need the project entry, including navigation and current work. Pass the returned `--session KEY` on subsequent commands. `flowkit context PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION 'FILE#/POINTER'` reads an exact installed resource or assembly.
- `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header` describes a choice, `skill brief` gives its input and result, and `skill describe` reads both. Use the full path from the catalog, including any ancestor qualifier or connection aliases.
- A fresh executor reads the selected occurrence with `skill instructions PROJECT OCCURRENCE`. A named part such as `--pointer /task` is available when declared by the extension. Read a tracked assignment by its work ID; use the relevant occurrence to obtain the method.
- Check the active work tree on entry. If the person says “continue” without specifying a branch, name the concrete remaining questions and ask which to resume.

## Keep a work tree

Create a work item when its question or outcome needs to be tracked independently. Give it a meaningful title and a one-line situation. Store the main question, description, and ordered questions when known. One conversation can contribute to several items; a work item can use several skills.

```bash
flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates are available"
flowkit work show PROJECT WORK
flowkit work start PROJECT WORK --note "Comparing update times"
flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation "Sample is ready"
flowkit work history PROJECT WORK
```

Read the returned short ID before referring to an item. Use `work update PROJECT WORK --revision N --situation "…"` to save a new observation, and `--questions` to replace the ordered list. Inspect `flowkit operations work.update` for the available fields. For projects with multiple agents, repeat an interrupted request with its original request ID; resolve a stale revision by reading the changed item before writing.

## Handoff and completion

Ask the authorized harness to launch the worker and give it the workspace, project, work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected full skill. A nested worker uses its immediate parent’s keys, the same source project and its own occurrence. Each worker uses its new session key on subsequent calls. A work item's parent and a session's parent describe independent relationships.

An active tree includes completed or cancelled children of open branches. An item has four statuses: open, in progress, done, or cancelled. Waiting for evidence or review is a situation on an in-progress item. Record the actual result with `flowkit close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children before closing their parent. Read finished roots with `work list PROJECT --all` or read an exact work ID. The work history preserves earlier situations.

Read the task-specific acceptance rules before closing. A code slice can explicitly require a human decision or permit completion after the agent's checks. When review was requested, keep the slice in progress and record what the human reviewed. Link published results by exact material reference.

## Read and deliver materials

Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources and relationships. Core supplies `core.note` and six directed relations. Domain types and their required properties come from installed packages. Read the selected type and relation rules and cite the precise version actually used. For each publication, request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role, template if supplied, and `map_revision` with `place … --map-revision N`. Attach the exact published reference to the work item and record its outcome. `material move` preserves identity, `material rename` publishes a new revision, and `material lineage` records split, merge or replacement. Forward the returned exact reference.

## Change a package selection or update the CLI

- Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact snapshots available. The project keeps its current selection until an upgrade is applied.
- Preview the exact `FROM` and `TO` packages and selected instances with `upgrade preview`. Read affected projects, preserved references, conflicts and any saved work that would lose its bindings. Pass the returned digest and the same inputs to `upgrade apply`. Keep the receipt for a verified return to the previous selection.
- For a new CLI binary, verify the exact artifact from an isolated environment and use `workspace inspect`. When the output identifies a supported legacy schema, stop using the older executable for that workspace and use `workspace adopt --expected-schema DIGEST`. Read the verified backup path and digest before operating on the adapted workspace.

## Set up a workspace or inspect history

`init DIR` creates a workspace with the declared built-in releases and reports the recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR` for a prepared instance. Re-register changed configuration with `--expected-config DIGEST`. Move an instance explicitly with `instance move` and its current digest. Build or edit the needed files in the local environment.

Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan DIGEST` to apply it. Use `--recursive` on both commands to select the project and its registered descendants. Normal FlowKit skill lookups remain available for the whole declared catalog.

`diagnostic report SESSION --output FILE` retrieves recorded commands, outputs, sources and historical snapshots. Use it when the user requests evidence of what FlowKit delivered or committed. For ordinary work, return the outcome, exact result reference, and any unresolved condition.

- [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff and completion examples.
- [Workspace and instruction routes](references/workspaces.md) covers setup, address selection, ancestry and recorded sessions.
- [Materials and publication](references/materials.md) covers exact references, relations, placement and compound completion.
- [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback receipt, compatibility check and backup.

<!-- Источник · instance:mock-root/project/shared.md -->
ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.

<!-- Источник · instance:mock-branch/project/shared.md -->
BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.

<!-- Источник · instance:alpha/project/project.md -->
ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную запись.

<!-- Источник · instance:alpha/project/style.md -->
ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.

<!-- Источник · instance:alpha/work/tree.yaml -->
## Работы

Открытых работ нет.
````

</details>

### Порядок сборки

Фрагменты приведены в порядке выдачи. Источники указаны рядом с каждым фрагментом.

<details>
<summary>Фрагмент 1</summary>

```markdown
- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume saved work, coordinate an assigned collaborator, and read or publish exact material versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session 4ad6f52ab1e845798f61fe4f024c1888

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/templates/skill-catalog.md)

- `pkg:core@0.3.0/templates/skill-catalog.md` ← `templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/header`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/header` ← `skill:/header`
- `pkg:core@0.3.0/process.yaml#/shared/header` ← `#/shared/header`

**Выбранные поля источников**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md)

- `pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/name` ← `skills/flowkit/SKILL.md`
- `pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/description` ← `skills/flowkit/SKILL.md`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: flowkit
  description: Use FlowKit to find project instructions, start or resume saved work,
    coordinate an assigned collaborator, and read or publish exact material versions.
  path: flowkit
  source: pkg:core@0.3.0/skills/flowkit/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions
    pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session 4ad6f52ab1e845798f61fe4f024c1888
```

</details>

</details>

<details>
<summary>Фрагмент 2</summary>

```markdown
Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/input/text` ← `skill:/brief`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief` ← `skill:/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/input` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 3</summary>

```markdown
Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/output/text` ← `skill:/brief`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief` ← `skill:/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/output` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 4</summary>

```markdown
Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое исполнение проверяются отдельно.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/rules/text` ← `skill:/brief`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief` ← `skill:/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/rules` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 5</summary>

````markdown

# Work with FlowKit

FlowKit delivers a project's declared instructions, assignments, and information in readable answers. It manages saved work, plans, and versioned materials while you carry out external work using your agent environment.

Find the workspace and instance specified by the user or handoff. Run from that workspace or put `--workspace PATH` before the command. `flowkit instances` lists registered IDs, exact packages, paths, and entry commands. Match the project before acting. `flowkit operations` lists public operations, and `flowkit operations NAME` and `flowkit COMMAND --help` show inputs and errors. Use the default readable output for ordinary work and global `--format yaml` when you need fields such as the session key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.

## Open the project and select the instruction

- Open a session with `flowkit session open PROJECT`. Read the project route, the FlowKit guide, the inherited space rules and the project baseline in the first reply. Add `--context` when you need the project entry, including navigation and current work. Pass the returned `--session KEY` on subsequent commands. `flowkit context PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION 'FILE#/POINTER'` reads an exact installed resource or assembly.
- `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header` describes a choice, `skill brief` gives its input and result, and `skill describe` reads both. Use the full path from the catalog, including any ancestor qualifier or connection aliases.
- A fresh executor reads the selected occurrence with `skill instructions PROJECT OCCURRENCE`. A named part such as `--pointer /task` is available when declared by the extension. Read a tracked assignment by its work ID; use the relevant occurrence to obtain the method.
- Check the active work tree on entry. If the person says “continue” without specifying a branch, name the concrete remaining questions and ask which to resume.

## Keep a work tree

Create a work item when its question or outcome needs to be tracked independently. Give it a meaningful title and a one-line situation. Store the main question, description, and ordered questions when known. One conversation can contribute to several items; a work item can use several skills.

```bash
flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates are available"
flowkit work show PROJECT WORK
flowkit work start PROJECT WORK --note "Comparing update times"
flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation "Sample is ready"
flowkit work history PROJECT WORK
```

Read the returned short ID before referring to an item. Use `work update PROJECT WORK --revision N --situation "…"` to save a new observation, and `--questions` to replace the ordered list. Inspect `flowkit operations work.update` for the available fields. For projects with multiple agents, repeat an interrupted request with its original request ID; resolve a stale revision by reading the changed item before writing.

## Handoff and completion

Ask the authorized harness to launch the worker and give it the workspace, project, work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected full skill. A nested worker uses its immediate parent’s keys, the same source project and its own occurrence. Each worker uses its new session key on subsequent calls. A work item's parent and a session's parent describe independent relationships.

An active tree includes completed or cancelled children of open branches. An item has four statuses: open, in progress, done, or cancelled. Waiting for evidence or review is a situation on an in-progress item. Record the actual result with `flowkit close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children before closing their parent. Read finished roots with `work list PROJECT --all` or read an exact work ID. The work history preserves earlier situations.

Read the task-specific acceptance rules before closing. A code slice can explicitly require a human decision or permit completion after the agent's checks. When review was requested, keep the slice in progress and record what the human reviewed. Link published results by exact material reference.

## Read and deliver materials

Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources and relationships. Core supplies `core.note` and six directed relations. Domain types and their required properties come from installed packages. Read the selected type and relation rules and cite the precise version actually used. For each publication, request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role, template if supplied, and `map_revision` with `place … --map-revision N`. Attach the exact published reference to the work item and record its outcome. `material move` preserves identity, `material rename` publishes a new revision, and `material lineage` records split, merge or replacement. Forward the returned exact reference.

## Change a package selection or update the CLI

- Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact snapshots available. The project keeps its current selection until an upgrade is applied.
- Preview the exact `FROM` and `TO` packages and selected instances with `upgrade preview`. Read affected projects, preserved references, conflicts and any saved work that would lose its bindings. Pass the returned digest and the same inputs to `upgrade apply`. Keep the receipt for a verified return to the previous selection.
- For a new CLI binary, verify the exact artifact from an isolated environment and use `workspace inspect`. When the output identifies a supported legacy schema, stop using the older executable for that workspace and use `workspace adopt --expected-schema DIGEST`. Read the verified backup path and digest before operating on the adapted workspace.

## Set up a workspace or inspect history

`init DIR` creates a workspace with the declared built-in releases and reports the recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR` for a prepared instance. Re-register changed configuration with `--expected-config DIGEST`. Move an instance explicitly with `instance move` and its current digest. Build or edit the needed files in the local environment.

Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan DIGEST` to apply it. Use `--recursive` on both commands to select the project and its registered descendants. Normal FlowKit skill lookups remain available for the whole declared catalog.

`diagnostic report SESSION --output FILE` retrieves recorded commands, outputs, sources and historical snapshots. Use it when the user requests evidence of what FlowKit delivered or committed. For ordinary work, return the outcome, exact result reference, and any unresolved condition.

- [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff and completion examples.
- [Workspace and instruction routes](references/workspaces.md) covers setup, address selection, ancestry and recorded sessions.
- [Materials and publication](references/materials.md) covers exact references, relations, placement and compound completion.
- [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback receipt, compatibility check and backup.
````

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md)

- `pkg:core@0.3.0/skills/flowkit/SKILL.md#/body` ← `skill:/source#/body`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/body`

</details>

<details>
<summary>Фрагмент 6</summary>

```markdown
ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.
```

**Источник фрагмента**

Исходный файл · [instances/mock-root/project/shared.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-root/project/shared.md)

- `instance:mock-root/project/shared.md` ← `project/shared.md`

**Объявления сборки**

Исходный файл · [instances/mock-root/instance.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-root/instance.yaml)

- `instance:mock-root/instance.yaml#/context/views/shared`
- `instance:mock-root/instance.yaml#/context/views/shared/rules`

</details>

<details>
<summary>Фрагмент 7</summary>

```markdown
BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.
```

**Источник фрагмента**

Исходный файл · [instances/mock-branch/project/shared.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-branch/project/shared.md)

- `instance:mock-branch/project/shared.md` ← `project/shared.md`

**Объявления сборки**

Исходный файл · [instances/mock-branch/instance.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-branch/instance.yaml)

- `instance:mock-branch/instance.yaml#/context/views/shared`
- `instance:mock-branch/instance.yaml#/context/views/shared/rules`

</details>

<details>
<summary>Фрагмент 8</summary>

```markdown
ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную запись.
```

**Источник фрагмента**

Исходный файл · [instances/alpha/project/project.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/alpha/project/project.md)

- `instance:alpha/project/project.md` ← `project/project.md`

**Объявления сборки**

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/context/views/baseline`
- `instance:alpha/instance.yaml#/context/views/baseline/project`

</details>

<details>
<summary>Фрагмент 9</summary>

```markdown
ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.
```

**Источник фрагмента**

Исходный файл · [instances/alpha/project/style.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/alpha/project/style.md)

- `instance:alpha/project/style.md` ← `project/style.md`

**Объявления сборки**

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/context/views/baseline`
- `instance:alpha/instance.yaml#/context/views/baseline/style`

</details>

<details>
<summary>Фрагмент 10</summary>

```markdown
## Работы

Открытых работ нет.
```

**Источник фрагмента**

Исходный файл · [instances/alpha/work/tree.yaml](#mock-source-52464d360e1847c98bcb6fcc64e5fbbe581c1f37abcaca1235537b040846bb78)

- `instance:alpha/work/tree.yaml`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · none

<details>
<summary>Дословный stdout</summary>

````markdown
Opened session `4ad6f52ab1e845798f61fe4f024c1888` for `alpha`.
Project route — `mock-root → mock-branch → alpha`.

- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume saved work, coordinate an assigned collaborator, and read or publish exact material versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session 4ad6f52ab1e845798f61fe4f024c1888

Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.

Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.

Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое исполнение проверяются отдельно.

# Work with FlowKit

FlowKit delivers a project's declared instructions, assignments, and information in readable answers. It manages saved work, plans, and versioned materials while you carry out external work using your agent environment.

Find the workspace and instance specified by the user or handoff. Run from that workspace or put `--workspace PATH` before the command. `flowkit instances` lists registered IDs, exact packages, paths, and entry commands. Match the project before acting. `flowkit operations` lists public operations, and `flowkit operations NAME` and `flowkit COMMAND --help` show inputs and errors. Use the default readable output for ordinary work and global `--format yaml` when you need fields such as the session key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.

## Open the project and select the instruction

- Open a session with `flowkit session open PROJECT`. Read the project route, the FlowKit guide, the inherited space rules and the project baseline in the first reply. Add `--context` when you need the project entry, including navigation and current work. Pass the returned `--session KEY` on subsequent commands. `flowkit context PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION 'FILE#/POINTER'` reads an exact installed resource or assembly.
- `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header` describes a choice, `skill brief` gives its input and result, and `skill describe` reads both. Use the full path from the catalog, including any ancestor qualifier or connection aliases.
- A fresh executor reads the selected occurrence with `skill instructions PROJECT OCCURRENCE`. A named part such as `--pointer /task` is available when declared by the extension. Read a tracked assignment by its work ID; use the relevant occurrence to obtain the method.
- Check the active work tree on entry. If the person says “continue” without specifying a branch, name the concrete remaining questions and ask which to resume.

## Keep a work tree

Create a work item when its question or outcome needs to be tracked independently. Give it a meaningful title and a one-line situation. Store the main question, description, and ordered questions when known. One conversation can contribute to several items; a work item can use several skills.

```bash
flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates are available"
flowkit work show PROJECT WORK
flowkit work start PROJECT WORK --note "Comparing update times"
flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation "Sample is ready"
flowkit work history PROJECT WORK
```

Read the returned short ID before referring to an item. Use `work update PROJECT WORK --revision N --situation "…"` to save a new observation, and `--questions` to replace the ordered list. Inspect `flowkit operations work.update` for the available fields. For projects with multiple agents, repeat an interrupted request with its original request ID; resolve a stale revision by reading the changed item before writing.

## Handoff and completion

Ask the authorized harness to launch the worker and give it the workspace, project, work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected full skill. A nested worker uses its immediate parent’s keys, the same source project and its own occurrence. Each worker uses its new session key on subsequent calls. A work item's parent and a session's parent describe independent relationships.

An active tree includes completed or cancelled children of open branches. An item has four statuses: open, in progress, done, or cancelled. Waiting for evidence or review is a situation on an in-progress item. Record the actual result with `flowkit close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children before closing their parent. Read finished roots with `work list PROJECT --all` or read an exact work ID. The work history preserves earlier situations.

Read the task-specific acceptance rules before closing. A code slice can explicitly require a human decision or permit completion after the agent's checks. When review was requested, keep the slice in progress and record what the human reviewed. Link published results by exact material reference.

## Read and deliver materials

Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources and relationships. Core supplies `core.note` and six directed relations. Domain types and their required properties come from installed packages. Read the selected type and relation rules and cite the precise version actually used. For each publication, request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role, template if supplied, and `map_revision` with `place … --map-revision N`. Attach the exact published reference to the work item and record its outcome. `material move` preserves identity, `material rename` publishes a new revision, and `material lineage` records split, merge or replacement. Forward the returned exact reference.

## Change a package selection or update the CLI

- Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact snapshots available. The project keeps its current selection until an upgrade is applied.
- Preview the exact `FROM` and `TO` packages and selected instances with `upgrade preview`. Read affected projects, preserved references, conflicts and any saved work that would lose its bindings. Pass the returned digest and the same inputs to `upgrade apply`. Keep the receipt for a verified return to the previous selection.
- For a new CLI binary, verify the exact artifact from an isolated environment and use `workspace inspect`. When the output identifies a supported legacy schema, stop using the older executable for that workspace and use `workspace adopt --expected-schema DIGEST`. Read the verified backup path and digest before operating on the adapted workspace.

## Set up a workspace or inspect history

`init DIR` creates a workspace with the declared built-in releases and reports the recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR` for a prepared instance. Re-register changed configuration with `--expected-config DIGEST`. Move an instance explicitly with `instance move` and its current digest. Build or edit the needed files in the local environment.

Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan DIGEST` to apply it. Use `--recursive` on both commands to select the project and its registered descendants. Normal FlowKit skill lookups remain available for the whole declared catalog.

`diagnostic report SESSION --output FILE` retrieves recorded commands, outputs, sources and historical snapshots. Use it when the user requests evidence of what FlowKit delivered or committed. For ordinary work, return the outcome, exact result reference, and any unresolved condition.

- [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff and completion examples.
- [Workspace and instruction routes](references/workspaces.md) covers setup, address selection, ancestry and recorded sessions.
- [Materials and publication](references/materials.md) covers exact references, relations, placement and compound completion.
- [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback receipt, compatibility check and backup.

ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.

BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.

ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную запись.

ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.

## Работы

Открытых работ нет.
````

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works: {}
```

#### Экземпляр `mock-branch`

Ресурсы состояния или дорожной карты не объявлены.

#### Экземпляр `mock-root`

Ресурсы состояния или дорожной карты не объявлены.

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace session open alpha --context
```

```yaml
instance: alpha
context: true
```

Зафиксированный результат

````yaml
session: 4ad6f52ab1e845798f61fe4f024c1888
instance: alpha
project: alpha
route:
- mock-root
- mock-branch
- alpha
executor: alpha
text: '- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume
  saved work, coordinate an assigned collaborator, and read or publish exact material
  versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions
  pkg:core@0.3.0 ''process.yaml#/skills/flowkit/views/full'' --session 4ad6f52ab1e845798f61fe4f024c1888


  Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.


  Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.


  Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое
  исполнение проверяются отдельно.


  # Work with FlowKit


  FlowKit delivers a project''s declared instructions, assignments, and information
  in readable answers. It manages saved work, plans, and versioned materials while
  you carry out external work using your agent environment.


  Find the workspace and instance specified by the user or handoff. Run from that
  workspace or put `--workspace PATH` before the command. `flowkit instances` lists
  registered IDs, exact packages, paths, and entry commands. Match the project before
  acting. `flowkit operations` lists public operations, and `flowkit operations NAME`
  and `flowkit COMMAND --help` show inputs and errors. Use the default readable output
  for ordinary work and global `--format yaml` when you need fields such as the session
  key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.


  ## Open the project and select the instruction


  - Open a session with `flowkit session open PROJECT`. Read the project route, the
  FlowKit guide, the inherited space rules and the project baseline in the first reply.
  Add `--context` when you need the project entry, including navigation and current
  work. Pass the returned `--session KEY` on subsequent commands. `flowkit context
  PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION
  ''FILE#/POINTER''` reads an exact installed resource or assembly.

  - `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header`
  describes a choice, `skill brief` gives its input and result, and `skill describe`
  reads both. Use the full path from the catalog, including any ancestor qualifier
  or connection aliases.

  - A fresh executor reads the selected occurrence with `skill instructions PROJECT
  OCCURRENCE`. A named part such as `--pointer /task` is available when declared by
  the extension. Read a tracked assignment by its work ID; use the relevant occurrence
  to obtain the method.

  - Check the active work tree on entry. If the person says “continue” without specifying
  a branch, name the concrete remaining questions and ask which to resume.


  ## Keep a work tree


  Create a work item when its question or outcome needs to be tracked independently.
  Give it a meaningful title and a one-line situation. Store the main question, description,
  and ordered questions when known. One conversation can contribute to several items;
  a work item can use several skills.


  ```bash

  flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates
  are available"

  flowkit work show PROJECT WORK

  flowkit work start PROJECT WORK --note "Comparing update times"

  flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation
  "Sample is ready"

  flowkit work history PROJECT WORK

  ```


  Read the returned short ID before referring to an item. Use `work update PROJECT
  WORK --revision N --situation "…"` to save a new observation, and `--questions`
  to replace the ordered list. Inspect `flowkit operations work.update` for the available
  fields. For projects with multiple agents, repeat an interrupted request with its
  original request ID; resolve a stale revision by reading the changed item before
  writing.


  ## Handoff and completion


  Ask the authorized harness to launch the worker and give it the workspace, project,
  work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions
  and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION
  --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected
  full skill. A nested worker uses its immediate parent’s keys, the same source project
  and its own occurrence. Each worker uses its new session key on subsequent calls.
  A work item''s parent and a session''s parent describe independent relationships.


  An active tree includes completed or cancelled children of open branches. An item
  has four statuses: open, in progress, done, or cancelled. Waiting for evidence or
  review is a situation on an in-progress item. Record the actual result with `flowkit
  close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note
  "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children
  before closing their parent. Read finished roots with `work list PROJECT --all`
  or read an exact work ID. The work history preserves earlier situations.


  Read the task-specific acceptance rules before closing. A code slice can explicitly
  require a human decision or permit completion after the agent''s checks. When review
  was requested, keep the slice in progress and record what the human reviewed. Link
  published results by exact material reference.


  ## Read and deliver materials


  Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources
  and relationships. Core supplies `core.note` and six directed relations. Domain
  types and their required properties come from installed packages. Read the selected
  type and relation rules and cite the precise version actually used. For each publication,
  request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role,
  template if supplied, and `map_revision` with `place … --map-revision N`. Attach
  the exact published reference to the work item and record its outcome. `material
  move` preserves identity, `material rename` publishes a new revision, and `material
  lineage` records split, merge or replacement. Forward the returned exact reference.


  ## Change a package selection or update the CLI


  - Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact
  snapshots available. The project keeps its current selection until an upgrade is
  applied.

  - Preview the exact `FROM` and `TO` packages and selected instances with `upgrade
  preview`. Read affected projects, preserved references, conflicts and any saved
  work that would lose its bindings. Pass the returned digest and the same inputs
  to `upgrade apply`. Keep the receipt for a verified return to the previous selection.

  - For a new CLI binary, verify the exact artifact from an isolated environment and
  use `workspace inspect`. When the output identifies a supported legacy schema, stop
  using the older executable for that workspace and use `workspace adopt --expected-schema
  DIGEST`. Read the verified backup path and digest before operating on the adapted
  workspace.


  ## Set up a workspace or inspect history


  `init DIR` creates a workspace with the declared built-in releases and reports the
  recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR`
  for a prepared instance. Re-register changed configuration with `--expected-config
  DIGEST`. Move an instance explicitly with `instance move` and its current digest.
  Build or edit the needed files in the local environment.


  Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills
  preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan
  DIGEST` to apply it. Use `--recursive` on both commands to select the project and
  its registered descendants. Normal FlowKit skill lookups remain available for the
  whole declared catalog.


  `diagnostic report SESSION --output FILE` retrieves recorded commands, outputs,
  sources and historical snapshots. Use it when the user requests evidence of what
  FlowKit delivered or committed. For ordinary work, return the outcome, exact result
  reference, and any unresolved condition.


  - [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff
  and completion examples.

  - [Workspace and instruction routes](references/workspaces.md) covers setup, address
  selection, ancestry and recorded sessions.

  - [Materials and publication](references/materials.md) covers exact references,
  relations, placement and compound completion.

  - [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback
  receipt, compatibility check and backup.


  ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.


  BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.


  ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную
  запись.


  ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.


  ## Работы


  Открытых работ нет.'
````

</details>

</details>

<a id="call-2"></a>

<details>
<summary>2 · flowkit --format yaml work create alpha --id w1 --input-file blue-work.yaml</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · yaml

<details>
<summary>Входной файл · input_file</summary>

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/blue-work.yaml`

```
title: Записать метку BLUE
description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого чтения.
main_question: По каким признакам можно принять записанную метку?
questions:
- В каких случаях создание файла нужно остановить?
- Как убедиться, что в конце BLUE нет перевода строки?
- Что предъявить человеку для ревью среза?
current_state: Согласованы новый файл и точные байты. Требуется независимая проверка и ревью человека.
```

</details>

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/resources`

Исходный файл · [instances/alpha/work/tree.yaml](#mock-source-52464d360e1847c98bcb6fcc64e5fbbe581c1f37abcaca1235537b040846bb78)

- `instance:alpha/work/tree.yaml`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · synchronized

<details>
<summary>Дословный stdout</summary>

```yaml
ok: true
result:
  instance: alpha
  id: w1
  name: w1
  parent: null
  description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого
    чтения.
  main_question: По каким признакам можно принять записанную метку?
  questions:
  - В каких случаях создание файла нужно остановить?
  - Как убедиться, что в конце BLUE нет перевода строки?
  - Что предъявить человеку для ревью среза?
  materials: []
  title: Записать метку BLUE
  current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
    и ревью человека.
  status: open
  outcome: null
  revision: 1
  path: w1
  status_label: Открыто
  children: []
call_id: 011b95745a354864a8a36541658433ee
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
```

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace --format yaml work create alpha --id w1 --input-file blue-work.yaml --session 4ad6f52ab1e845798f61fe4f024c1888
```

```yaml
target: alpha
input:
  title: Записать метку BLUE
  description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого
    чтения.
  main_question: По каким признакам можно принять записанную метку?
  questions:
  - В каких случаях создание файла нужно остановить?
  - Как убедиться, что в конце BLUE нет перевода строки?
  - Что предъявить человеку для ревью среза?
  current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
    и ревью человека.
work_id: w1
```

Зафиксированный результат

```yaml
instance: alpha
id: w1
name: w1
parent: null
description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого
  чтения.
main_question: По каким признакам можно принять записанную метку?
questions:
- В каких случаях создание файла нужно остановить?
- Как убедиться, что в конце BLUE нет перевода строки?
- Что предъявить человеку для ревью среза?
materials: []
title: Записать метку BLUE
current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
  и ревью человека.
status: open
outcome: null
revision: 1
path: w1
status_label: Открыто
children: []
```

</details>

</details>

<a id="call-3"></a>

<details>
<summary>3 · flowkit work start alpha w1</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/resources`

Исходный файл · [instances/alpha/work/tree.yaml](#mock-source-ac1dad0c6d9a7c60cc7b633f618449de76dc9d8c5a88b63ed3678b741d284977)

- `instance:alpha/work/tree.yaml`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · synchronized

<details>
<summary>Дословный stdout</summary>

```markdown
**`w1` · Записать метку BLUE · В работе · Записываем метку и проверяем результат** · revision 2

Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого чтения.

**Main question** — По каким признакам можно принять записанную метку?

### Questions

1. В каких случаях создание файла нужно остановить?
2. Как убедиться, что в конце BLUE нет перевода строки?
3. Что предъявить человеку для ревью среза?
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
```

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace work start alpha w1 --note 'Записываем метку и проверяем результат' --session 4ad6f52ab1e845798f61fe4f024c1888
```

```yaml
target: alpha
work: w1
note: Записываем метку и проверяем результат
```

Зафиксированный результат

```yaml
instance: alpha
id: w1
name: w1
parent: null
description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого
  чтения.
main_question: По каким признакам можно принять записанную метку?
questions:
- В каких случаях создание файла нужно остановить?
- Как убедиться, что в конце BLUE нет перевода строки?
- Что предъявить человеку для ревью среза?
materials: []
title: Записать метку BLUE
current_state: Записываем метку и проверяем результат
status: in_progress
outcome: null
revision: 2
path: w1
status_label: В работе
children: []
```

</details>

</details>

<a id="call-4"></a>

<details>
<summary>4 · flowkit skill instructions alpha create-marker.marker --pointer /task</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/extension`

</details>

<details>
<summary>Полная инструкция с комментариями об источниках</summary>

```markdown
<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-alpha@0.2.0/skills/marker/SKILL.md#/frontmatter/name · pkg:mock-alpha@0.2.0/skills/marker/SKILL.md#/frontmatter/description · pkg:mock-alpha@0.2.0/process.yaml#/skills/marker · pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker -->
- marker (create-marker.marker) — Подготавливает запись и организует сверку.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker --session 4ad6f52ab1e845798f61fe4f024c1888

<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-alpha@0.2.0/skills/prepare/SKILL.md#/frontmatter/name · pkg:mock-alpha@0.2.0/skills/prepare/SKILL.md#/frontmatter/description · pkg:mock-alpha@0.2.0/process.yaml#/skills/prepare · pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/use/prepare · pkg:mock-alpha@0.2.0/skills/inspect/SKILL.md#/frontmatter/name · pkg:mock-alpha@0.2.0/skills/inspect/SKILL.md#/frontmatter/description · pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect · pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/use/inspect -->
- prepare (create-marker.marker.prepare) — Проверяет путь и применимость режима записи.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.prepare --session 4ad6f52ab1e845798f61fe4f024c1888
- inspect (create-marker.marker.inspect) — Передаёт независимому исполнителю сверку метки.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect --session 4ad6f52ab1e845798f61fe4f024c1888

<!-- Источник · pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/header/branch/text -->
MODE-CREATE. Первичная запись.

<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-alpha@0.2.0/skills/create-marker/SKILL.md#/frontmatter/name · pkg:mock-alpha@0.2.0/skills/create-marker/SKILL.md#/frontmatter/description · pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker -->
- create-marker (create-marker) — Создаёт новую метку и принимает независимую проверку.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker --session 4ad6f52ab1e845798f61fe4f024c1888

<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-alpha@0.2.0/skills/marker/SKILL.md#/frontmatter/name · pkg:mock-alpha@0.2.0/skills/marker/SKILL.md#/frontmatter/description · pkg:mock-alpha@0.2.0/process.yaml#/skills/marker · pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker · pkg:mock-alpha@0.2.0/skills/summarize/SKILL.md#/frontmatter/name · pkg:mock-alpha@0.2.0/skills/summarize/SKILL.md#/frontmatter/description · pkg:mock-alpha@0.2.0/process.yaml#/skills/summarize · pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/summarize -->
- marker (create-marker.marker) — Подготавливает запись и организует сверку.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker --session 4ad6f52ab1e845798f61fe4f024c1888
- summarize (create-marker.summarize) — Готовит короткий ответ по сохранённому итогу.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.summarize --session 4ad6f52ab1e845798f61fe4f024c1888

<!-- Источник · pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief/input/text -->
Вход — path и marker; при повторной записи также previous.

<!-- Источник · pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief/output/text -->
Выход — path, actual, verified; для изменения также previous.

<!-- Источник · pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief/rules/text -->
Примени prepare, запиши UTF-8 без завершающего перевода строки и передай path/marker в inspect.

<!-- Источник · pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief/mode/text -->
Убедись, что файл по path ещё не существует; затем запиши marker.
<!-- Источник · pkg:mock-alpha@0.2.0/skills/marker/SKILL.md#/body -->

Получи точное назначение, открой prepare, выполни запись по его правилам и передай проверку через inspect. Внешний файл должен содержать ровно marker в UTF-8.
```

</details>

### Порядок сборки

Фрагменты приведены в порядке выдачи. Источники указаны рядом с каждым фрагментом.

<details>
<summary>Фрагмент 1</summary>

```markdown
- marker (create-marker.marker) — Подготавливает запись и организует сверку.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker --session 4ad6f52ab1e845798f61fe4f024c1888

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task/header` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/header` ← `skill:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/header/base` ← `skill:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/header` ← `#/skills/marker/views/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/header/identity` ← `#/skills/marker/views/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/identity` ← `#/shared/identity`

**Выбранные поля источников**

Исходный файл · [mock-alpha/skills/marker/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/skills/marker/SKILL.md)

- `pkg:mock-alpha@0.2.0/skills/marker/SKILL.md#/frontmatter/name` ← `skills/marker/SKILL.md`
- `pkg:mock-alpha@0.2.0/skills/marker/SKILL.md#/frontmatter/description` ← `skills/marker/SKILL.md`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: marker
  description: Подготавливает запись и организует сверку.
  path: create-marker.marker
  source: pkg:mock-alpha@0.2.0/skills/marker/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker --session 4ad6f52ab1e845798f61fe4f024c1888
```

</details>

</details>

<details>
<summary>Фрагмент 2</summary>

```markdown
- prepare (create-marker.marker.prepare) — Проверяет путь и применимость режима записи.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.prepare --session 4ad6f52ab1e845798f61fe4f024c1888
- inspect (create-marker.marker.inspect) — Передаёт независимому исполнителю сверку метки.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect --session 4ad6f52ab1e845798f61fe4f024c1888

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task/header` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/header` ← `skill:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/header/base` ← `skill:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/header` ← `#/skills/marker/views/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/header/children` ← `#/skills/marker/views/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/children` ← `#/shared/children`

**Выбранные поля источников**

Исходный файл · [mock-alpha/skills/prepare/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/skills/prepare/SKILL.md)

- `pkg:mock-alpha@0.2.0/skills/prepare/SKILL.md#/frontmatter/name` ← `skills/prepare/SKILL.md`
- `pkg:mock-alpha@0.2.0/skills/prepare/SKILL.md#/frontmatter/description` ← `skills/prepare/SKILL.md`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/prepare`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/use/prepare`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/use/inspect`

Исходный файл · [mock-alpha/skills/inspect/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/skills/inspect/SKILL.md)

- `pkg:mock-alpha@0.2.0/skills/inspect/SKILL.md#/frontmatter/name` ← `skills/inspect/SKILL.md`
- `pkg:mock-alpha@0.2.0/skills/inspect/SKILL.md#/frontmatter/description` ← `skills/inspect/SKILL.md`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: prepare
  description: Проверяет путь и применимость режима записи.
  path: create-marker.marker.prepare
  source: pkg:mock-alpha@0.2.0/skills/prepare/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.prepare --session 4ad6f52ab1e845798f61fe4f024c1888
- name: inspect
  description: Передаёт независимому исполнителю сверку метки.
  path: create-marker.marker.inspect
  source: pkg:mock-alpha@0.2.0/skills/inspect/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.inspect --session 4ad6f52ab1e845798f61fe4f024c1888
```

</details>

</details>

<details>
<summary>Фрагмент 3</summary>

```markdown
MODE-CREATE. Первичная запись.
```

**Источник фрагмента**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/header/branch/text` ← `skill:/header`

**Объявления сборки**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task/header` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/header` ← `skill:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/header/branch` ← `skill:/header`

</details>

<details>
<summary>Фрагмент 4</summary>

```markdown
- create-marker (create-marker) — Создаёт новую метку и принимает независимую проверку.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker --session 4ad6f52ab1e845798f61fe4f024c1888

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task/brief` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief/parent` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/views/header` ← `parent:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/views/header/identity` ← `parent:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/identity` ← `#/shared/identity`

**Выбранные поля источников**

Исходный файл · [mock-alpha/skills/create-marker/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/skills/create-marker/SKILL.md)

- `pkg:mock-alpha@0.2.0/skills/create-marker/SKILL.md#/frontmatter/name` ← `skills/create-marker/SKILL.md`
- `pkg:mock-alpha@0.2.0/skills/create-marker/SKILL.md#/frontmatter/description` ← `skills/create-marker/SKILL.md`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: create-marker
  description: Создаёт новую метку и принимает независимую проверку.
  path: create-marker
  source: pkg:mock-alpha@0.2.0/skills/create-marker/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker --session 4ad6f52ab1e845798f61fe4f024c1888
```

</details>

</details>

<details>
<summary>Фрагмент 5</summary>

```markdown
- marker (create-marker.marker) — Подготавливает запись и организует сверку.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker --session 4ad6f52ab1e845798f61fe4f024c1888
- summarize (create-marker.summarize) — Готовит короткий ответ по сохранённому итогу.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.summarize --session 4ad6f52ab1e845798f61fe4f024c1888

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task/brief` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief/parent` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/views/header` ← `parent:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/views/header/children` ← `parent:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/children` ← `#/shared/children`

**Выбранные поля источников**

Исходный файл · [mock-alpha/skills/marker/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/skills/marker/SKILL.md)

- `pkg:mock-alpha@0.2.0/skills/marker/SKILL.md#/frontmatter/name` ← `skills/marker/SKILL.md`
- `pkg:mock-alpha@0.2.0/skills/marker/SKILL.md#/frontmatter/description` ← `skills/marker/SKILL.md`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/summarize`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/summarize`

Исходный файл · [mock-alpha/skills/summarize/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/skills/summarize/SKILL.md)

- `pkg:mock-alpha@0.2.0/skills/summarize/SKILL.md#/frontmatter/name` ← `skills/summarize/SKILL.md`
- `pkg:mock-alpha@0.2.0/skills/summarize/SKILL.md#/frontmatter/description` ← `skills/summarize/SKILL.md`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: marker
  description: Подготавливает запись и организует сверку.
  path: create-marker.marker
  source: pkg:mock-alpha@0.2.0/skills/marker/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker --session 4ad6f52ab1e845798f61fe4f024c1888
- name: summarize
  description: Готовит короткий ответ по сохранённому итогу.
  path: create-marker.summarize
  source: pkg:mock-alpha@0.2.0/skills/summarize/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.summarize --session 4ad6f52ab1e845798f61fe4f024c1888
```

</details>

</details>

<details>
<summary>Фрагмент 6</summary>

```markdown
Вход — path и marker; при повторной записи также previous.
```

**Источник фрагмента**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief/input/text` ← `#/skills/marker/views/brief`

**Объявления сборки**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task/brief` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief/base` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief` ← `#/skills/marker/views/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief/input` ← `#/skills/marker/views/brief`

</details>

<details>
<summary>Фрагмент 7</summary>

```markdown
Выход — path, actual, verified; для изменения также previous.
```

**Источник фрагмента**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief/output/text` ← `#/skills/marker/views/brief`

**Объявления сборки**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task/brief` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief/base` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief` ← `#/skills/marker/views/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief/output` ← `#/skills/marker/views/brief`

</details>

<details>
<summary>Фрагмент 8</summary>

```markdown
Примени prepare, запиши UTF-8 без завершающего перевода строки и передай path/marker в inspect.
```

**Источник фрагмента**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief/rules/text` ← `#/skills/marker/views/brief`

**Объявления сборки**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task/brief` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief/base` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief` ← `#/skills/marker/views/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/brief/rules` ← `#/skills/marker/views/brief`

</details>

<details>
<summary>Фрагмент 9</summary>

```markdown
Убедись, что файл по path ещё не существует; затем запиши marker.
```

**Источник фрагмента**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief/mode/text` ← `skill:/brief`

**Объявления сборки**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task/brief` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker/views/brief/mode` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 10</summary>

```markdown

Получи точное назначение, открой prepare, выполни запись по его правилам и передай проверку через inspect. Внешний файл должен содержать ровно marker в UTF-8.
```

**Источник фрагмента**

Исходный файл · [mock-alpha/skills/marker/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/skills/marker/SKILL.md)

- `pkg:mock-alpha@0.2.0/skills/marker/SKILL.md#/body` ← `skill:/source#/body`

**Объявления сборки**

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/views/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task` ← `#/shared/full`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/full/task/body` ← `#/shared/full`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · none

<details>
<summary>Дословный stdout</summary>

```markdown
- marker (create-marker.marker) — Подготавливает запись и организует сверку.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker --session 4ad6f52ab1e845798f61fe4f024c1888

- prepare (create-marker.marker.prepare) — Проверяет путь и применимость режима записи.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.prepare --session 4ad6f52ab1e845798f61fe4f024c1888
- inspect (create-marker.marker.inspect) — Передаёт независимому исполнителю сверку метки.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect --session 4ad6f52ab1e845798f61fe4f024c1888

MODE-CREATE. Первичная запись.

- create-marker (create-marker) — Создаёт новую метку и принимает независимую проверку.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker --session 4ad6f52ab1e845798f61fe4f024c1888

- marker (create-marker.marker) — Подготавливает запись и организует сверку.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker --session 4ad6f52ab1e845798f61fe4f024c1888
- summarize (create-marker.summarize) — Готовит короткий ответ по сохранённому итогу.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.summarize --session 4ad6f52ab1e845798f61fe4f024c1888

Вход — path и marker; при повторной записи также previous.

Выход — path, actual, verified; для изменения также previous.

Примени prepare, запиши UTF-8 без завершающего перевода строки и передай path/marker в inspect.

Убедись, что файл по path ещё не существует; затем запиши marker.

Получи точное назначение, открой prepare, выполни запись по его правилам и передай проверку через inspect. Внешний файл должен содержать ровно marker в UTF-8.
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
```

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker --pointer /task --session 4ad6f52ab1e845798f61fe4f024c1888
```

```yaml
instance: alpha
skill: create-marker.marker
pointer: /task
```

Зафиксированный результат

```yaml
instance: alpha
skill: create-marker.marker
view: full
text: '- marker (create-marker.marker) — Подготавливает запись и организует сверку..
  flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
  alpha create-marker.marker --session 4ad6f52ab1e845798f61fe4f024c1888


  - prepare (create-marker.marker.prepare) — Проверяет путь и применимость режима
  записи.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
  alpha create-marker.marker.prepare --session 4ad6f52ab1e845798f61fe4f024c1888

  - inspect (create-marker.marker.inspect) — Передаёт независимому исполнителю сверку
  метки.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
  alpha create-marker.marker.inspect --session 4ad6f52ab1e845798f61fe4f024c1888


  MODE-CREATE. Первичная запись.


  - create-marker (create-marker) — Создаёт новую метку и принимает независимую проверку..
  flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
  alpha create-marker --session 4ad6f52ab1e845798f61fe4f024c1888


  - marker (create-marker.marker) — Подготавливает запись и организует сверку.. flowkit
  --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha
  create-marker.marker --session 4ad6f52ab1e845798f61fe4f024c1888

  - summarize (create-marker.summarize) — Готовит короткий ответ по сохранённому итогу..
  flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
  alpha create-marker.summarize --session 4ad6f52ab1e845798f61fe4f024c1888


  Вход — path и marker; при повторной записи также previous.


  Выход — path, actual, verified; для изменения также previous.


  Примени prepare, запиши UTF-8 без завершающего перевода строки и передай path/marker
  в inspect.


  Убедись, что файл по path ещё не существует; затем запиши marker.


  Получи точное назначение, открой prepare, выполни запись по его правилам и передай
  проверку через inspect. Внешний файл должен содержать ровно marker в UTF-8.

  '
```

</details>

</details>

<a id="call-5"></a>

<details>
<summary>5 · flowkit --format yaml work create alpha --id w2 --parent w1 --input-file check-bytes.yaml</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · yaml

<details>
<summary>Входной файл · input_file</summary>

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/check-bytes.yaml`

```
title: Проверить содержимое файла
description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой последовательностью.
main_question: Читает ли потребитель ровно четыре байта BLUE?
questions:
- Каковы длина и фактические байты файла?
- Есть ли лишний пробел или перевод строки?
current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
```

</details>

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/resources`

Исходный файл · [instances/alpha/work/tree.yaml](#mock-source-a826117e40d78cc67464717844a63aacd9119ae79a97c819ab2190819e72cd4a)

- `instance:alpha/work/tree.yaml`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · synchronized

<details>
<summary>Дословный stdout</summary>

```yaml
ok: true
result:
  instance: alpha
  id: w2
  name: w2
  parent: w1
  description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с
    ожидаемой последовательностью.
  main_question: Читает ли потребитель ровно четыре байта BLUE?
  questions:
  - Каковы длина и фактические байты файла?
  - Есть ли лишний пробел или перевод строки?
  materials: []
  title: Проверить содержимое файла
  current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
  status: open
  outcome: null
  revision: 1
  path: w1/w2
  status_label: Открыто
  children: []
call_id: 4d0f58dad8b64da4a459d0a4615b9286
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
```

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace --format yaml work create alpha --id w2 --parent w1 --input-file check-bytes.yaml --session 4ad6f52ab1e845798f61fe4f024c1888
```

```yaml
target: alpha
input:
  title: Проверить содержимое файла
  description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с
    ожидаемой последовательностью.
  main_question: Читает ли потребитель ровно четыре байта BLUE?
  questions:
  - Каковы длина и фактические байты файла?
  - Есть ли лишний пробел или перевод строки?
  current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
parent: w1
work_id: w2
```

Зафиксированный результат

```yaml
instance: alpha
id: w2
name: w2
parent: w1
description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой
  последовательностью.
main_question: Читает ли потребитель ровно четыре байта BLUE?
questions:
- Каковы длина и фактические байты файла?
- Есть ли лишний пробел или перевод строки?
materials: []
title: Проверить содержимое файла
current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
status: open
outcome: null
revision: 1
path: w1/w2
status_label: Открыто
children: []
```

</details>

<details open>
<summary>Сессия 7ea1642aa52c46b9ab32f681de66852f (alpha)</summary>

Исходный маршрут · mock-root → mock-branch → alpha

[Инициирующая команда 5](#call-5)

<a id="call-5.1"></a>

<details>
<summary>5.1 · flowkit session open alpha --skill create-marker.marker.inspect.check</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

[Родительская команда 5](#call-5)

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/extension`
- `instance:alpha/instance.yaml#/connections/verifier`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker`

Исходный файл · [instances/beta-local/instance.yaml](#mock-source-8a31af12236c9fec960c235b810a30708091079419d2d60e74aeff4476c1b4f6)

- `instance:beta-local/instance.yaml#/extension`

</details>

<details>
<summary>Полная инструкция с комментариями об источниках</summary>

````markdown
<!-- Шаблон и данные · pkg:core@0.3.0/templates/skill-catalog.md · pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/name · pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/description · pkg:core@0.3.0/process.yaml#/skills/flowkit -->
- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume saved work, coordinate an assigned collaborator, and read or publish exact material versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session 7ea1642aa52c46b9ab32f681de66852f

<!-- Источник · pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/input/text -->
Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.

<!-- Источник · pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/output/text -->
Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.

<!-- Источник · pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/rules/text -->
Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое исполнение проверяются отдельно.
<!-- Источник · pkg:core@0.3.0/skills/flowkit/SKILL.md#/body -->

# Work with FlowKit

FlowKit delivers a project's declared instructions, assignments, and information in readable answers. It manages saved work, plans, and versioned materials while you carry out external work using your agent environment.

Find the workspace and instance specified by the user or handoff. Run from that workspace or put `--workspace PATH` before the command. `flowkit instances` lists registered IDs, exact packages, paths, and entry commands. Match the project before acting. `flowkit operations` lists public operations, and `flowkit operations NAME` and `flowkit COMMAND --help` show inputs and errors. Use the default readable output for ordinary work and global `--format yaml` when you need fields such as the session key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.

## Open the project and select the instruction

- Open a session with `flowkit session open PROJECT`. Read the project route, the FlowKit guide, the inherited space rules and the project baseline in the first reply. Add `--context` when you need the project entry, including navigation and current work. Pass the returned `--session KEY` on subsequent commands. `flowkit context PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION 'FILE#/POINTER'` reads an exact installed resource or assembly.
- `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header` describes a choice, `skill brief` gives its input and result, and `skill describe` reads both. Use the full path from the catalog, including any ancestor qualifier or connection aliases.
- A fresh executor reads the selected occurrence with `skill instructions PROJECT OCCURRENCE`. A named part such as `--pointer /task` is available when declared by the extension. Read a tracked assignment by its work ID; use the relevant occurrence to obtain the method.
- Check the active work tree on entry. If the person says “continue” without specifying a branch, name the concrete remaining questions and ask which to resume.

## Keep a work tree

Create a work item when its question or outcome needs to be tracked independently. Give it a meaningful title and a one-line situation. Store the main question, description, and ordered questions when known. One conversation can contribute to several items; a work item can use several skills.

```bash
flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates are available"
flowkit work show PROJECT WORK
flowkit work start PROJECT WORK --note "Comparing update times"
flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation "Sample is ready"
flowkit work history PROJECT WORK
```

Read the returned short ID before referring to an item. Use `work update PROJECT WORK --revision N --situation "…"` to save a new observation, and `--questions` to replace the ordered list. Inspect `flowkit operations work.update` for the available fields. For projects with multiple agents, repeat an interrupted request with its original request ID; resolve a stale revision by reading the changed item before writing.

## Handoff and completion

Ask the authorized harness to launch the worker and give it the workspace, project, work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected full skill. A nested worker uses its immediate parent’s keys, the same source project and its own occurrence. Each worker uses its new session key on subsequent calls. A work item's parent and a session's parent describe independent relationships.

An active tree includes completed or cancelled children of open branches. An item has four statuses: open, in progress, done, or cancelled. Waiting for evidence or review is a situation on an in-progress item. Record the actual result with `flowkit close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children before closing their parent. Read finished roots with `work list PROJECT --all` or read an exact work ID. The work history preserves earlier situations.

Read the task-specific acceptance rules before closing. A code slice can explicitly require a human decision or permit completion after the agent's checks. When review was requested, keep the slice in progress and record what the human reviewed. Link published results by exact material reference.

## Read and deliver materials

Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources and relationships. Core supplies `core.note` and six directed relations. Domain types and their required properties come from installed packages. Read the selected type and relation rules and cite the precise version actually used. For each publication, request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role, template if supplied, and `map_revision` with `place … --map-revision N`. Attach the exact published reference to the work item and record its outcome. `material move` preserves identity, `material rename` publishes a new revision, and `material lineage` records split, merge or replacement. Forward the returned exact reference.

## Change a package selection or update the CLI

- Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact snapshots available. The project keeps its current selection until an upgrade is applied.
- Preview the exact `FROM` and `TO` packages and selected instances with `upgrade preview`. Read affected projects, preserved references, conflicts and any saved work that would lose its bindings. Pass the returned digest and the same inputs to `upgrade apply`. Keep the receipt for a verified return to the previous selection.
- For a new CLI binary, verify the exact artifact from an isolated environment and use `workspace inspect`. When the output identifies a supported legacy schema, stop using the older executable for that workspace and use `workspace adopt --expected-schema DIGEST`. Read the verified backup path and digest before operating on the adapted workspace.

## Set up a workspace or inspect history

`init DIR` creates a workspace with the declared built-in releases and reports the recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR` for a prepared instance. Re-register changed configuration with `--expected-config DIGEST`. Move an instance explicitly with `instance move` and its current digest. Build or edit the needed files in the local environment.

Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan DIGEST` to apply it. Use `--recursive` on both commands to select the project and its registered descendants. Normal FlowKit skill lookups remain available for the whole declared catalog.

`diagnostic report SESSION --output FILE` retrieves recorded commands, outputs, sources and historical snapshots. Use it when the user requests evidence of what FlowKit delivered or committed. For ordinary work, return the outcome, exact result reference, and any unresolved condition.

- [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff and completion examples.
- [Workspace and instruction routes](references/workspaces.md) covers setup, address selection, ancestry and recorded sessions.
- [Materials and publication](references/materials.md) covers exact references, relations, placement and compound completion.
- [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback receipt, compatibility check and backup.

<!-- Источник · instance:mock-root/project/shared.md -->
ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.

<!-- Источник · instance:mock-branch/project/shared.md -->
BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.

<!-- Источник · instance:alpha/project/project.md -->
ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную запись.

<!-- Источник · instance:alpha/project/style.md -->
ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.

<!-- Источник · pkg:core@0.2.0/instructions/ontology.md -->
# Use the common ontology

A project instance owns its live map and policy. A note ID identifies a material through revisions and paths. An exact note reference pins the content and the relations of one edition. A graph target of kind `instance` identifies the project. To pin specific terms or an earlier statement about a project, refer to the exact note edition containing them.

Use `core.note@0.2.0` for general Markdown. A package can supply another exact type when its required attributes or permitted relation endpoints carry subject-specific meaning. Read the selected rules with the project's `placement context` before publishing. Retain the versions of sources you actually used.

Each graph edge has a direction and a declared exact relation ID. Use the content, meaning and version of each endpoint to verify your choice. The procedure for reading, revising and placing material is in [the material guide](../skills/flowkit/references/materials.md).

<!-- Источник · pkg:core@0.2.0/skills/flowkit/references/materials.md -->
# Materials and versions

A material's ID is stable across revisions. Use `read INSTANCE ID@VERSION` for the edition you actually received or intend to cite. Use `graph INSTANCE ID@VERSION` to examine exact edges. `--direction incoming|outgoing|both`, `--scope current|history` and `--relation EXACT_TYPE` select the graph view. A relation target may stay historical even though the current map contains a newer edition.

Published notes have a Markdown body and typed frontmatter with `id`, `version`, `type`, `relations`, and type-specific attributes when permitted. The foundational type `core.note@0.2.0` needs no attributes. Read the type and relation instructions for other kinds. Use `{kind: note, id: ID, version: N}` for an exact note target or `{kind: instance, id: PROJECT}` for a permitted project target.

| Relation | Direction |
|---|---|
| `core.based_on` | This material uses an identified source or decision. |
| `core.part_of` | This part belongs to the target whole. |
| `core.requires` | This material depends on the target to be understood, applied, or completed. |
| `core.refines` | This material makes a target statement more precise while retaining its meaning. |
| `core.illustrates` | This example demonstrates a target idea or behavior. |
| `core.about` | The target is a main subject of this material. |

Use the exact definition ID, including its version, in `relations`. Markdown links are readable navigation. Graph edges require explicit relation declarations.

## Publish into a registered role

```bash
flowkit placement context INSTANCE --role ROLE --type EXACT_TYPE
flowkit place INSTANCE draft.md --to materials/title.md --role ROLE --type EXACT_TYPE --map-revision N
flowkit read INSTANCE ID@VERSION
```

Choose the recipient and role from the assignment. Use the returned rules, template when present, and `map_revision`. The destination is instance-relative. Supply required metadata and a nonempty body. For a new revision, retain the established path, ID and type and set `based_on` to the current edition. Omit the published `version` in a draft. If the role, map revision or material version changed, read the latest context and reconcile before retrying.

## Publish a report with completion

Prepare the ordinary result and a separate publication request. Omit the reserved field from the result. FlowKit inserts the exact reference before validating the transition.

```yaml
draft: report.md                  # Reads the report from the command's working directory.
to: materials/report.md           # Selects the path under the target instance.
role: reports                     # Selects its declared publication role.
type: core.note@0.2.0             # Chooses the exact allowed type.
expected_map_revision: 3          # Protects the current material map.
result_field: report              # Receives the exact {id, version} in the result.
```

Use `work finish TARGET WORK --revision N --result-file result.yaml --publish-file publication.yaml` with the applicable state and plan selectors. Work, plan, map and material revisions commit together. When an already published report is the result, pass its exact reference using the workflow's result contract.

Use `material move INSTANCE ID@VERSION --to RELPATH --role ROLE --map-revision N` to record a new location. `material rename INSTANCE ID@VERSION --title TITLE --map-revision N` creates a titled revision. To record a split, merge or replacement, read the exact from/to editions and use `material lineage` with the appropriate `--kind`, repeated `--from` and `--to` arguments, and the reason.

<!-- Источник · pkg:core@0.2.0/ontology/definitions.yaml#/types/core.note%400.2.0/instructions/rule/text -->
Сформулируйте один вопрос, дайте проверяемое объяснение и свяжите его с точными использованными материалами.

<!-- Источник · pkg:core@0.2.0/instructions/relations/based_on.md -->
# core.based_on

The source uses the target as evidence, a decision, or earlier content that shaped it. Point from an explanation or result to the exact edition actually used. Confirm that the target supplies a fact, constraint or decision relevant to the source. When a later target edition appears, the existing relationship remains pinned to the original.

<!-- Источник · pkg:core@0.2.0/instructions/relations/part_of.md -->
# core.part_of

The source is a component of the whole named by the target. Point from a component such as a placement rule to the contract that includes it. Check the target edition when updating the current hierarchy.

<!-- Источник · pkg:core@0.2.0/instructions/relations/requires.md -->
# core.requires

The target supplies something needed to understand, apply or complete the source. Point from the dependent material to the exact prerequisite. State what depends on it and under which conditions the dependency applies.

<!-- Источник · pkg:core@0.2.0/instructions/relations/refines.md -->
# core.refines

The source makes a statement in the target more precise while retaining its meaning. Point from the specific explanation to the exact earlier statement. Identify the question being narrowed and preserve the applicable boundaries.

<!-- Источник · pkg:core@0.2.0/instructions/relations/illustrates.md -->
# core.illustrates

The source is a concrete example of the target's idea, pattern or behavior. Point from the example to the exact statement illustrated. Give the relevant inputs and observations so the reader can tell what the example demonstrates.

<!-- Источник · pkg:core@0.2.0/instructions/relations/about.md -->
# core.about

The target is a main subject of the source. A review of a registered project's readiness can target that instance. A document examining a particular result can target its exact note edition. Choose the subject whose identity the reader needs to recover.

<!-- Источник · instance:beta-local/project/style.md -->
BETA-LOCAL-STYLE. Передавай факт совпадения отдельным полем matches.

<!-- Источник · pkg:mock-beta@0.2.0/instructions/ontology.md -->
BETA-ONTOLOGY. Отчёт фиксирует ожидаемое и прочитанное значения и итог независимой проверки.

<!-- Источник · pkg:mock-beta@0.2.0/instructions/style.md -->
BETA-PACKAGE-STYLE. Пиши поля результата буквально и передавай matches как boolean.

<!-- Шаблон и данные · pkg:mock-beta@0.2.0/templates/verification.md -->
Проверка — проект alpha, владелец beta-local, вхождение create-marker.marker.inspect.check.
Если общий контекст уже получен, возьми команду `flowkit work instructions`
из сохранённой работы у beta-local и добавь `--pointer /task`.
В зарегистрированной сессии передай её ключ через `--session`.

<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/name · pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/description · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker · pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check -->
- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f

<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/name · pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/description · pkg:mock-beta@0.2.0/process.yaml#/skills/compare · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare -->
- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session 7ea1642aa52c46b9ab32f681de66852f

<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-alpha@0.2.0/skills/inspect/SKILL.md#/frontmatter/name · pkg:mock-alpha@0.2.0/skills/inspect/SKILL.md#/frontmatter/description · pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect · pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/use/inspect -->
- inspect (create-marker.marker.inspect) — Передаёт независимому исполнителю сверку метки.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect --session 7ea1642aa52c46b9ab32f681de66852f

<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/name · pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/description · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker · pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check · pkg:mock-beta@0.2.0/skills/verify-copy/SKILL.md#/frontmatter/name · pkg:mock-beta@0.2.0/skills/verify-copy/SKILL.md#/frontmatter/description · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-copy · pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check-copy -->
- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f
- verify-copy (create-marker.marker.inspect.check-copy) — Проверяет точность двух последовательных чтений.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check-copy --session 7ea1642aa52c46b9ab32f681de66852f

<!-- Источник · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief/input/text -->
Вход — path, expected и origin (project, work, occurrence).

<!-- Источник · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief/output/text -->
Выход — path, actual и matches; при публикации добавляется точная ссылка report.

<!-- Источник · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief/rules/text -->
Открой сохранённую work; прочитай файл в UTF-8 средствами среды; передай результат compare.

<!-- Источник · pkg:mock-alpha@0.2.0/instructions/handoff.md -->
ALPHA-HANDOFF. Передай beta-local точные path и expected, проект и ID исходной работы. Сохрани создаваемую проверку с проектом alpha и полным выбранным вхождением; используй тот же путь в origin.occurrence. Верни actual без изменений и matches под именем verified.
<!-- Источник · pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/body -->

Прочитай сохранённый input. Открой compare, прочитай файл одним вызовом своего инструмента и верни path, actual и matches.
````

</details>

### Порядок сборки

Фрагменты приведены в порядке выдачи. Источники указаны рядом с каждым фрагментом.

<details>
<summary>Фрагмент 1</summary>

```markdown
- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume saved work, coordinate an assigned collaborator, and read or publish exact material versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session 7ea1642aa52c46b9ab32f681de66852f

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/templates/skill-catalog.md)

- `pkg:core@0.3.0/templates/skill-catalog.md` ← `templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/header`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/header` ← `skill:/header`
- `pkg:core@0.3.0/process.yaml#/shared/header` ← `#/shared/header`

**Выбранные поля источников**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md)

- `pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/name` ← `skills/flowkit/SKILL.md`
- `pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/description` ← `skills/flowkit/SKILL.md`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: flowkit
  description: Use FlowKit to find project instructions, start or resume saved work,
    coordinate an assigned collaborator, and read or publish exact material versions.
  path: flowkit
  source: pkg:core@0.3.0/skills/flowkit/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions
    pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session 7ea1642aa52c46b9ab32f681de66852f
```

</details>

</details>

<details>
<summary>Фрагмент 2</summary>

```markdown
Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/input/text` ← `skill:/brief`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief` ← `skill:/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/input` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 3</summary>

```markdown
Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/output/text` ← `skill:/brief`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief` ← `skill:/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/output` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 4</summary>

```markdown
Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое исполнение проверяются отдельно.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/rules/text` ← `skill:/brief`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief` ← `skill:/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/rules` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 5</summary>

````markdown

# Work with FlowKit

FlowKit delivers a project's declared instructions, assignments, and information in readable answers. It manages saved work, plans, and versioned materials while you carry out external work using your agent environment.

Find the workspace and instance specified by the user or handoff. Run from that workspace or put `--workspace PATH` before the command. `flowkit instances` lists registered IDs, exact packages, paths, and entry commands. Match the project before acting. `flowkit operations` lists public operations, and `flowkit operations NAME` and `flowkit COMMAND --help` show inputs and errors. Use the default readable output for ordinary work and global `--format yaml` when you need fields such as the session key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.

## Open the project and select the instruction

- Open a session with `flowkit session open PROJECT`. Read the project route, the FlowKit guide, the inherited space rules and the project baseline in the first reply. Add `--context` when you need the project entry, including navigation and current work. Pass the returned `--session KEY` on subsequent commands. `flowkit context PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION 'FILE#/POINTER'` reads an exact installed resource or assembly.
- `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header` describes a choice, `skill brief` gives its input and result, and `skill describe` reads both. Use the full path from the catalog, including any ancestor qualifier or connection aliases.
- A fresh executor reads the selected occurrence with `skill instructions PROJECT OCCURRENCE`. A named part such as `--pointer /task` is available when declared by the extension. Read a tracked assignment by its work ID; use the relevant occurrence to obtain the method.
- Check the active work tree on entry. If the person says “continue” without specifying a branch, name the concrete remaining questions and ask which to resume.

## Keep a work tree

Create a work item when its question or outcome needs to be tracked independently. Give it a meaningful title and a one-line situation. Store the main question, description, and ordered questions when known. One conversation can contribute to several items; a work item can use several skills.

```bash
flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates are available"
flowkit work show PROJECT WORK
flowkit work start PROJECT WORK --note "Comparing update times"
flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation "Sample is ready"
flowkit work history PROJECT WORK
```

Read the returned short ID before referring to an item. Use `work update PROJECT WORK --revision N --situation "…"` to save a new observation, and `--questions` to replace the ordered list. Inspect `flowkit operations work.update` for the available fields. For projects with multiple agents, repeat an interrupted request with its original request ID; resolve a stale revision by reading the changed item before writing.

## Handoff and completion

Ask the authorized harness to launch the worker and give it the workspace, project, work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected full skill. A nested worker uses its immediate parent’s keys, the same source project and its own occurrence. Each worker uses its new session key on subsequent calls. A work item's parent and a session's parent describe independent relationships.

An active tree includes completed or cancelled children of open branches. An item has four statuses: open, in progress, done, or cancelled. Waiting for evidence or review is a situation on an in-progress item. Record the actual result with `flowkit close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children before closing their parent. Read finished roots with `work list PROJECT --all` or read an exact work ID. The work history preserves earlier situations.

Read the task-specific acceptance rules before closing. A code slice can explicitly require a human decision or permit completion after the agent's checks. When review was requested, keep the slice in progress and record what the human reviewed. Link published results by exact material reference.

## Read and deliver materials

Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources and relationships. Core supplies `core.note` and six directed relations. Domain types and their required properties come from installed packages. Read the selected type and relation rules and cite the precise version actually used. For each publication, request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role, template if supplied, and `map_revision` with `place … --map-revision N`. Attach the exact published reference to the work item and record its outcome. `material move` preserves identity, `material rename` publishes a new revision, and `material lineage` records split, merge or replacement. Forward the returned exact reference.

## Change a package selection or update the CLI

- Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact snapshots available. The project keeps its current selection until an upgrade is applied.
- Preview the exact `FROM` and `TO` packages and selected instances with `upgrade preview`. Read affected projects, preserved references, conflicts and any saved work that would lose its bindings. Pass the returned digest and the same inputs to `upgrade apply`. Keep the receipt for a verified return to the previous selection.
- For a new CLI binary, verify the exact artifact from an isolated environment and use `workspace inspect`. When the output identifies a supported legacy schema, stop using the older executable for that workspace and use `workspace adopt --expected-schema DIGEST`. Read the verified backup path and digest before operating on the adapted workspace.

## Set up a workspace or inspect history

`init DIR` creates a workspace with the declared built-in releases and reports the recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR` for a prepared instance. Re-register changed configuration with `--expected-config DIGEST`. Move an instance explicitly with `instance move` and its current digest. Build or edit the needed files in the local environment.

Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan DIGEST` to apply it. Use `--recursive` on both commands to select the project and its registered descendants. Normal FlowKit skill lookups remain available for the whole declared catalog.

`diagnostic report SESSION --output FILE` retrieves recorded commands, outputs, sources and historical snapshots. Use it when the user requests evidence of what FlowKit delivered or committed. For ordinary work, return the outcome, exact result reference, and any unresolved condition.

- [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff and completion examples.
- [Workspace and instruction routes](references/workspaces.md) covers setup, address selection, ancestry and recorded sessions.
- [Materials and publication](references/materials.md) covers exact references, relations, placement and compound completion.
- [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback receipt, compatibility check and backup.
````

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md)

- `pkg:core@0.3.0/skills/flowkit/SKILL.md#/body` ← `skill:/source#/body`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/body`

</details>

<details>
<summary>Фрагмент 6</summary>

```markdown
ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.
```

**Источник фрагмента**

Исходный файл · [instances/mock-root/project/shared.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-root/project/shared.md)

- `instance:mock-root/project/shared.md` ← `project/shared.md`

**Объявления сборки**

Исходный файл · [instances/mock-root/instance.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-root/instance.yaml)

- `instance:mock-root/instance.yaml#/context/views/shared`
- `instance:mock-root/instance.yaml#/context/views/shared/rules`

</details>

<details>
<summary>Фрагмент 7</summary>

```markdown
BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.
```

**Источник фрагмента**

Исходный файл · [instances/mock-branch/project/shared.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-branch/project/shared.md)

- `instance:mock-branch/project/shared.md` ← `project/shared.md`

**Объявления сборки**

Исходный файл · [instances/mock-branch/instance.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-branch/instance.yaml)

- `instance:mock-branch/instance.yaml#/context/views/shared`
- `instance:mock-branch/instance.yaml#/context/views/shared/rules`

</details>

<details>
<summary>Фрагмент 8</summary>

```markdown
ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную запись.
```

**Источник фрагмента**

Исходный файл · [instances/alpha/project/project.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/alpha/project/project.md)

- `instance:alpha/project/project.md` ← `project/project.md`

**Объявления сборки**

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/context/views/baseline`
- `instance:alpha/instance.yaml#/context/views/baseline/project`

</details>

<details>
<summary>Фрагмент 9</summary>

```markdown
ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.
```

**Источник фрагмента**

Исходный файл · [instances/alpha/project/style.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/alpha/project/style.md)

- `instance:alpha/project/style.md` ← `project/style.md`

**Объявления сборки**

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/context/views/baseline`
- `instance:alpha/instance.yaml#/context/views/baseline/style`

</details>

<details>
<summary>Фрагмент 10</summary>

```markdown
# Use the common ontology

A project instance owns its live map and policy. A note ID identifies a material through revisions and paths. An exact note reference pins the content and the relations of one edition. A graph target of kind `instance` identifies the project. To pin specific terms or an earlier statement about a project, refer to the exact note edition containing them.

Use `core.note@0.2.0` for general Markdown. A package can supply another exact type when its required attributes or permitted relation endpoints carry subject-specific meaning. Read the selected rules with the project's `placement context` before publishing. Retain the versions of sources you actually used.

Each graph edge has a direction and a declared exact relation ID. Use the content, meaning and version of each endpoint to verify your choice. The procedure for reading, revising and placing material is in [the material guide](../skills/flowkit/references/materials.md).
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/ontology.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/ontology.md)

- `pkg:core@0.2.0/instructions/ontology.md` ← `instructions/ontology.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/overview` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

</details>

<details>
<summary>Фрагмент 11</summary>

````markdown
# Materials and versions

A material's ID is stable across revisions. Use `read INSTANCE ID@VERSION` for the edition you actually received or intend to cite. Use `graph INSTANCE ID@VERSION` to examine exact edges. `--direction incoming|outgoing|both`, `--scope current|history` and `--relation EXACT_TYPE` select the graph view. A relation target may stay historical even though the current map contains a newer edition.

Published notes have a Markdown body and typed frontmatter with `id`, `version`, `type`, `relations`, and type-specific attributes when permitted. The foundational type `core.note@0.2.0` needs no attributes. Read the type and relation instructions for other kinds. Use `{kind: note, id: ID, version: N}` for an exact note target or `{kind: instance, id: PROJECT}` for a permitted project target.

| Relation | Direction |
|---|---|
| `core.based_on` | This material uses an identified source or decision. |
| `core.part_of` | This part belongs to the target whole. |
| `core.requires` | This material depends on the target to be understood, applied, or completed. |
| `core.refines` | This material makes a target statement more precise while retaining its meaning. |
| `core.illustrates` | This example demonstrates a target idea or behavior. |
| `core.about` | The target is a main subject of this material. |

Use the exact definition ID, including its version, in `relations`. Markdown links are readable navigation. Graph edges require explicit relation declarations.

## Publish into a registered role

```bash
flowkit placement context INSTANCE --role ROLE --type EXACT_TYPE
flowkit place INSTANCE draft.md --to materials/title.md --role ROLE --type EXACT_TYPE --map-revision N
flowkit read INSTANCE ID@VERSION
```

Choose the recipient and role from the assignment. Use the returned rules, template when present, and `map_revision`. The destination is instance-relative. Supply required metadata and a nonempty body. For a new revision, retain the established path, ID and type and set `based_on` to the current edition. Omit the published `version` in a draft. If the role, map revision or material version changed, read the latest context and reconcile before retrying.

## Publish a report with completion

Prepare the ordinary result and a separate publication request. Omit the reserved field from the result. FlowKit inserts the exact reference before validating the transition.

```yaml
draft: report.md                  # Reads the report from the command's working directory.
to: materials/report.md           # Selects the path under the target instance.
role: reports                     # Selects its declared publication role.
type: core.note@0.2.0             # Chooses the exact allowed type.
expected_map_revision: 3          # Protects the current material map.
result_field: report              # Receives the exact {id, version} in the result.
```

Use `work finish TARGET WORK --revision N --result-file result.yaml --publish-file publication.yaml` with the applicable state and plan selectors. Work, plan, map and material revisions commit together. When an already published report is the result, pass its exact reference using the workflow's result contract.

Use `material move INSTANCE ID@VERSION --to RELPATH --role ROLE --map-revision N` to record a new location. `material rename INSTANCE ID@VERSION --title TITLE --map-revision N` creates a titled revision. To record a split, merge or replacement, read the exact from/to editions and use `material lineage` with the appropriate `--kind`, repeated `--from` and `--to` arguments, and the reason.
````

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/materials.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/materials.md)

- `pkg:core@0.2.0/skills/flowkit/references/materials.md` ← `skills/flowkit/references/materials.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/materials` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

</details>

<details>
<summary>Фрагмент 12</summary>

```markdown
Сформулируйте один вопрос, дайте проверяемое объяснение и свяжите его с точными использованными материалами.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/types/core.note%400.2.0/instructions/rule/text` ← `ontology/definitions.yaml#/types/core.note@0.2.0/instructions`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/note` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/types/core.note%400.2.0/instructions` ← `ontology/definitions.yaml#/types/core.note@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/types/core.note%400.2.0/instructions/rule` ← `ontology/definitions.yaml#/types/core.note@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 13</summary>

```markdown
# core.based_on

The source uses the target as evidence, a decision, or earlier content that shaped it. Point from an explanation or result to the exact edition actually used. Confirm that the target supplies a fact, constraint or decision relevant to the source. When a later target edition appears, the existing relationship remains pinned to the original.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/based_on.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/based_on.md)

- `pkg:core@0.2.0/instructions/relations/based_on.md` ← `../instructions/relations/based_on.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/based_on` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.based_on%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.based_on@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.based_on%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.based_on@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 14</summary>

```markdown
# core.part_of

The source is a component of the whole named by the target. Point from a component such as a placement rule to the contract that includes it. Check the target edition when updating the current hierarchy.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/part_of.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/part_of.md)

- `pkg:core@0.2.0/instructions/relations/part_of.md` ← `../instructions/relations/part_of.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/part_of` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.part_of%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.part_of@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.part_of%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.part_of@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 15</summary>

```markdown
# core.requires

The target supplies something needed to understand, apply or complete the source. Point from the dependent material to the exact prerequisite. State what depends on it and under which conditions the dependency applies.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/requires.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/requires.md)

- `pkg:core@0.2.0/instructions/relations/requires.md` ← `../instructions/relations/requires.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/requires` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.requires%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.requires@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.requires%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.requires@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 16</summary>

```markdown
# core.refines

The source makes a statement in the target more precise while retaining its meaning. Point from the specific explanation to the exact earlier statement. Identify the question being narrowed and preserve the applicable boundaries.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/refines.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/refines.md)

- `pkg:core@0.2.0/instructions/relations/refines.md` ← `../instructions/relations/refines.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/refines` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.refines%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.refines@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.refines%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.refines@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 17</summary>

```markdown
# core.illustrates

The source is a concrete example of the target's idea, pattern or behavior. Point from the example to the exact statement illustrated. Give the relevant inputs and observations so the reader can tell what the example demonstrates.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/illustrates.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/illustrates.md)

- `pkg:core@0.2.0/instructions/relations/illustrates.md` ← `../instructions/relations/illustrates.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/illustrates` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.illustrates%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.illustrates@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.illustrates%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.illustrates@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 18</summary>

```markdown
# core.about

The target is a main subject of the source. A review of a registered project's readiness can target that instance. A document examining a particular result can target its exact note edition. Choose the subject whose identity the reader needs to recover.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/about.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/about.md)

- `pkg:core@0.2.0/instructions/relations/about.md` ← `../instructions/relations/about.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/about` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.about%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.about@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.about%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.about@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 19</summary>

```markdown
BETA-LOCAL-STYLE. Передавай факт совпадения отдельным полем matches.
```

**Источник фрагмента**

Исходный файл · [instances/beta-local/project/style.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/beta-local/project/style.md)

- `instance:beta-local/project/style.md` ← `instance:/project/style.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/owner` ← `#/shared/worker-full`

</details>

<details>
<summary>Фрагмент 20</summary>

```markdown
BETA-ONTOLOGY. Отчёт фиксирует ожидаемое и прочитанное значения и итог независимой проверки.
```

**Источник фрагмента**

Исходный файл · [mock-beta/instructions/ontology.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/instructions/ontology.md)

- `pkg:mock-beta@0.2.0/instructions/ontology.md` ← `instructions/ontology.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/ontology` ← `#/shared/worker-full`

</details>

<details>
<summary>Фрагмент 21</summary>

```markdown
BETA-PACKAGE-STYLE. Пиши поля результата буквально и передавай matches как boolean.
```

**Источник фрагмента**

Исходный файл · [mock-beta/instructions/style.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/instructions/style.md)

- `pkg:mock-beta@0.2.0/instructions/style.md` ← `instructions/style.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/style` ← `#/shared/worker-full`

</details>

<details>
<summary>Фрагмент 22</summary>

```markdown
Проверка — проект alpha, владелец beta-local, вхождение create-marker.marker.inspect.check.
Если общий контекст уже получен, возьми команду `flowkit work instructions`
из сохранённой работы у beta-local и добавь `--pointer /task`.
В зарегистрированной сессии передай её ключ через `--session`.
```

**Шаблон**

Исходный файл · [mock-beta/templates/verification.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/templates/verification.md)

- `pkg:mock-beta@0.2.0/templates/verification.md` ← `templates/verification.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/scope` ← `#/shared/worker-full`

<details>
<summary>Значения шаблона</summary>

```yaml
project: alpha
owner: beta-local
occurrence: create-marker.marker.inspect.check
```

</details>

</details>

<details>
<summary>Фрагмент 23</summary>

```markdown
- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/header` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header` ← `skill:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header/identity` ← `skill:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/identity` ← `#/shared/identity`

**Выбранные поля источников**

Исходный файл · [mock-beta/skills/verify-marker/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/verify-marker/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/name` ← `skills/verify-marker/SKILL.md`
- `pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/description` ← `skills/verify-marker/SKILL.md`

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: verify-marker
  description: Независимо читает файл и сравнивает его с ожиданием.
  path: create-marker.marker.inspect.check
  source: pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f
```

</details>

</details>

<details>
<summary>Фрагмент 24</summary>

```markdown
- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session 7ea1642aa52c46b9ab32f681de66852f

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/header` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header` ← `skill:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header/children` ← `skill:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/children` ← `#/shared/children`

**Выбранные поля источников**

Исходный файл · [mock-beta/skills/compare/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/compare/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/name` ← `skills/compare/SKILL.md`
- `pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/description` ← `skills/compare/SKILL.md`

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: compare
  description: Сравнивает прочитанные строки с точным ожидаемым значением.
  path: create-marker.marker.inspect.check.compare
  source: pkg:mock-beta@0.2.0/skills/compare/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.inspect.check.compare --session 7ea1642aa52c46b9ab32f681de66852f
```

</details>

</details>

<details>
<summary>Фрагмент 25</summary>

```markdown
- inspect (create-marker.marker.inspect) — Передаёт независимому исполнителю сверку метки.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect --session 7ea1642aa52c46b9ab32f681de66852f

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/brief` ← `#/shared/worker-full`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief/parent` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/views/header` ← `parent:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/views/header/identity` ← `parent:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/identity` ← `#/shared/identity`

**Выбранные поля источников**

Исходный файл · [mock-alpha/skills/inspect/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/skills/inspect/SKILL.md)

- `pkg:mock-alpha@0.2.0/skills/inspect/SKILL.md#/frontmatter/name` ← `skills/inspect/SKILL.md`
- `pkg:mock-alpha@0.2.0/skills/inspect/SKILL.md#/frontmatter/description` ← `skills/inspect/SKILL.md`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/use/inspect`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: inspect
  description: Передаёт независимому исполнителю сверку метки.
  path: create-marker.marker.inspect
  source: pkg:mock-alpha@0.2.0/skills/inspect/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.inspect --session 7ea1642aa52c46b9ab32f681de66852f
```

</details>

</details>

<details>
<summary>Фрагмент 26</summary>

```markdown
- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f
- verify-copy (create-marker.marker.inspect.check-copy) — Проверяет точность двух последовательных чтений.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check-copy --session 7ea1642aa52c46b9ab32f681de66852f

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/brief` ← `#/shared/worker-full`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief/parent` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/views/header` ← `parent:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/views/header/children` ← `parent:/header`
- `pkg:mock-alpha@0.2.0/process.yaml#/shared/children` ← `#/shared/children`

**Выбранные поля источников**

Исходный файл · [mock-beta/skills/verify-marker/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/verify-marker/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/name` ← `skills/verify-marker/SKILL.md`
- `pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/description` ← `skills/verify-marker/SKILL.md`

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-copy`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check-copy`

Исходный файл · [mock-beta/skills/verify-copy/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/verify-copy/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/verify-copy/SKILL.md#/frontmatter/name` ← `skills/verify-copy/SKILL.md`
- `pkg:mock-beta@0.2.0/skills/verify-copy/SKILL.md#/frontmatter/description` ← `skills/verify-copy/SKILL.md`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: verify-marker
  description: Независимо читает файл и сравнивает его с ожиданием.
  path: create-marker.marker.inspect.check
  source: pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f
- name: verify-copy
  description: Проверяет точность двух последовательных чтений.
  path: create-marker.marker.inspect.check-copy
  source: pkg:mock-beta@0.2.0/skills/verify-copy/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.inspect.check-copy --session 7ea1642aa52c46b9ab32f681de66852f
```

</details>

</details>

<details>
<summary>Фрагмент 27</summary>

```markdown
Вход — path, expected и origin (project, work, occurrence).
```

**Источник фрагмента**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief/input/text` ← `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/brief` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief/input` ← `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief/beta` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 28</summary>

```markdown
Выход — path, actual и matches; при публикации добавляется точная ссылка report.
```

**Источник фрагмента**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief/output/text` ← `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/brief` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief/output` ← `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief/beta` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 29</summary>

```markdown
Открой сохранённую work; прочитай файл в UTF-8 средствами среды; передай результат compare.
```

**Источник фрагмента**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief/rules/text` ← `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/brief` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief/rules` ← `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief/beta` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 30</summary>

```markdown
ALPHA-HANDOFF. Передай beta-local точные path и expected, проект и ID исходной работы. Сохрани создаваемую проверку с проектом alpha и полным выбранным вхождением; используй тот же путь в origin.occurrence. Верни actual без изменений и matches под именем verified.
```

**Источник фрагмента**

Исходный файл · [mock-alpha/instructions/handoff.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/instructions/handoff.md)

- `pkg:mock-alpha@0.2.0/instructions/handoff.md` ← `instructions/handoff.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/brief` ← `#/shared/worker-full`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief` ← `skill:/brief`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check/views/brief/handoff` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 31</summary>

```markdown

Прочитай сохранённый input. Открой compare, прочитай файл одним вызовом своего инструмента и верни path, actual и matches.
```

**Источник фрагмента**

Исходный файл · [mock-beta/skills/verify-marker/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/verify-marker/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/body` ← `skill:/source#/body`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/body` ← `#/shared/worker-full`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · none

<details>
<summary>Дословный stdout</summary>

````markdown
Opened session `7ea1642aa52c46b9ab32f681de66852f` for `alpha`.
Project route — `mock-root → mock-branch → alpha`.
Executor — `beta-local`.
Skill — `create-marker.marker.inspect.check` · package `mock-beta@0.2.0` · owner `beta-local`.

- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume saved work, coordinate an assigned collaborator, and read or publish exact material versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session 7ea1642aa52c46b9ab32f681de66852f

Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.

Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.

Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое исполнение проверяются отдельно.

# Work with FlowKit

FlowKit delivers a project's declared instructions, assignments, and information in readable answers. It manages saved work, plans, and versioned materials while you carry out external work using your agent environment.

Find the workspace and instance specified by the user or handoff. Run from that workspace or put `--workspace PATH` before the command. `flowkit instances` lists registered IDs, exact packages, paths, and entry commands. Match the project before acting. `flowkit operations` lists public operations, and `flowkit operations NAME` and `flowkit COMMAND --help` show inputs and errors. Use the default readable output for ordinary work and global `--format yaml` when you need fields such as the session key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.

## Open the project and select the instruction

- Open a session with `flowkit session open PROJECT`. Read the project route, the FlowKit guide, the inherited space rules and the project baseline in the first reply. Add `--context` when you need the project entry, including navigation and current work. Pass the returned `--session KEY` on subsequent commands. `flowkit context PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION 'FILE#/POINTER'` reads an exact installed resource or assembly.
- `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header` describes a choice, `skill brief` gives its input and result, and `skill describe` reads both. Use the full path from the catalog, including any ancestor qualifier or connection aliases.
- A fresh executor reads the selected occurrence with `skill instructions PROJECT OCCURRENCE`. A named part such as `--pointer /task` is available when declared by the extension. Read a tracked assignment by its work ID; use the relevant occurrence to obtain the method.
- Check the active work tree on entry. If the person says “continue” without specifying a branch, name the concrete remaining questions and ask which to resume.

## Keep a work tree

Create a work item when its question or outcome needs to be tracked independently. Give it a meaningful title and a one-line situation. Store the main question, description, and ordered questions when known. One conversation can contribute to several items; a work item can use several skills.

```bash
flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates are available"
flowkit work show PROJECT WORK
flowkit work start PROJECT WORK --note "Comparing update times"
flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation "Sample is ready"
flowkit work history PROJECT WORK
```

Read the returned short ID before referring to an item. Use `work update PROJECT WORK --revision N --situation "…"` to save a new observation, and `--questions` to replace the ordered list. Inspect `flowkit operations work.update` for the available fields. For projects with multiple agents, repeat an interrupted request with its original request ID; resolve a stale revision by reading the changed item before writing.

## Handoff and completion

Ask the authorized harness to launch the worker and give it the workspace, project, work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected full skill. A nested worker uses its immediate parent’s keys, the same source project and its own occurrence. Each worker uses its new session key on subsequent calls. A work item's parent and a session's parent describe independent relationships.

An active tree includes completed or cancelled children of open branches. An item has four statuses: open, in progress, done, or cancelled. Waiting for evidence or review is a situation on an in-progress item. Record the actual result with `flowkit close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children before closing their parent. Read finished roots with `work list PROJECT --all` or read an exact work ID. The work history preserves earlier situations.

Read the task-specific acceptance rules before closing. A code slice can explicitly require a human decision or permit completion after the agent's checks. When review was requested, keep the slice in progress and record what the human reviewed. Link published results by exact material reference.

## Read and deliver materials

Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources and relationships. Core supplies `core.note` and six directed relations. Domain types and their required properties come from installed packages. Read the selected type and relation rules and cite the precise version actually used. For each publication, request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role, template if supplied, and `map_revision` with `place … --map-revision N`. Attach the exact published reference to the work item and record its outcome. `material move` preserves identity, `material rename` publishes a new revision, and `material lineage` records split, merge or replacement. Forward the returned exact reference.

## Change a package selection or update the CLI

- Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact snapshots available. The project keeps its current selection until an upgrade is applied.
- Preview the exact `FROM` and `TO` packages and selected instances with `upgrade preview`. Read affected projects, preserved references, conflicts and any saved work that would lose its bindings. Pass the returned digest and the same inputs to `upgrade apply`. Keep the receipt for a verified return to the previous selection.
- For a new CLI binary, verify the exact artifact from an isolated environment and use `workspace inspect`. When the output identifies a supported legacy schema, stop using the older executable for that workspace and use `workspace adopt --expected-schema DIGEST`. Read the verified backup path and digest before operating on the adapted workspace.

## Set up a workspace or inspect history

`init DIR` creates a workspace with the declared built-in releases and reports the recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR` for a prepared instance. Re-register changed configuration with `--expected-config DIGEST`. Move an instance explicitly with `instance move` and its current digest. Build or edit the needed files in the local environment.

Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan DIGEST` to apply it. Use `--recursive` on both commands to select the project and its registered descendants. Normal FlowKit skill lookups remain available for the whole declared catalog.

`diagnostic report SESSION --output FILE` retrieves recorded commands, outputs, sources and historical snapshots. Use it when the user requests evidence of what FlowKit delivered or committed. For ordinary work, return the outcome, exact result reference, and any unresolved condition.

- [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff and completion examples.
- [Workspace and instruction routes](references/workspaces.md) covers setup, address selection, ancestry and recorded sessions.
- [Materials and publication](references/materials.md) covers exact references, relations, placement and compound completion.
- [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback receipt, compatibility check and backup.

ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.

BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.

ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную запись.

ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.

# Use the common ontology

A project instance owns its live map and policy. A note ID identifies a material through revisions and paths. An exact note reference pins the content and the relations of one edition. A graph target of kind `instance` identifies the project. To pin specific terms or an earlier statement about a project, refer to the exact note edition containing them.

Use `core.note@0.2.0` for general Markdown. A package can supply another exact type when its required attributes or permitted relation endpoints carry subject-specific meaning. Read the selected rules with the project's `placement context` before publishing. Retain the versions of sources you actually used.

Each graph edge has a direction and a declared exact relation ID. Use the content, meaning and version of each endpoint to verify your choice. The procedure for reading, revising and placing material is in [the material guide](../skills/flowkit/references/materials.md).

# Materials and versions

A material's ID is stable across revisions. Use `read INSTANCE ID@VERSION` for the edition you actually received or intend to cite. Use `graph INSTANCE ID@VERSION` to examine exact edges. `--direction incoming|outgoing|both`, `--scope current|history` and `--relation EXACT_TYPE` select the graph view. A relation target may stay historical even though the current map contains a newer edition.

Published notes have a Markdown body and typed frontmatter with `id`, `version`, `type`, `relations`, and type-specific attributes when permitted. The foundational type `core.note@0.2.0` needs no attributes. Read the type and relation instructions for other kinds. Use `{kind: note, id: ID, version: N}` for an exact note target or `{kind: instance, id: PROJECT}` for a permitted project target.

| Relation | Direction |
|---|---|
| `core.based_on` | This material uses an identified source or decision. |
| `core.part_of` | This part belongs to the target whole. |
| `core.requires` | This material depends on the target to be understood, applied, or completed. |
| `core.refines` | This material makes a target statement more precise while retaining its meaning. |
| `core.illustrates` | This example demonstrates a target idea or behavior. |
| `core.about` | The target is a main subject of this material. |

Use the exact definition ID, including its version, in `relations`. Markdown links are readable navigation. Graph edges require explicit relation declarations.

## Publish into a registered role

```bash
flowkit placement context INSTANCE --role ROLE --type EXACT_TYPE
flowkit place INSTANCE draft.md --to materials/title.md --role ROLE --type EXACT_TYPE --map-revision N
flowkit read INSTANCE ID@VERSION
```

Choose the recipient and role from the assignment. Use the returned rules, template when present, and `map_revision`. The destination is instance-relative. Supply required metadata and a nonempty body. For a new revision, retain the established path, ID and type and set `based_on` to the current edition. Omit the published `version` in a draft. If the role, map revision or material version changed, read the latest context and reconcile before retrying.

## Publish a report with completion

Prepare the ordinary result and a separate publication request. Omit the reserved field from the result. FlowKit inserts the exact reference before validating the transition.

```yaml
draft: report.md                  # Reads the report from the command's working directory.
to: materials/report.md           # Selects the path under the target instance.
role: reports                     # Selects its declared publication role.
type: core.note@0.2.0             # Chooses the exact allowed type.
expected_map_revision: 3          # Protects the current material map.
result_field: report              # Receives the exact {id, version} in the result.
```

Use `work finish TARGET WORK --revision N --result-file result.yaml --publish-file publication.yaml` with the applicable state and plan selectors. Work, plan, map and material revisions commit together. When an already published report is the result, pass its exact reference using the workflow's result contract.

Use `material move INSTANCE ID@VERSION --to RELPATH --role ROLE --map-revision N` to record a new location. `material rename INSTANCE ID@VERSION --title TITLE --map-revision N` creates a titled revision. To record a split, merge or replacement, read the exact from/to editions and use `material lineage` with the appropriate `--kind`, repeated `--from` and `--to` arguments, and the reason.

Сформулируйте один вопрос, дайте проверяемое объяснение и свяжите его с точными использованными материалами.

# core.based_on

The source uses the target as evidence, a decision, or earlier content that shaped it. Point from an explanation or result to the exact edition actually used. Confirm that the target supplies a fact, constraint or decision relevant to the source. When a later target edition appears, the existing relationship remains pinned to the original.

# core.part_of

The source is a component of the whole named by the target. Point from a component such as a placement rule to the contract that includes it. Check the target edition when updating the current hierarchy.

# core.requires

The target supplies something needed to understand, apply or complete the source. Point from the dependent material to the exact prerequisite. State what depends on it and under which conditions the dependency applies.

# core.refines

The source makes a statement in the target more precise while retaining its meaning. Point from the specific explanation to the exact earlier statement. Identify the question being narrowed and preserve the applicable boundaries.

# core.illustrates

The source is a concrete example of the target's idea, pattern or behavior. Point from the example to the exact statement illustrated. Give the relevant inputs and observations so the reader can tell what the example demonstrates.

# core.about

The target is a main subject of the source. A review of a registered project's readiness can target that instance. A document examining a particular result can target its exact note edition. Choose the subject whose identity the reader needs to recover.

BETA-LOCAL-STYLE. Передавай факт совпадения отдельным полем matches.

BETA-ONTOLOGY. Отчёт фиксирует ожидаемое и прочитанное значения и итог независимой проверки.

BETA-PACKAGE-STYLE. Пиши поля результата буквально и передавай matches как boolean.

Проверка — проект alpha, владелец beta-local, вхождение create-marker.marker.inspect.check.
Если общий контекст уже получен, возьми команду `flowkit work instructions`
из сохранённой работы у beta-local и добавь `--pointer /task`.
В зарегистрированной сессии передай её ключ через `--session`.

- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f

- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session 7ea1642aa52c46b9ab32f681de66852f

- inspect (create-marker.marker.inspect) — Передаёт независимому исполнителю сверку метки.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect --session 7ea1642aa52c46b9ab32f681de66852f

- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f
- verify-copy (create-marker.marker.inspect.check-copy) — Проверяет точность двух последовательных чтений.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check-copy --session 7ea1642aa52c46b9ab32f681de66852f

Вход — path, expected и origin (project, work, occurrence).

Выход — path, actual и matches; при публикации добавляется точная ссылка report.

Открой сохранённую work; прочитай файл в UTF-8 средствами среды; передай результат compare.

ALPHA-HANDOFF. Передай beta-local точные path и expected, проект и ID исходной работы. Сохрани создаваемую проверку с проектом alpha и полным выбранным вхождением; используй тот же путь в origin.occurrence. Верни actual без изменений и matches под именем verified.

Прочитай сохранённый input. Открой compare, прочитай файл одним вызовом своего инструмента и верни path, actual и matches.
````

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
```

#### Экземпляр `beta-local`

Ресурсы состояния или дорожной карты не объявлены.

#### Экземпляр `mock-branch`

Ресурсы состояния или дорожной карты не объявлены.

#### Экземпляр `mock-root`

Ресурсы состояния или дорожной карты не объявлены.

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace session open alpha --parent 4ad6f52ab1e845798f61fe4f024c1888 --parent-call 4d0f58dad8b64da4a459d0a4615b9286 --skill create-marker.marker.inspect.check
```

```yaml
instance: alpha
skill: create-marker.marker.inspect.check
parent: 4ad6f52ab1e845798f61fe4f024c1888
```

Зафиксированный результат

````yaml
session: 7ea1642aa52c46b9ab32f681de66852f
instance: alpha
project: alpha
route:
- mock-root
- mock-branch
- alpha
executor: beta-local
selection:
  project: alpha
  occurrence: create-marker.marker.inspect.check
  owner: beta-local
  package: mock-beta@0.2.0
  definition: verify-marker
  bindings:
  - kind: use
    owner: alpha
    alias: marker
    declaration: pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker
    target_owner: alpha
    target_package: mock-alpha@0.2.0
    target_definition: marker
  - kind: use
    owner: alpha
    alias: inspect
    declaration: pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/use/inspect
    target_owner: alpha
    target_package: mock-alpha@0.2.0
    target_definition: inspect
  - kind: connection
    owner: alpha
    alias: verifier
    target: beta-local
  - kind: use
    owner: alpha
    alias: check
    declaration: pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check
    target_owner: beta-local
    target_package: mock-beta@0.2.0
    target_definition: verify-marker
text: '- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume
  saved work, coordinate an assigned collaborator, and read or publish exact material
  versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions
  pkg:core@0.3.0 ''process.yaml#/skills/flowkit/views/full'' --session 7ea1642aa52c46b9ab32f681de66852f


  Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.


  Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.


  Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое
  исполнение проверяются отдельно.


  # Work with FlowKit


  FlowKit delivers a project''s declared instructions, assignments, and information
  in readable answers. It manages saved work, plans, and versioned materials while
  you carry out external work using your agent environment.


  Find the workspace and instance specified by the user or handoff. Run from that
  workspace or put `--workspace PATH` before the command. `flowkit instances` lists
  registered IDs, exact packages, paths, and entry commands. Match the project before
  acting. `flowkit operations` lists public operations, and `flowkit operations NAME`
  and `flowkit COMMAND --help` show inputs and errors. Use the default readable output
  for ordinary work and global `--format yaml` when you need fields such as the session
  key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.


  ## Open the project and select the instruction


  - Open a session with `flowkit session open PROJECT`. Read the project route, the
  FlowKit guide, the inherited space rules and the project baseline in the first reply.
  Add `--context` when you need the project entry, including navigation and current
  work. Pass the returned `--session KEY` on subsequent commands. `flowkit context
  PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION
  ''FILE#/POINTER''` reads an exact installed resource or assembly.

  - `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header`
  describes a choice, `skill brief` gives its input and result, and `skill describe`
  reads both. Use the full path from the catalog, including any ancestor qualifier
  or connection aliases.

  - A fresh executor reads the selected occurrence with `skill instructions PROJECT
  OCCURRENCE`. A named part such as `--pointer /task` is available when declared by
  the extension. Read a tracked assignment by its work ID; use the relevant occurrence
  to obtain the method.

  - Check the active work tree on entry. If the person says “continue” without specifying
  a branch, name the concrete remaining questions and ask which to resume.


  ## Keep a work tree


  Create a work item when its question or outcome needs to be tracked independently.
  Give it a meaningful title and a one-line situation. Store the main question, description,
  and ordered questions when known. One conversation can contribute to several items;
  a work item can use several skills.


  ```bash

  flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates
  are available"

  flowkit work show PROJECT WORK

  flowkit work start PROJECT WORK --note "Comparing update times"

  flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation
  "Sample is ready"

  flowkit work history PROJECT WORK

  ```


  Read the returned short ID before referring to an item. Use `work update PROJECT
  WORK --revision N --situation "…"` to save a new observation, and `--questions`
  to replace the ordered list. Inspect `flowkit operations work.update` for the available
  fields. For projects with multiple agents, repeat an interrupted request with its
  original request ID; resolve a stale revision by reading the changed item before
  writing.


  ## Handoff and completion


  Ask the authorized harness to launch the worker and give it the workspace, project,
  work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions
  and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION
  --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected
  full skill. A nested worker uses its immediate parent’s keys, the same source project
  and its own occurrence. Each worker uses its new session key on subsequent calls.
  A work item''s parent and a session''s parent describe independent relationships.


  An active tree includes completed or cancelled children of open branches. An item
  has four statuses: open, in progress, done, or cancelled. Waiting for evidence or
  review is a situation on an in-progress item. Record the actual result with `flowkit
  close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note
  "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children
  before closing their parent. Read finished roots with `work list PROJECT --all`
  or read an exact work ID. The work history preserves earlier situations.


  Read the task-specific acceptance rules before closing. A code slice can explicitly
  require a human decision or permit completion after the agent''s checks. When review
  was requested, keep the slice in progress and record what the human reviewed. Link
  published results by exact material reference.


  ## Read and deliver materials


  Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources
  and relationships. Core supplies `core.note` and six directed relations. Domain
  types and their required properties come from installed packages. Read the selected
  type and relation rules and cite the precise version actually used. For each publication,
  request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role,
  template if supplied, and `map_revision` with `place … --map-revision N`. Attach
  the exact published reference to the work item and record its outcome. `material
  move` preserves identity, `material rename` publishes a new revision, and `material
  lineage` records split, merge or replacement. Forward the returned exact reference.


  ## Change a package selection or update the CLI


  - Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact
  snapshots available. The project keeps its current selection until an upgrade is
  applied.

  - Preview the exact `FROM` and `TO` packages and selected instances with `upgrade
  preview`. Read affected projects, preserved references, conflicts and any saved
  work that would lose its bindings. Pass the returned digest and the same inputs
  to `upgrade apply`. Keep the receipt for a verified return to the previous selection.

  - For a new CLI binary, verify the exact artifact from an isolated environment and
  use `workspace inspect`. When the output identifies a supported legacy schema, stop
  using the older executable for that workspace and use `workspace adopt --expected-schema
  DIGEST`. Read the verified backup path and digest before operating on the adapted
  workspace.


  ## Set up a workspace or inspect history


  `init DIR` creates a workspace with the declared built-in releases and reports the
  recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR`
  for a prepared instance. Re-register changed configuration with `--expected-config
  DIGEST`. Move an instance explicitly with `instance move` and its current digest.
  Build or edit the needed files in the local environment.


  Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills
  preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan
  DIGEST` to apply it. Use `--recursive` on both commands to select the project and
  its registered descendants. Normal FlowKit skill lookups remain available for the
  whole declared catalog.


  `diagnostic report SESSION --output FILE` retrieves recorded commands, outputs,
  sources and historical snapshots. Use it when the user requests evidence of what
  FlowKit delivered or committed. For ordinary work, return the outcome, exact result
  reference, and any unresolved condition.


  - [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff
  and completion examples.

  - [Workspace and instruction routes](references/workspaces.md) covers setup, address
  selection, ancestry and recorded sessions.

  - [Materials and publication](references/materials.md) covers exact references,
  relations, placement and compound completion.

  - [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback
  receipt, compatibility check and backup.


  ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.


  BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.


  ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную
  запись.


  ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.


  # Use the common ontology


  A project instance owns its live map and policy. A note ID identifies a material
  through revisions and paths. An exact note reference pins the content and the relations
  of one edition. A graph target of kind `instance` identifies the project. To pin
  specific terms or an earlier statement about a project, refer to the exact note
  edition containing them.


  Use `core.note@0.2.0` for general Markdown. A package can supply another exact type
  when its required attributes or permitted relation endpoints carry subject-specific
  meaning. Read the selected rules with the project''s `placement context` before
  publishing. Retain the versions of sources you actually used.


  Each graph edge has a direction and a declared exact relation ID. Use the content,
  meaning and version of each endpoint to verify your choice. The procedure for reading,
  revising and placing material is in [the material guide](../skills/flowkit/references/materials.md).


  # Materials and versions


  A material''s ID is stable across revisions. Use `read INSTANCE ID@VERSION` for
  the edition you actually received or intend to cite. Use `graph INSTANCE ID@VERSION`
  to examine exact edges. `--direction incoming|outgoing|both`, `--scope current|history`
  and `--relation EXACT_TYPE` select the graph view. A relation target may stay historical
  even though the current map contains a newer edition.


  Published notes have a Markdown body and typed frontmatter with `id`, `version`,
  `type`, `relations`, and type-specific attributes when permitted. The foundational
  type `core.note@0.2.0` needs no attributes. Read the type and relation instructions
  for other kinds. Use `{kind: note, id: ID, version: N}` for an exact note target
  or `{kind: instance, id: PROJECT}` for a permitted project target.


  | Relation | Direction |

  |---|---|

  | `core.based_on` | This material uses an identified source or decision. |

  | `core.part_of` | This part belongs to the target whole. |

  | `core.requires` | This material depends on the target to be understood, applied,
  or completed. |

  | `core.refines` | This material makes a target statement more precise while retaining
  its meaning. |

  | `core.illustrates` | This example demonstrates a target idea or behavior. |

  | `core.about` | The target is a main subject of this material. |


  Use the exact definition ID, including its version, in `relations`. Markdown links
  are readable navigation. Graph edges require explicit relation declarations.


  ## Publish into a registered role


  ```bash

  flowkit placement context INSTANCE --role ROLE --type EXACT_TYPE

  flowkit place INSTANCE draft.md --to materials/title.md --role ROLE --type EXACT_TYPE
  --map-revision N

  flowkit read INSTANCE ID@VERSION

  ```


  Choose the recipient and role from the assignment. Use the returned rules, template
  when present, and `map_revision`. The destination is instance-relative. Supply required
  metadata and a nonempty body. For a new revision, retain the established path, ID
  and type and set `based_on` to the current edition. Omit the published `version`
  in a draft. If the role, map revision or material version changed, read the latest
  context and reconcile before retrying.


  ## Publish a report with completion


  Prepare the ordinary result and a separate publication request. Omit the reserved
  field from the result. FlowKit inserts the exact reference before validating the
  transition.


  ```yaml

  draft: report.md                  # Reads the report from the command''s working
  directory.

  to: materials/report.md           # Selects the path under the target instance.

  role: reports                     # Selects its declared publication role.

  type: core.note@0.2.0             # Chooses the exact allowed type.

  expected_map_revision: 3          # Protects the current material map.

  result_field: report              # Receives the exact {id, version} in the result.

  ```


  Use `work finish TARGET WORK --revision N --result-file result.yaml --publish-file
  publication.yaml` with the applicable state and plan selectors. Work, plan, map
  and material revisions commit together. When an already published report is the
  result, pass its exact reference using the workflow''s result contract.


  Use `material move INSTANCE ID@VERSION --to RELPATH --role ROLE --map-revision N`
  to record a new location. `material rename INSTANCE ID@VERSION --title TITLE --map-revision
  N` creates a titled revision. To record a split, merge or replacement, read the
  exact from/to editions and use `material lineage` with the appropriate `--kind`,
  repeated `--from` and `--to` arguments, and the reason.


  Сформулируйте один вопрос, дайте проверяемое объяснение и свяжите его с точными
  использованными материалами.


  # core.based_on


  The source uses the target as evidence, a decision, or earlier content that shaped
  it. Point from an explanation or result to the exact edition actually used. Confirm
  that the target supplies a fact, constraint or decision relevant to the source.
  When a later target edition appears, the existing relationship remains pinned to
  the original.


  # core.part_of


  The source is a component of the whole named by the target. Point from a component
  such as a placement rule to the contract that includes it. Check the target edition
  when updating the current hierarchy.


  # core.requires


  The target supplies something needed to understand, apply or complete the source.
  Point from the dependent material to the exact prerequisite. State what depends
  on it and under which conditions the dependency applies.


  # core.refines


  The source makes a statement in the target more precise while retaining its meaning.
  Point from the specific explanation to the exact earlier statement. Identify the
  question being narrowed and preserve the applicable boundaries.


  # core.illustrates


  The source is a concrete example of the target''s idea, pattern or behavior. Point
  from the example to the exact statement illustrated. Give the relevant inputs and
  observations so the reader can tell what the example demonstrates.


  # core.about


  The target is a main subject of the source. A review of a registered project''s
  readiness can target that instance. A document examining a particular result can
  target its exact note edition. Choose the subject whose identity the reader needs
  to recover.


  BETA-LOCAL-STYLE. Передавай факт совпадения отдельным полем matches.


  BETA-ONTOLOGY. Отчёт фиксирует ожидаемое и прочитанное значения и итог независимой
  проверки.


  BETA-PACKAGE-STYLE. Пиши поля результата буквально и передавай matches как boolean.


  Проверка — проект alpha, владелец beta-local, вхождение create-marker.marker.inspect.check.

  Если общий контекст уже получен, возьми команду `flowkit work instructions`

  из сохранённой работы у beta-local и добавь `--pointer /task`.

  В зарегистрированной сессии передай её ключ через `--session`.


  - verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и
  сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace
  skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f


  - compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные
  строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace
  skill instructions alpha create-marker.marker.inspect.check.compare --session 7ea1642aa52c46b9ab32f681de66852f


  - inspect (create-marker.marker.inspect) — Передаёт независимому исполнителю сверку
  метки.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
  alpha create-marker.marker.inspect --session 7ea1642aa52c46b9ab32f681de66852f


  - verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и
  сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace
  skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f

  - verify-copy (create-marker.marker.inspect.check-copy) — Проверяет точность двух
  последовательных чтений.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace
  skill instructions alpha create-marker.marker.inspect.check-copy --session 7ea1642aa52c46b9ab32f681de66852f


  Вход — path, expected и origin (project, work, occurrence).


  Выход — path, actual и matches; при публикации добавляется точная ссылка report.


  Открой сохранённую work; прочитай файл в UTF-8 средствами среды; передай результат
  compare.


  ALPHA-HANDOFF. Передай beta-local точные path и expected, проект и ID исходной работы.
  Сохрани создаваемую проверку с проектом alpha и полным выбранным вхождением; используй
  тот же путь в origin.occurrence. Верни actual без изменений и matches под именем
  verified.


  Прочитай сохранённый input. Открой compare, прочитай файл одним вызовом своего инструмента
  и верни path, actual и matches.

  '
````

</details>

</details>

<a id="call-5.2"></a>

<details>
<summary>5.2 · flowkit work show alpha w2</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/resources`

Исходный файл · [instances/alpha/work/tree.yaml](#mock-source-d0e78507a0087e1a65f8c8df56ab1a6cd494a6f63132fbdb8e1afe177674bb1a)

- `instance:alpha/work/tree.yaml`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · none

<details>
<summary>Дословный stdout</summary>

```markdown
**`w2` · Проверить содержимое файла · Открыто · Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.** · revision 1

Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой последовательностью.

**Main question** — Читает ли потребитель ровно четыре байта BLUE?

### Questions

1. Каковы длина и фактические байты файла?
2. Есть ли лишний пробел или перевод строки?
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
```

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace work show alpha w2 --session 7ea1642aa52c46b9ab32f681de66852f
```

```yaml
target: alpha
work: w2
```

Зафиксированный результат

```yaml
instance: alpha
id: w2
name: w2
parent: w1
description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой
  последовательностью.
main_question: Читает ли потребитель ровно четыре байта BLUE?
questions:
- Каковы длина и фактические байты файла?
- Есть ли лишний пробел или перевод строки?
materials: []
title: Проверить содержимое файла
current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
status: open
outcome: null
revision: 1
path: w1/w2
status_label: Открыто
children: []
```

</details>

</details>

<a id="call-5.3"></a>

<details>
<summary>5.3 · flowkit work start alpha w2</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/resources`

Исходный файл · [instances/alpha/work/tree.yaml](#mock-source-d0e78507a0087e1a65f8c8df56ab1a6cd494a6f63132fbdb8e1afe177674bb1a)

- `instance:alpha/work/tree.yaml`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · synchronized

<details>
<summary>Дословный stdout</summary>

```markdown
**`w2` · Проверить содержимое файла · В работе · Организуем независимое чтение** · revision 2

Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой последовательностью.

**Main question** — Читает ли потребитель ровно четыре байта BLUE?

### Questions

1. Каковы длина и фактические байты файла?
2. Есть ли лишний пробел или перевод строки?
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
```

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace work start alpha w2 --note 'Организуем независимое чтение' --session 7ea1642aa52c46b9ab32f681de66852f
```

```yaml
target: alpha
work: w2
note: Организуем независимое чтение
```

Зафиксированный результат

```yaml
instance: alpha
id: w2
name: w2
parent: w1
description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой
  последовательностью.
main_question: Читает ли потребитель ровно четыре байта BLUE?
questions:
- Каковы длина и фактические байты файла?
- Есть ли лишний пробел или перевод строки?
materials: []
title: Проверить содержимое файла
current_state: Организуем независимое чтение
status: in_progress
outcome: null
revision: 2
path: w1/w2
status_label: В работе
children: []
```

</details>

</details>

<a id="call-5.4"></a>

<details>
<summary>5.4 · flowkit skill instructions alpha create-marker.marker.inspect.check --pointer /task/body</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/extension`
- `instance:alpha/instance.yaml#/connections/verifier`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/use/inspect`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check`

Исходный файл · [instances/beta-local/instance.yaml](#mock-source-8a31af12236c9fec960c235b810a30708091079419d2d60e74aeff4476c1b4f6)

- `instance:beta-local/instance.yaml#/extension`

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker`

</details>

<details>
<summary>Полная инструкция с комментариями об источниках</summary>

```markdown
<!-- Источник · pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/body -->

Прочитай сохранённый input. Открой compare, прочитай файл одним вызовом своего инструмента и верни path, actual и matches.
```

</details>

### Порядок сборки

Фрагменты приведены в порядке выдачи. Источники указаны рядом с каждым фрагментом.

<details>
<summary>Фрагмент 1</summary>

```markdown

Прочитай сохранённый input. Открой compare, прочитай файл одним вызовом своего инструмента и верни path, actual и matches.
```

**Источник фрагмента**

Исходный файл · [mock-beta/skills/verify-marker/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/verify-marker/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/body` ← `skill:/source#/body`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/body` ← `#/shared/worker-full`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · none

<details>
<summary>Дословный stdout</summary>

```markdown

Прочитай сохранённый input. Открой compare, прочитай файл одним вызовом своего инструмента и верни path, actual и matches.
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
```

#### Экземпляр `beta-local`

Ресурсы состояния или дорожной карты не объявлены.

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --pointer /task/body --session 7ea1642aa52c46b9ab32f681de66852f
```

```yaml
instance: alpha
skill: create-marker.marker.inspect.check
pointer: /task/body
```

Зафиксированный результат

```yaml
instance: alpha
skill: create-marker.marker.inspect.check
view: full
text: '

  Прочитай сохранённый input. Открой compare, прочитай файл одним вызовом своего инструмента
  и верни path, actual и matches.

  '
```

</details>

</details>

<a id="call-5.5"></a>

<details>
<summary>5.5 · flowkit skill brief alpha create-marker.marker.inspect.check.compare</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/extension`
- `instance:alpha/instance.yaml#/connections/verifier`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/use/inspect`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect`

Исходный файл · [instances/beta-local/instance.yaml](#mock-source-8a31af12236c9fec960c235b810a30708091079419d2d60e74aeff4476c1b4f6)

- `instance:beta-local/instance.yaml#/extension`

</details>

<details>
<summary>Полная инструкция с комментариями об источниках</summary>

```markdown
<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/name · pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/description · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker · pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check -->
- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f

<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/name · pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/description · pkg:mock-beta@0.2.0/process.yaml#/skills/compare · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare -->
- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session 7ea1642aa52c46b9ab32f681de66852f

<!-- Источник · pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/input/text -->
Вход — expected и actual; для двух чтений также repeated.

<!-- Источник · pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/output/text -->
Выход — matches, логическое значение точного равенства всех прочитанных значений с expected.

<!-- Источник · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/mode/text -->
Проверь одно чтение в режиме SINGLE.
```

</details>

### Порядок сборки

Фрагменты приведены в порядке выдачи. Источники указаны рядом с каждым фрагментом.

<details>
<summary>Фрагмент 1</summary>

```markdown
- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/parent`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header` ← `parent:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header/identity` ← `parent:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/identity` ← `#/shared/identity`

**Выбранные поля источников**

Исходный файл · [mock-beta/skills/verify-marker/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/verify-marker/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/name` ← `skills/verify-marker/SKILL.md`
- `pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/description` ← `skills/verify-marker/SKILL.md`

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: verify-marker
  description: Независимо читает файл и сравнивает его с ожиданием.
  path: create-marker.marker.inspect.check
  source: pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f
```

</details>

</details>

<details>
<summary>Фрагмент 2</summary>

```markdown
- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session 7ea1642aa52c46b9ab32f681de66852f

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/parent`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header` ← `parent:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header/children` ← `parent:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/children` ← `#/shared/children`

**Выбранные поля источников**

Исходный файл · [mock-beta/skills/compare/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/compare/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/name` ← `skills/compare/SKILL.md`
- `pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/description` ← `skills/compare/SKILL.md`

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: compare
  description: Сравнивает прочитанные строки с точным ожидаемым значением.
  path: create-marker.marker.inspect.check.compare
  source: pkg:mock-beta@0.2.0/skills/compare/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.inspect.check.compare --session 7ea1642aa52c46b9ab32f681de66852f
```

</details>

</details>

<details>
<summary>Фрагмент 3</summary>

```markdown
Вход — expected и actual; для двух чтений также repeated.
```

**Источник фрагмента**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/input/text` ← `#/skills/compare/views/brief`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/base`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief` ← `#/skills/compare/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/input` ← `#/skills/compare/views/brief`

</details>

<details>
<summary>Фрагмент 4</summary>

```markdown
Выход — matches, логическое значение точного равенства всех прочитанных значений с expected.
```

**Источник фрагмента**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/output/text` ← `#/skills/compare/views/brief`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/base`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief` ← `#/skills/compare/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/output` ← `#/skills/compare/views/brief`

</details>

<details>
<summary>Фрагмент 5</summary>

```markdown
Проверь одно чтение в режиме SINGLE.
```

**Источник фрагмента**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/mode/text`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/mode`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · none

<details>
<summary>Дословный stdout</summary>

```markdown
- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f

- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session 7ea1642aa52c46b9ab32f681de66852f

Вход — expected и actual; для двух чтений также repeated.

Выход — matches, логическое значение точного равенства всех прочитанных значений с expected.

Проверь одно чтение в режиме SINGLE.
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
```

#### Экземпляр `beta-local`

Ресурсы состояния или дорожной карты не объявлены.

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill brief alpha create-marker.marker.inspect.check.compare --session 7ea1642aa52c46b9ab32f681de66852f
```

```yaml
instance: alpha
skill: create-marker.marker.inspect.check.compare
```

Зафиксированный результат

```yaml
instance: alpha
skill: create-marker.marker.inspect.check.compare
view: brief
text: '- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл
  и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace
  skill instructions alpha create-marker.marker.inspect.check --session 7ea1642aa52c46b9ab32f681de66852f


  - compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные
  строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace
  skill instructions alpha create-marker.marker.inspect.check.compare --session 7ea1642aa52c46b9ab32f681de66852f


  Вход — expected и actual; для двух чтений также repeated.


  Выход — matches, логическое значение точного равенства всех прочитанных значений
  с expected.


  Проверь одно чтение в режиме SINGLE.'
```

</details>

<details open>
<summary>Сессия eb044c17d5b140399b71866cc8c79499 (alpha)</summary>

Исходный маршрут · mock-root → mock-branch → alpha

[Инициирующая команда 5.5](#call-5.5)

<a id="call-5.5.1"></a>

<details>
<summary>5.5.1 · flowkit session open alpha --skill create-marker.marker.inspect.check.compare</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

[Родительская команда 5.5](#call-5.5)

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/extension`
- `instance:alpha/instance.yaml#/connections/verifier`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/use/inspect`
- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect`

Исходный файл · [instances/beta-local/instance.yaml](#mock-source-8a31af12236c9fec960c235b810a30708091079419d2d60e74aeff4476c1b4f6)

- `instance:beta-local/instance.yaml#/extension`

</details>

<details>
<summary>Полная инструкция с комментариями об источниках</summary>

````markdown
<!-- Шаблон и данные · pkg:core@0.3.0/templates/skill-catalog.md · pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/name · pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/description · pkg:core@0.3.0/process.yaml#/skills/flowkit -->
- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume saved work, coordinate an assigned collaborator, and read or publish exact material versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session eb044c17d5b140399b71866cc8c79499

<!-- Источник · pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/input/text -->
Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.

<!-- Источник · pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/output/text -->
Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.

<!-- Источник · pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/rules/text -->
Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое исполнение проверяются отдельно.
<!-- Источник · pkg:core@0.3.0/skills/flowkit/SKILL.md#/body -->

# Work with FlowKit

FlowKit delivers a project's declared instructions, assignments, and information in readable answers. It manages saved work, plans, and versioned materials while you carry out external work using your agent environment.

Find the workspace and instance specified by the user or handoff. Run from that workspace or put `--workspace PATH` before the command. `flowkit instances` lists registered IDs, exact packages, paths, and entry commands. Match the project before acting. `flowkit operations` lists public operations, and `flowkit operations NAME` and `flowkit COMMAND --help` show inputs and errors. Use the default readable output for ordinary work and global `--format yaml` when you need fields such as the session key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.

## Open the project and select the instruction

- Open a session with `flowkit session open PROJECT`. Read the project route, the FlowKit guide, the inherited space rules and the project baseline in the first reply. Add `--context` when you need the project entry, including navigation and current work. Pass the returned `--session KEY` on subsequent commands. `flowkit context PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION 'FILE#/POINTER'` reads an exact installed resource or assembly.
- `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header` describes a choice, `skill brief` gives its input and result, and `skill describe` reads both. Use the full path from the catalog, including any ancestor qualifier or connection aliases.
- A fresh executor reads the selected occurrence with `skill instructions PROJECT OCCURRENCE`. A named part such as `--pointer /task` is available when declared by the extension. Read a tracked assignment by its work ID; use the relevant occurrence to obtain the method.
- Check the active work tree on entry. If the person says “continue” without specifying a branch, name the concrete remaining questions and ask which to resume.

## Keep a work tree

Create a work item when its question or outcome needs to be tracked independently. Give it a meaningful title and a one-line situation. Store the main question, description, and ordered questions when known. One conversation can contribute to several items; a work item can use several skills.

```bash
flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates are available"
flowkit work show PROJECT WORK
flowkit work start PROJECT WORK --note "Comparing update times"
flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation "Sample is ready"
flowkit work history PROJECT WORK
```

Read the returned short ID before referring to an item. Use `work update PROJECT WORK --revision N --situation "…"` to save a new observation, and `--questions` to replace the ordered list. Inspect `flowkit operations work.update` for the available fields. For projects with multiple agents, repeat an interrupted request with its original request ID; resolve a stale revision by reading the changed item before writing.

## Handoff and completion

Ask the authorized harness to launch the worker and give it the workspace, project, work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected full skill. A nested worker uses its immediate parent’s keys, the same source project and its own occurrence. Each worker uses its new session key on subsequent calls. A work item's parent and a session's parent describe independent relationships.

An active tree includes completed or cancelled children of open branches. An item has four statuses: open, in progress, done, or cancelled. Waiting for evidence or review is a situation on an in-progress item. Record the actual result with `flowkit close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children before closing their parent. Read finished roots with `work list PROJECT --all` or read an exact work ID. The work history preserves earlier situations.

Read the task-specific acceptance rules before closing. A code slice can explicitly require a human decision or permit completion after the agent's checks. When review was requested, keep the slice in progress and record what the human reviewed. Link published results by exact material reference.

## Read and deliver materials

Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources and relationships. Core supplies `core.note` and six directed relations. Domain types and their required properties come from installed packages. Read the selected type and relation rules and cite the precise version actually used. For each publication, request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role, template if supplied, and `map_revision` with `place … --map-revision N`. Attach the exact published reference to the work item and record its outcome. `material move` preserves identity, `material rename` publishes a new revision, and `material lineage` records split, merge or replacement. Forward the returned exact reference.

## Change a package selection or update the CLI

- Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact snapshots available. The project keeps its current selection until an upgrade is applied.
- Preview the exact `FROM` and `TO` packages and selected instances with `upgrade preview`. Read affected projects, preserved references, conflicts and any saved work that would lose its bindings. Pass the returned digest and the same inputs to `upgrade apply`. Keep the receipt for a verified return to the previous selection.
- For a new CLI binary, verify the exact artifact from an isolated environment and use `workspace inspect`. When the output identifies a supported legacy schema, stop using the older executable for that workspace and use `workspace adopt --expected-schema DIGEST`. Read the verified backup path and digest before operating on the adapted workspace.

## Set up a workspace or inspect history

`init DIR` creates a workspace with the declared built-in releases and reports the recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR` for a prepared instance. Re-register changed configuration with `--expected-config DIGEST`. Move an instance explicitly with `instance move` and its current digest. Build or edit the needed files in the local environment.

Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan DIGEST` to apply it. Use `--recursive` on both commands to select the project and its registered descendants. Normal FlowKit skill lookups remain available for the whole declared catalog.

`diagnostic report SESSION --output FILE` retrieves recorded commands, outputs, sources and historical snapshots. Use it when the user requests evidence of what FlowKit delivered or committed. For ordinary work, return the outcome, exact result reference, and any unresolved condition.

- [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff and completion examples.
- [Workspace and instruction routes](references/workspaces.md) covers setup, address selection, ancestry and recorded sessions.
- [Materials and publication](references/materials.md) covers exact references, relations, placement and compound completion.
- [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback receipt, compatibility check and backup.

<!-- Источник · instance:mock-root/project/shared.md -->
ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.

<!-- Источник · instance:mock-branch/project/shared.md -->
BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.

<!-- Источник · instance:alpha/project/project.md -->
ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную запись.

<!-- Источник · instance:alpha/project/style.md -->
ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.

<!-- Источник · pkg:core@0.2.0/instructions/ontology.md -->
# Use the common ontology

A project instance owns its live map and policy. A note ID identifies a material through revisions and paths. An exact note reference pins the content and the relations of one edition. A graph target of kind `instance` identifies the project. To pin specific terms or an earlier statement about a project, refer to the exact note edition containing them.

Use `core.note@0.2.0` for general Markdown. A package can supply another exact type when its required attributes or permitted relation endpoints carry subject-specific meaning. Read the selected rules with the project's `placement context` before publishing. Retain the versions of sources you actually used.

Each graph edge has a direction and a declared exact relation ID. Use the content, meaning and version of each endpoint to verify your choice. The procedure for reading, revising and placing material is in [the material guide](../skills/flowkit/references/materials.md).

<!-- Источник · pkg:core@0.2.0/skills/flowkit/references/materials.md -->
# Materials and versions

A material's ID is stable across revisions. Use `read INSTANCE ID@VERSION` for the edition you actually received or intend to cite. Use `graph INSTANCE ID@VERSION` to examine exact edges. `--direction incoming|outgoing|both`, `--scope current|history` and `--relation EXACT_TYPE` select the graph view. A relation target may stay historical even though the current map contains a newer edition.

Published notes have a Markdown body and typed frontmatter with `id`, `version`, `type`, `relations`, and type-specific attributes when permitted. The foundational type `core.note@0.2.0` needs no attributes. Read the type and relation instructions for other kinds. Use `{kind: note, id: ID, version: N}` for an exact note target or `{kind: instance, id: PROJECT}` for a permitted project target.

| Relation | Direction |
|---|---|
| `core.based_on` | This material uses an identified source or decision. |
| `core.part_of` | This part belongs to the target whole. |
| `core.requires` | This material depends on the target to be understood, applied, or completed. |
| `core.refines` | This material makes a target statement more precise while retaining its meaning. |
| `core.illustrates` | This example demonstrates a target idea or behavior. |
| `core.about` | The target is a main subject of this material. |

Use the exact definition ID, including its version, in `relations`. Markdown links are readable navigation. Graph edges require explicit relation declarations.

## Publish into a registered role

```bash
flowkit placement context INSTANCE --role ROLE --type EXACT_TYPE
flowkit place INSTANCE draft.md --to materials/title.md --role ROLE --type EXACT_TYPE --map-revision N
flowkit read INSTANCE ID@VERSION
```

Choose the recipient and role from the assignment. Use the returned rules, template when present, and `map_revision`. The destination is instance-relative. Supply required metadata and a nonempty body. For a new revision, retain the established path, ID and type and set `based_on` to the current edition. Omit the published `version` in a draft. If the role, map revision or material version changed, read the latest context and reconcile before retrying.

## Publish a report with completion

Prepare the ordinary result and a separate publication request. Omit the reserved field from the result. FlowKit inserts the exact reference before validating the transition.

```yaml
draft: report.md                  # Reads the report from the command's working directory.
to: materials/report.md           # Selects the path under the target instance.
role: reports                     # Selects its declared publication role.
type: core.note@0.2.0             # Chooses the exact allowed type.
expected_map_revision: 3          # Protects the current material map.
result_field: report              # Receives the exact {id, version} in the result.
```

Use `work finish TARGET WORK --revision N --result-file result.yaml --publish-file publication.yaml` with the applicable state and plan selectors. Work, plan, map and material revisions commit together. When an already published report is the result, pass its exact reference using the workflow's result contract.

Use `material move INSTANCE ID@VERSION --to RELPATH --role ROLE --map-revision N` to record a new location. `material rename INSTANCE ID@VERSION --title TITLE --map-revision N` creates a titled revision. To record a split, merge or replacement, read the exact from/to editions and use `material lineage` with the appropriate `--kind`, repeated `--from` and `--to` arguments, and the reason.

<!-- Источник · pkg:core@0.2.0/ontology/definitions.yaml#/types/core.note%400.2.0/instructions/rule/text -->
Сформулируйте один вопрос, дайте проверяемое объяснение и свяжите его с точными использованными материалами.

<!-- Источник · pkg:core@0.2.0/instructions/relations/based_on.md -->
# core.based_on

The source uses the target as evidence, a decision, or earlier content that shaped it. Point from an explanation or result to the exact edition actually used. Confirm that the target supplies a fact, constraint or decision relevant to the source. When a later target edition appears, the existing relationship remains pinned to the original.

<!-- Источник · pkg:core@0.2.0/instructions/relations/part_of.md -->
# core.part_of

The source is a component of the whole named by the target. Point from a component such as a placement rule to the contract that includes it. Check the target edition when updating the current hierarchy.

<!-- Источник · pkg:core@0.2.0/instructions/relations/requires.md -->
# core.requires

The target supplies something needed to understand, apply or complete the source. Point from the dependent material to the exact prerequisite. State what depends on it and under which conditions the dependency applies.

<!-- Источник · pkg:core@0.2.0/instructions/relations/refines.md -->
# core.refines

The source makes a statement in the target more precise while retaining its meaning. Point from the specific explanation to the exact earlier statement. Identify the question being narrowed and preserve the applicable boundaries.

<!-- Источник · pkg:core@0.2.0/instructions/relations/illustrates.md -->
# core.illustrates

The source is a concrete example of the target's idea, pattern or behavior. Point from the example to the exact statement illustrated. Give the relevant inputs and observations so the reader can tell what the example demonstrates.

<!-- Источник · pkg:core@0.2.0/instructions/relations/about.md -->
# core.about

The target is a main subject of the source. A review of a registered project's readiness can target that instance. A document examining a particular result can target its exact note edition. Choose the subject whose identity the reader needs to recover.

<!-- Источник · instance:beta-local/project/style.md -->
BETA-LOCAL-STYLE. Передавай факт совпадения отдельным полем matches.

<!-- Источник · pkg:mock-beta@0.2.0/instructions/ontology.md -->
BETA-ONTOLOGY. Отчёт фиксирует ожидаемое и прочитанное значения и итог независимой проверки.

<!-- Источник · pkg:mock-beta@0.2.0/instructions/style.md -->
BETA-PACKAGE-STYLE. Пиши поля результата буквально и передавай matches как boolean.

<!-- Шаблон и данные · pkg:mock-beta@0.2.0/templates/verification.md -->
Проверка — проект alpha, владелец beta-local, вхождение create-marker.marker.inspect.check.compare.
Если общий контекст уже получен, возьми команду `flowkit work instructions`
из сохранённой работы у beta-local и добавь `--pointer /task`.
В зарегистрированной сессии передай её ключ через `--session`.

<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/name · pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/description · pkg:mock-beta@0.2.0/process.yaml#/skills/compare · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare -->
- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session eb044c17d5b140399b71866cc8c79499

<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/name · pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/description · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker · pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check -->
- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session eb044c17d5b140399b71866cc8c79499

<!-- Шаблон и данные · pkg:core@0.2.0/templates/skill-catalog.md · pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/name · pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/description · pkg:mock-beta@0.2.0/process.yaml#/skills/compare · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare -->
- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session eb044c17d5b140399b71866cc8c79499

<!-- Источник · pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/input/text -->
Вход — expected и actual; для двух чтений также repeated.

<!-- Источник · pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/output/text -->
Выход — matches, логическое значение точного равенства всех прочитанных значений с expected.

<!-- Источник · pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/mode/text -->
Проверь одно чтение в режиме SINGLE.
<!-- Источник · pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/body -->

Сравни строки побайтно в UTF-8. Сохрани значимость регистра, пробелов и завершающего перевода строки. Передай matches как boolean.
````

</details>

### Порядок сборки

Фрагменты приведены в порядке выдачи. Источники указаны рядом с каждым фрагментом.

<details>
<summary>Фрагмент 1</summary>

```markdown
- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume saved work, coordinate an assigned collaborator, and read or publish exact material versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session eb044c17d5b140399b71866cc8c79499

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/templates/skill-catalog.md)

- `pkg:core@0.3.0/templates/skill-catalog.md` ← `templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/header`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/header` ← `skill:/header`
- `pkg:core@0.3.0/process.yaml#/shared/header` ← `#/shared/header`

**Выбранные поля источников**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md)

- `pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/name` ← `skills/flowkit/SKILL.md`
- `pkg:core@0.3.0/skills/flowkit/SKILL.md#/frontmatter/description` ← `skills/flowkit/SKILL.md`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: flowkit
  description: Use FlowKit to find project instructions, start or resume saved work,
    coordinate an assigned collaborator, and read or publish exact material versions.
  path: flowkit
  source: pkg:core@0.3.0/skills/flowkit/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions
    pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session eb044c17d5b140399b71866cc8c79499
```

</details>

</details>

<details>
<summary>Фрагмент 2</summary>

```markdown
Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/input/text` ← `skill:/brief`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief` ← `skill:/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/input` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 3</summary>

```markdown
Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/output/text` ← `skill:/brief`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief` ← `skill:/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/output` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 4</summary>

```markdown
Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое исполнение проверяются отдельно.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/rules/text` ← `skill:/brief`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief` ← `skill:/brief`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/brief/rules` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 5</summary>

````markdown

# Work with FlowKit

FlowKit delivers a project's declared instructions, assignments, and information in readable answers. It manages saved work, plans, and versioned materials while you carry out external work using your agent environment.

Find the workspace and instance specified by the user or handoff. Run from that workspace or put `--workspace PATH` before the command. `flowkit instances` lists registered IDs, exact packages, paths, and entry commands. Match the project before acting. `flowkit operations` lists public operations, and `flowkit operations NAME` and `flowkit COMMAND --help` show inputs and errors. Use the default readable output for ordinary work and global `--format yaml` when you need fields such as the session key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.

## Open the project and select the instruction

- Open a session with `flowkit session open PROJECT`. Read the project route, the FlowKit guide, the inherited space rules and the project baseline in the first reply. Add `--context` when you need the project entry, including navigation and current work. Pass the returned `--session KEY` on subsequent commands. `flowkit context PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION 'FILE#/POINTER'` reads an exact installed resource or assembly.
- `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header` describes a choice, `skill brief` gives its input and result, and `skill describe` reads both. Use the full path from the catalog, including any ancestor qualifier or connection aliases.
- A fresh executor reads the selected occurrence with `skill instructions PROJECT OCCURRENCE`. A named part such as `--pointer /task` is available when declared by the extension. Read a tracked assignment by its work ID; use the relevant occurrence to obtain the method.
- Check the active work tree on entry. If the person says “continue” without specifying a branch, name the concrete remaining questions and ask which to resume.

## Keep a work tree

Create a work item when its question or outcome needs to be tracked independently. Give it a meaningful title and a one-line situation. Store the main question, description, and ordered questions when known. One conversation can contribute to several items; a work item can use several skills.

```bash
flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates are available"
flowkit work show PROJECT WORK
flowkit work start PROJECT WORK --note "Comparing update times"
flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation "Sample is ready"
flowkit work history PROJECT WORK
```

Read the returned short ID before referring to an item. Use `work update PROJECT WORK --revision N --situation "…"` to save a new observation, and `--questions` to replace the ordered list. Inspect `flowkit operations work.update` for the available fields. For projects with multiple agents, repeat an interrupted request with its original request ID; resolve a stale revision by reading the changed item before writing.

## Handoff and completion

Ask the authorized harness to launch the worker and give it the workspace, project, work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected full skill. A nested worker uses its immediate parent’s keys, the same source project and its own occurrence. Each worker uses its new session key on subsequent calls. A work item's parent and a session's parent describe independent relationships.

An active tree includes completed or cancelled children of open branches. An item has four statuses: open, in progress, done, or cancelled. Waiting for evidence or review is a situation on an in-progress item. Record the actual result with `flowkit close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children before closing their parent. Read finished roots with `work list PROJECT --all` or read an exact work ID. The work history preserves earlier situations.

Read the task-specific acceptance rules before closing. A code slice can explicitly require a human decision or permit completion after the agent's checks. When review was requested, keep the slice in progress and record what the human reviewed. Link published results by exact material reference.

## Read and deliver materials

Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources and relationships. Core supplies `core.note` and six directed relations. Domain types and their required properties come from installed packages. Read the selected type and relation rules and cite the precise version actually used. For each publication, request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role, template if supplied, and `map_revision` with `place … --map-revision N`. Attach the exact published reference to the work item and record its outcome. `material move` preserves identity, `material rename` publishes a new revision, and `material lineage` records split, merge or replacement. Forward the returned exact reference.

## Change a package selection or update the CLI

- Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact snapshots available. The project keeps its current selection until an upgrade is applied.
- Preview the exact `FROM` and `TO` packages and selected instances with `upgrade preview`. Read affected projects, preserved references, conflicts and any saved work that would lose its bindings. Pass the returned digest and the same inputs to `upgrade apply`. Keep the receipt for a verified return to the previous selection.
- For a new CLI binary, verify the exact artifact from an isolated environment and use `workspace inspect`. When the output identifies a supported legacy schema, stop using the older executable for that workspace and use `workspace adopt --expected-schema DIGEST`. Read the verified backup path and digest before operating on the adapted workspace.

## Set up a workspace or inspect history

`init DIR` creates a workspace with the declared built-in releases and reports the recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR` for a prepared instance. Re-register changed configuration with `--expected-config DIGEST`. Move an instance explicitly with `instance move` and its current digest. Build or edit the needed files in the local environment.

Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan DIGEST` to apply it. Use `--recursive` on both commands to select the project and its registered descendants. Normal FlowKit skill lookups remain available for the whole declared catalog.

`diagnostic report SESSION --output FILE` retrieves recorded commands, outputs, sources and historical snapshots. Use it when the user requests evidence of what FlowKit delivered or committed. For ordinary work, return the outcome, exact result reference, and any unresolved condition.

- [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff and completion examples.
- [Workspace and instruction routes](references/workspaces.md) covers setup, address selection, ancestry and recorded sessions.
- [Materials and publication](references/materials.md) covers exact references, relations, placement and compound completion.
- [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback receipt, compatibility check and backup.
````

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/skills/flowkit/SKILL.md)

- `pkg:core@0.3.0/skills/flowkit/SKILL.md#/body` ← `skill:/source#/body`

**Объявления сборки**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core-0.3.0/process.yaml)

- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full`
- `pkg:core@0.3.0/process.yaml#/skills/flowkit/views/full/body`

</details>

<details>
<summary>Фрагмент 6</summary>

```markdown
ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.
```

**Источник фрагмента**

Исходный файл · [instances/mock-root/project/shared.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-root/project/shared.md)

- `instance:mock-root/project/shared.md` ← `project/shared.md`

**Объявления сборки**

Исходный файл · [instances/mock-root/instance.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-root/instance.yaml)

- `instance:mock-root/instance.yaml#/context/views/shared`
- `instance:mock-root/instance.yaml#/context/views/shared/rules`

</details>

<details>
<summary>Фрагмент 7</summary>

```markdown
BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.
```

**Источник фрагмента**

Исходный файл · [instances/mock-branch/project/shared.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-branch/project/shared.md)

- `instance:mock-branch/project/shared.md` ← `project/shared.md`

**Объявления сборки**

Исходный файл · [instances/mock-branch/instance.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/mock-branch/instance.yaml)

- `instance:mock-branch/instance.yaml#/context/views/shared`
- `instance:mock-branch/instance.yaml#/context/views/shared/rules`

</details>

<details>
<summary>Фрагмент 8</summary>

```markdown
ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную запись.
```

**Источник фрагмента**

Исходный файл · [instances/alpha/project/project.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/alpha/project/project.md)

- `instance:alpha/project/project.md` ← `project/project.md`

**Объявления сборки**

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/context/views/baseline`
- `instance:alpha/instance.yaml#/context/views/baseline/project`

</details>

<details>
<summary>Фрагмент 9</summary>

```markdown
ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.
```

**Источник фрагмента**

Исходный файл · [instances/alpha/project/style.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/alpha/project/style.md)

- `instance:alpha/project/style.md` ← `project/style.md`

**Объявления сборки**

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/context/views/baseline`
- `instance:alpha/instance.yaml#/context/views/baseline/style`

</details>

<details>
<summary>Фрагмент 10</summary>

```markdown
# Use the common ontology

A project instance owns its live map and policy. A note ID identifies a material through revisions and paths. An exact note reference pins the content and the relations of one edition. A graph target of kind `instance` identifies the project. To pin specific terms or an earlier statement about a project, refer to the exact note edition containing them.

Use `core.note@0.2.0` for general Markdown. A package can supply another exact type when its required attributes or permitted relation endpoints carry subject-specific meaning. Read the selected rules with the project's `placement context` before publishing. Retain the versions of sources you actually used.

Each graph edge has a direction and a declared exact relation ID. Use the content, meaning and version of each endpoint to verify your choice. The procedure for reading, revising and placing material is in [the material guide](../skills/flowkit/references/materials.md).
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/ontology.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/ontology.md)

- `pkg:core@0.2.0/instructions/ontology.md` ← `instructions/ontology.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/overview` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

</details>

<details>
<summary>Фрагмент 11</summary>

````markdown
# Materials and versions

A material's ID is stable across revisions. Use `read INSTANCE ID@VERSION` for the edition you actually received or intend to cite. Use `graph INSTANCE ID@VERSION` to examine exact edges. `--direction incoming|outgoing|both`, `--scope current|history` and `--relation EXACT_TYPE` select the graph view. A relation target may stay historical even though the current map contains a newer edition.

Published notes have a Markdown body and typed frontmatter with `id`, `version`, `type`, `relations`, and type-specific attributes when permitted. The foundational type `core.note@0.2.0` needs no attributes. Read the type and relation instructions for other kinds. Use `{kind: note, id: ID, version: N}` for an exact note target or `{kind: instance, id: PROJECT}` for a permitted project target.

| Relation | Direction |
|---|---|
| `core.based_on` | This material uses an identified source or decision. |
| `core.part_of` | This part belongs to the target whole. |
| `core.requires` | This material depends on the target to be understood, applied, or completed. |
| `core.refines` | This material makes a target statement more precise while retaining its meaning. |
| `core.illustrates` | This example demonstrates a target idea or behavior. |
| `core.about` | The target is a main subject of this material. |

Use the exact definition ID, including its version, in `relations`. Markdown links are readable navigation. Graph edges require explicit relation declarations.

## Publish into a registered role

```bash
flowkit placement context INSTANCE --role ROLE --type EXACT_TYPE
flowkit place INSTANCE draft.md --to materials/title.md --role ROLE --type EXACT_TYPE --map-revision N
flowkit read INSTANCE ID@VERSION
```

Choose the recipient and role from the assignment. Use the returned rules, template when present, and `map_revision`. The destination is instance-relative. Supply required metadata and a nonempty body. For a new revision, retain the established path, ID and type and set `based_on` to the current edition. Omit the published `version` in a draft. If the role, map revision or material version changed, read the latest context and reconcile before retrying.

## Publish a report with completion

Prepare the ordinary result and a separate publication request. Omit the reserved field from the result. FlowKit inserts the exact reference before validating the transition.

```yaml
draft: report.md                  # Reads the report from the command's working directory.
to: materials/report.md           # Selects the path under the target instance.
role: reports                     # Selects its declared publication role.
type: core.note@0.2.0             # Chooses the exact allowed type.
expected_map_revision: 3          # Protects the current material map.
result_field: report              # Receives the exact {id, version} in the result.
```

Use `work finish TARGET WORK --revision N --result-file result.yaml --publish-file publication.yaml` with the applicable state and plan selectors. Work, plan, map and material revisions commit together. When an already published report is the result, pass its exact reference using the workflow's result contract.

Use `material move INSTANCE ID@VERSION --to RELPATH --role ROLE --map-revision N` to record a new location. `material rename INSTANCE ID@VERSION --title TITLE --map-revision N` creates a titled revision. To record a split, merge or replacement, read the exact from/to editions and use `material lineage` with the appropriate `--kind`, repeated `--from` and `--to` arguments, and the reason.
````

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/materials.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/materials.md)

- `pkg:core@0.2.0/skills/flowkit/references/materials.md` ← `skills/flowkit/references/materials.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/materials` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

</details>

<details>
<summary>Фрагмент 12</summary>

```markdown
Сформулируйте один вопрос, дайте проверяемое объяснение и свяжите его с точными использованными материалами.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/types/core.note%400.2.0/instructions/rule/text` ← `ontology/definitions.yaml#/types/core.note@0.2.0/instructions`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/note` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/types/core.note%400.2.0/instructions` ← `ontology/definitions.yaml#/types/core.note@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/types/core.note%400.2.0/instructions/rule` ← `ontology/definitions.yaml#/types/core.note@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 13</summary>

```markdown
# core.based_on

The source uses the target as evidence, a decision, or earlier content that shaped it. Point from an explanation or result to the exact edition actually used. Confirm that the target supplies a fact, constraint or decision relevant to the source. When a later target edition appears, the existing relationship remains pinned to the original.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/based_on.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/based_on.md)

- `pkg:core@0.2.0/instructions/relations/based_on.md` ← `../instructions/relations/based_on.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/based_on` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.based_on%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.based_on@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.based_on%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.based_on@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 14</summary>

```markdown
# core.part_of

The source is a component of the whole named by the target. Point from a component such as a placement rule to the contract that includes it. Check the target edition when updating the current hierarchy.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/part_of.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/part_of.md)

- `pkg:core@0.2.0/instructions/relations/part_of.md` ← `../instructions/relations/part_of.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/part_of` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.part_of%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.part_of@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.part_of%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.part_of@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 15</summary>

```markdown
# core.requires

The target supplies something needed to understand, apply or complete the source. Point from the dependent material to the exact prerequisite. State what depends on it and under which conditions the dependency applies.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/requires.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/requires.md)

- `pkg:core@0.2.0/instructions/relations/requires.md` ← `../instructions/relations/requires.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/requires` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.requires%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.requires@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.requires%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.requires@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 16</summary>

```markdown
# core.refines

The source makes a statement in the target more precise while retaining its meaning. Point from the specific explanation to the exact earlier statement. Identify the question being narrowed and preserve the applicable boundaries.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/refines.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/refines.md)

- `pkg:core@0.2.0/instructions/relations/refines.md` ← `../instructions/relations/refines.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/refines` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.refines%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.refines@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.refines%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.refines@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 17</summary>

```markdown
# core.illustrates

The source is a concrete example of the target's idea, pattern or behavior. Point from the example to the exact statement illustrated. Give the relevant inputs and observations so the reader can tell what the example demonstrates.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/illustrates.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/illustrates.md)

- `pkg:core@0.2.0/instructions/relations/illustrates.md` ← `../instructions/relations/illustrates.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/illustrates` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.illustrates%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.illustrates@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.illustrates%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.illustrates@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 18</summary>

```markdown
# core.about

The target is a main subject of the source. A review of a registered project's readiness can target that instance. A document examining a particular result can target its exact note edition. Choose the subject whose identity the reader needs to recover.
```

**Источник фрагмента**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/about.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/instructions/relations/about.md)

- `pkg:core@0.2.0/instructions/relations/about.md` ← `../instructions/relations/about.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/core-ontology` ← `#/shared/worker-full`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml)

- `pkg:core@0.2.0/extension.yaml#/context/views/ontology`
- `pkg:core@0.2.0/extension.yaml#/context/views/ontology/about` ← `pkg:core@0.2.0/extension.yaml#/context/views/ontology`

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology/definitions.yaml)

- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.about%400.2.0/instructions` ← `ontology/definitions.yaml#/relations/core.about@0.2.0/instructions`
- `pkg:core@0.2.0/ontology/definitions.yaml#/relations/core.about%400.2.0/instructions/instruction` ← `ontology/definitions.yaml#/relations/core.about@0.2.0/instructions`

</details>

<details>
<summary>Фрагмент 19</summary>

```markdown
BETA-LOCAL-STYLE. Передавай факт совпадения отдельным полем matches.
```

**Источник фрагмента**

Исходный файл · [instances/beta-local/project/style.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/instances/beta-local/project/style.md)

- `instance:beta-local/project/style.md` ← `instance:/project/style.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/owner` ← `#/shared/worker-full`

</details>

<details>
<summary>Фрагмент 20</summary>

```markdown
BETA-ONTOLOGY. Отчёт фиксирует ожидаемое и прочитанное значения и итог независимой проверки.
```

**Источник фрагмента**

Исходный файл · [mock-beta/instructions/ontology.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/instructions/ontology.md)

- `pkg:mock-beta@0.2.0/instructions/ontology.md` ← `instructions/ontology.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/ontology` ← `#/shared/worker-full`

</details>

<details>
<summary>Фрагмент 21</summary>

```markdown
BETA-PACKAGE-STYLE. Пиши поля результата буквально и передавай matches как boolean.
```

**Источник фрагмента**

Исходный файл · [mock-beta/instructions/style.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/instructions/style.md)

- `pkg:mock-beta@0.2.0/instructions/style.md` ← `instructions/style.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/style` ← `#/shared/worker-full`

</details>

<details>
<summary>Фрагмент 22</summary>

```markdown
Проверка — проект alpha, владелец beta-local, вхождение create-marker.marker.inspect.check.compare.
Если общий контекст уже получен, возьми команду `flowkit work instructions`
из сохранённой работы у beta-local и добавь `--pointer /task`.
В зарегистрированной сессии передай её ключ через `--session`.
```

**Шаблон**

Исходный файл · [mock-beta/templates/verification.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/templates/verification.md)

- `pkg:mock-beta@0.2.0/templates/verification.md` ← `templates/verification.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/base/scope` ← `#/shared/worker-full`

<details>
<summary>Значения шаблона</summary>

```yaml
project: alpha
owner: beta-local
occurrence: create-marker.marker.inspect.check.compare
```

</details>

</details>

<details>
<summary>Фрагмент 23</summary>

```markdown
- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session eb044c17d5b140399b71866cc8c79499

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/header` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/header` ← `skill:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/identity` ← `#/shared/identity`

**Выбранные поля источников**

Исходный файл · [mock-beta/skills/compare/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/compare/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/name` ← `skills/compare/SKILL.md`
- `pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/description` ← `skills/compare/SKILL.md`

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: compare
  description: Сравнивает прочитанные строки с точным ожидаемым значением.
  path: create-marker.marker.inspect.check.compare
  source: pkg:mock-beta@0.2.0/skills/compare/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.inspect.check.compare --session eb044c17d5b140399b71866cc8c79499
```

</details>

</details>

<details>
<summary>Фрагмент 24</summary>

```markdown
- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session eb044c17d5b140399b71866cc8c79499

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/brief` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief` ← `skill:/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/parent` ← `skill:/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header` ← `parent:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header/identity` ← `parent:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/identity` ← `#/shared/identity`

**Выбранные поля источников**

Исходный файл · [mock-beta/skills/verify-marker/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/verify-marker/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/name` ← `skills/verify-marker/SKILL.md`
- `pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md#/frontmatter/description` ← `skills/verify-marker/SKILL.md`

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker`

Исходный файл · [mock-alpha/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-alpha/process.yaml)

- `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: verify-marker
  description: Независимо читает файл и сравнивает его с ожиданием.
  path: create-marker.marker.inspect.check
  source: pkg:mock-beta@0.2.0/skills/verify-marker/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.inspect.check --session eb044c17d5b140399b71866cc8c79499
```

</details>

</details>

<details>
<summary>Фрагмент 25</summary>

```markdown
- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session eb044c17d5b140399b71866cc8c79499

```

**Шаблон**

Исходный файл · [/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/templates/skill-catalog.md)

- `pkg:core@0.2.0/templates/skill-catalog.md`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/brief` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief` ← `skill:/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/parent` ← `skill:/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header` ← `parent:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/header/children` ← `parent:/header`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/children` ← `#/shared/children`

**Выбранные поля источников**

Исходный файл · [mock-beta/skills/compare/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/compare/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/name` ← `skills/compare/SKILL.md`
- `pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/frontmatter/description` ← `skills/compare/SKILL.md`

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare`

<details>
<summary>Значения шаблона</summary>

```yaml
skills:
- name: compare
  description: Сравнивает прочитанные строки с точным ожидаемым значением.
  path: create-marker.marker.inspect.check.compare
  source: pkg:mock-beta@0.2.0/skills/compare/SKILL.md
  command: flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions
    alpha create-marker.marker.inspect.check.compare --session eb044c17d5b140399b71866cc8c79499
```

</details>

</details>

<details>
<summary>Фрагмент 26</summary>

```markdown
Вход — expected и actual; для двух чтений также repeated.
```

**Источник фрагмента**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/input/text` ← `#/skills/compare/views/brief`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/brief` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief` ← `skill:/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/base` ← `skill:/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief` ← `#/skills/compare/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/input` ← `#/skills/compare/views/brief`

</details>

<details>
<summary>Фрагмент 27</summary>

```markdown
Выход — matches, логическое значение точного равенства всех прочитанных значений с expected.
```

**Источник фрагмента**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/output/text` ← `#/skills/compare/views/brief`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/brief` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief` ← `skill:/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/base` ← `skill:/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief` ← `#/skills/compare/views/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/brief/output` ← `#/skills/compare/views/brief`

</details>

<details>
<summary>Фрагмент 28</summary>

```markdown
Проверь одно чтение в режиме SINGLE.
```

**Источник фрагмента**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/mode/text` ← `skill:/brief`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/brief` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief` ← `skill:/brief`
- `pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare/views/brief/mode` ← `skill:/brief`

</details>

<details>
<summary>Фрагмент 29</summary>

```markdown

Сравни строки побайтно в UTF-8. Сохрани значимость регистра, пробелов и завершающего перевода строки. Передай matches как boolean.
```

**Источник фрагмента**

Исходный файл · [mock-beta/skills/compare/SKILL.md](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/skills/compare/SKILL.md)

- `pkg:mock-beta@0.2.0/skills/compare/SKILL.md#/body` ← `skill:/source#/body`

**Объявления сборки**

Исходный файл · [mock-beta/process.yaml](/home/dmitriy/study/experimental/flowkit/tests/fixtures/v2/mock-beta/process.yaml)

- `pkg:mock-beta@0.2.0/process.yaml#/skills/compare/views/full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task` ← `#/shared/worker-full`
- `pkg:mock-beta@0.2.0/process.yaml#/shared/worker-full/task/body` ← `#/shared/worker-full`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · none

<details>
<summary>Дословный stdout</summary>

````markdown
Opened session `eb044c17d5b140399b71866cc8c79499` for `alpha`.
Project route — `mock-root → mock-branch → alpha`.
Executor — `beta-local`.
Skill — `create-marker.marker.inspect.check.compare` · package `mock-beta@0.2.0` · owner `beta-local`.

- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume saved work, coordinate an assigned collaborator, and read or publish exact material versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions pkg:core@0.3.0 'process.yaml#/skills/flowkit/views/full' --session eb044c17d5b140399b71866cc8c79499

Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.

Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.

Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое исполнение проверяются отдельно.

# Work with FlowKit

FlowKit delivers a project's declared instructions, assignments, and information in readable answers. It manages saved work, plans, and versioned materials while you carry out external work using your agent environment.

Find the workspace and instance specified by the user or handoff. Run from that workspace or put `--workspace PATH` before the command. `flowkit instances` lists registered IDs, exact packages, paths, and entry commands. Match the project before acting. `flowkit operations` lists public operations, and `flowkit operations NAME` and `flowkit COMMAND --help` show inputs and errors. Use the default readable output for ordinary work and global `--format yaml` when you need fields such as the session key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.

## Open the project and select the instruction

- Open a session with `flowkit session open PROJECT`. Read the project route, the FlowKit guide, the inherited space rules and the project baseline in the first reply. Add `--context` when you need the project entry, including navigation and current work. Pass the returned `--session KEY` on subsequent commands. `flowkit context PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION 'FILE#/POINTER'` reads an exact installed resource or assembly.
- `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header` describes a choice, `skill brief` gives its input and result, and `skill describe` reads both. Use the full path from the catalog, including any ancestor qualifier or connection aliases.
- A fresh executor reads the selected occurrence with `skill instructions PROJECT OCCURRENCE`. A named part such as `--pointer /task` is available when declared by the extension. Read a tracked assignment by its work ID; use the relevant occurrence to obtain the method.
- Check the active work tree on entry. If the person says “continue” without specifying a branch, name the concrete remaining questions and ask which to resume.

## Keep a work tree

Create a work item when its question or outcome needs to be tracked independently. Give it a meaningful title and a one-line situation. Store the main question, description, and ordered questions when known. One conversation can contribute to several items; a work item can use several skills.

```bash
flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates are available"
flowkit work show PROJECT WORK
flowkit work start PROJECT WORK --note "Comparing update times"
flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation "Sample is ready"
flowkit work history PROJECT WORK
```

Read the returned short ID before referring to an item. Use `work update PROJECT WORK --revision N --situation "…"` to save a new observation, and `--questions` to replace the ordered list. Inspect `flowkit operations work.update` for the available fields. For projects with multiple agents, repeat an interrupted request with its original request ID; resolve a stale revision by reading the changed item before writing.

## Handoff and completion

Ask the authorized harness to launch the worker and give it the workspace, project, work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected full skill. A nested worker uses its immediate parent’s keys, the same source project and its own occurrence. Each worker uses its new session key on subsequent calls. A work item's parent and a session's parent describe independent relationships.

An active tree includes completed or cancelled children of open branches. An item has four statuses: open, in progress, done, or cancelled. Waiting for evidence or review is a situation on an in-progress item. Record the actual result with `flowkit close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children before closing their parent. Read finished roots with `work list PROJECT --all` or read an exact work ID. The work history preserves earlier situations.

Read the task-specific acceptance rules before closing. A code slice can explicitly require a human decision or permit completion after the agent's checks. When review was requested, keep the slice in progress and record what the human reviewed. Link published results by exact material reference.

## Read and deliver materials

Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources and relationships. Core supplies `core.note` and six directed relations. Domain types and their required properties come from installed packages. Read the selected type and relation rules and cite the precise version actually used. For each publication, request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role, template if supplied, and `map_revision` with `place … --map-revision N`. Attach the exact published reference to the work item and record its outcome. `material move` preserves identity, `material rename` publishes a new revision, and `material lineage` records split, merge or replacement. Forward the returned exact reference.

## Change a package selection or update the CLI

- Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact snapshots available. The project keeps its current selection until an upgrade is applied.
- Preview the exact `FROM` and `TO` packages and selected instances with `upgrade preview`. Read affected projects, preserved references, conflicts and any saved work that would lose its bindings. Pass the returned digest and the same inputs to `upgrade apply`. Keep the receipt for a verified return to the previous selection.
- For a new CLI binary, verify the exact artifact from an isolated environment and use `workspace inspect`. When the output identifies a supported legacy schema, stop using the older executable for that workspace and use `workspace adopt --expected-schema DIGEST`. Read the verified backup path and digest before operating on the adapted workspace.

## Set up a workspace or inspect history

`init DIR` creates a workspace with the declared built-in releases and reports the recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR` for a prepared instance. Re-register changed configuration with `--expected-config DIGEST`. Move an instance explicitly with `instance move` and its current digest. Build or edit the needed files in the local environment.

Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan DIGEST` to apply it. Use `--recursive` on both commands to select the project and its registered descendants. Normal FlowKit skill lookups remain available for the whole declared catalog.

`diagnostic report SESSION --output FILE` retrieves recorded commands, outputs, sources and historical snapshots. Use it when the user requests evidence of what FlowKit delivered or committed. For ordinary work, return the outcome, exact result reference, and any unresolved condition.

- [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff and completion examples.
- [Workspace and instruction routes](references/workspaces.md) covers setup, address selection, ancestry and recorded sessions.
- [Materials and publication](references/materials.md) covers exact references, relations, placement and compound completion.
- [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback receipt, compatibility check and backup.

ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.

BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.

ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную запись.

ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.

# Use the common ontology

A project instance owns its live map and policy. A note ID identifies a material through revisions and paths. An exact note reference pins the content and the relations of one edition. A graph target of kind `instance` identifies the project. To pin specific terms or an earlier statement about a project, refer to the exact note edition containing them.

Use `core.note@0.2.0` for general Markdown. A package can supply another exact type when its required attributes or permitted relation endpoints carry subject-specific meaning. Read the selected rules with the project's `placement context` before publishing. Retain the versions of sources you actually used.

Each graph edge has a direction and a declared exact relation ID. Use the content, meaning and version of each endpoint to verify your choice. The procedure for reading, revising and placing material is in [the material guide](../skills/flowkit/references/materials.md).

# Materials and versions

A material's ID is stable across revisions. Use `read INSTANCE ID@VERSION` for the edition you actually received or intend to cite. Use `graph INSTANCE ID@VERSION` to examine exact edges. `--direction incoming|outgoing|both`, `--scope current|history` and `--relation EXACT_TYPE` select the graph view. A relation target may stay historical even though the current map contains a newer edition.

Published notes have a Markdown body and typed frontmatter with `id`, `version`, `type`, `relations`, and type-specific attributes when permitted. The foundational type `core.note@0.2.0` needs no attributes. Read the type and relation instructions for other kinds. Use `{kind: note, id: ID, version: N}` for an exact note target or `{kind: instance, id: PROJECT}` for a permitted project target.

| Relation | Direction |
|---|---|
| `core.based_on` | This material uses an identified source or decision. |
| `core.part_of` | This part belongs to the target whole. |
| `core.requires` | This material depends on the target to be understood, applied, or completed. |
| `core.refines` | This material makes a target statement more precise while retaining its meaning. |
| `core.illustrates` | This example demonstrates a target idea or behavior. |
| `core.about` | The target is a main subject of this material. |

Use the exact definition ID, including its version, in `relations`. Markdown links are readable navigation. Graph edges require explicit relation declarations.

## Publish into a registered role

```bash
flowkit placement context INSTANCE --role ROLE --type EXACT_TYPE
flowkit place INSTANCE draft.md --to materials/title.md --role ROLE --type EXACT_TYPE --map-revision N
flowkit read INSTANCE ID@VERSION
```

Choose the recipient and role from the assignment. Use the returned rules, template when present, and `map_revision`. The destination is instance-relative. Supply required metadata and a nonempty body. For a new revision, retain the established path, ID and type and set `based_on` to the current edition. Omit the published `version` in a draft. If the role, map revision or material version changed, read the latest context and reconcile before retrying.

## Publish a report with completion

Prepare the ordinary result and a separate publication request. Omit the reserved field from the result. FlowKit inserts the exact reference before validating the transition.

```yaml
draft: report.md                  # Reads the report from the command's working directory.
to: materials/report.md           # Selects the path under the target instance.
role: reports                     # Selects its declared publication role.
type: core.note@0.2.0             # Chooses the exact allowed type.
expected_map_revision: 3          # Protects the current material map.
result_field: report              # Receives the exact {id, version} in the result.
```

Use `work finish TARGET WORK --revision N --result-file result.yaml --publish-file publication.yaml` with the applicable state and plan selectors. Work, plan, map and material revisions commit together. When an already published report is the result, pass its exact reference using the workflow's result contract.

Use `material move INSTANCE ID@VERSION --to RELPATH --role ROLE --map-revision N` to record a new location. `material rename INSTANCE ID@VERSION --title TITLE --map-revision N` creates a titled revision. To record a split, merge or replacement, read the exact from/to editions and use `material lineage` with the appropriate `--kind`, repeated `--from` and `--to` arguments, and the reason.

Сформулируйте один вопрос, дайте проверяемое объяснение и свяжите его с точными использованными материалами.

# core.based_on

The source uses the target as evidence, a decision, or earlier content that shaped it. Point from an explanation or result to the exact edition actually used. Confirm that the target supplies a fact, constraint or decision relevant to the source. When a later target edition appears, the existing relationship remains pinned to the original.

# core.part_of

The source is a component of the whole named by the target. Point from a component such as a placement rule to the contract that includes it. Check the target edition when updating the current hierarchy.

# core.requires

The target supplies something needed to understand, apply or complete the source. Point from the dependent material to the exact prerequisite. State what depends on it and under which conditions the dependency applies.

# core.refines

The source makes a statement in the target more precise while retaining its meaning. Point from the specific explanation to the exact earlier statement. Identify the question being narrowed and preserve the applicable boundaries.

# core.illustrates

The source is a concrete example of the target's idea, pattern or behavior. Point from the example to the exact statement illustrated. Give the relevant inputs and observations so the reader can tell what the example demonstrates.

# core.about

The target is a main subject of the source. A review of a registered project's readiness can target that instance. A document examining a particular result can target its exact note edition. Choose the subject whose identity the reader needs to recover.

BETA-LOCAL-STYLE. Передавай факт совпадения отдельным полем matches.

BETA-ONTOLOGY. Отчёт фиксирует ожидаемое и прочитанное значения и итог независимой проверки.

BETA-PACKAGE-STYLE. Пиши поля результата буквально и передавай matches как boolean.

Проверка — проект alpha, владелец beta-local, вхождение create-marker.marker.inspect.check.compare.
Если общий контекст уже получен, возьми команду `flowkit work instructions`
из сохранённой работы у beta-local и добавь `--pointer /task`.
В зарегистрированной сессии передай её ключ через `--session`.

- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session eb044c17d5b140399b71866cc8c79499

- verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check --session eb044c17d5b140399b71866cc8c79499

- compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace skill instructions alpha create-marker.marker.inspect.check.compare --session eb044c17d5b140399b71866cc8c79499

Вход — expected и actual; для двух чтений также repeated.

Выход — matches, логическое значение точного равенства всех прочитанных значений с expected.

Проверь одно чтение в режиме SINGLE.

Сравни строки побайтно в UTF-8. Сохрани значимость регистра, пробелов и завершающего перевода строки. Передай matches как boolean.
````

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
```

#### Экземпляр `beta-local`

Ресурсы состояния или дорожной карты не объявлены.

#### Экземпляр `mock-branch`

Ресурсы состояния или дорожной карты не объявлены.

#### Экземпляр `mock-root`

Ресурсы состояния или дорожной карты не объявлены.

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace session open alpha --parent 7ea1642aa52c46b9ab32f681de66852f --parent-call 0d1d9eed535b42448d8e4a97eb8e1970 --skill create-marker.marker.inspect.check.compare
```

```yaml
instance: alpha
skill: create-marker.marker.inspect.check.compare
parent: 7ea1642aa52c46b9ab32f681de66852f
```

Зафиксированный результат

````yaml
session: eb044c17d5b140399b71866cc8c79499
instance: alpha
project: alpha
route:
- mock-root
- mock-branch
- alpha
executor: beta-local
selection:
  project: alpha
  occurrence: create-marker.marker.inspect.check.compare
  owner: beta-local
  package: mock-beta@0.2.0
  definition: compare
  bindings:
  - kind: use
    owner: alpha
    alias: marker
    declaration: pkg:mock-alpha@0.2.0/process.yaml#/skills/create-marker/use/marker
    target_owner: alpha
    target_package: mock-alpha@0.2.0
    target_definition: marker
  - kind: use
    owner: alpha
    alias: inspect
    declaration: pkg:mock-alpha@0.2.0/process.yaml#/skills/marker/use/inspect
    target_owner: alpha
    target_package: mock-alpha@0.2.0
    target_definition: inspect
  - kind: connection
    owner: alpha
    alias: verifier
    target: beta-local
  - kind: use
    owner: alpha
    alias: check
    declaration: pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check
    target_owner: beta-local
    target_package: mock-beta@0.2.0
    target_definition: verify-marker
  - kind: use
    owner: beta-local
    alias: compare
    declaration: pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare
    target_owner: beta-local
    target_package: mock-beta@0.2.0
    target_definition: compare
text: '- flowkit (flowkit) — Use FlowKit to find project instructions, start or resume
  saved work, coordinate an assigned collaborator, and read or publish exact material
  versions.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace instructions
  pkg:core@0.3.0 ''process.yaml#/skills/flowkit/views/full'' --session eb044c17d5b140399b71866cc8c79499


  Получите ID проекта, вопрос или задание, известные точные ссылки и ключ своей сессии.


  Верните наблюдаемый итог операции, полученную ссылку или конкретное условие продолжения.


  Сверяйте текущую ревизию перед записью. Инструкции, сохранённое задание и фактическое
  исполнение проверяются отдельно.


  # Work with FlowKit


  FlowKit delivers a project''s declared instructions, assignments, and information
  in readable answers. It manages saved work, plans, and versioned materials while
  you carry out external work using your agent environment.


  Find the workspace and instance specified by the user or handoff. Run from that
  workspace or put `--workspace PATH` before the command. `flowkit instances` lists
  registered IDs, exact packages, paths, and entry commands. Match the project before
  acting. `flowkit operations` lists public operations, and `flowkit operations NAME`
  and `flowkit COMMAND --help` show inputs and errors. Use the default readable output
  for ordinary work and global `--format yaml` when you need fields such as the session
  key, call ID, or revision. Abbreviated command names below are subcommands of `flowkit`.


  ## Open the project and select the instruction


  - Open a session with `flowkit session open PROJECT`. Read the project route, the
  FlowKit guide, the inherited space rules and the project baseline in the first reply.
  Add `--context` when you need the project entry, including navigation and current
  work. Pass the returned `--session KEY` on subsequent commands. `flowkit context
  PROJECT --view VIEW` reads a named project view. `flowkit instructions pkg:PACKAGE@VERSION
  ''FILE#/POINTER''` reads an exact installed resource or assembly.

  - `skill children PROJECT OCCURRENCE` lists immediate applications. `skill header`
  describes a choice, `skill brief` gives its input and result, and `skill describe`
  reads both. Use the full path from the catalog, including any ancestor qualifier
  or connection aliases.

  - A fresh executor reads the selected occurrence with `skill instructions PROJECT
  OCCURRENCE`. A named part such as `--pointer /task` is available when declared by
  the extension. Read a tracked assignment by its work ID; use the relevant occurrence
  to obtain the method.

  - Check the active work tree on entry. If the person says “continue” without specifying
  a branch, name the concrete remaining questions and ask which to resume.


  ## Keep a work tree


  Create a work item when its question or outcome needs to be tracked independently.
  Give it a meaningful title and a one-line situation. Store the main question, description,
  and ordered questions when known. One conversation can contribute to several items;
  a work item can use several skills.


  ```bash

  flowkit work create PROJECT --title "Choose the search index" --situation "Two candidates
  are available"

  flowkit work show PROJECT WORK

  flowkit work start PROJECT WORK --note "Comparing update times"

  flowkit work create PROJECT --parent WORK --title "Measure long notes" --situation
  "Sample is ready"

  flowkit work history PROJECT WORK

  ```


  Read the returned short ID before referring to an item. Use `work update PROJECT
  WORK --revision N --situation "…"` to save a new observation, and `--questions`
  to replace the ordered list. Inspect `flowkit operations work.update` for the available
  fields. For projects with multiple agents, repeat an interrupted request with its
  original request ID; resolve a stale revision by reading the changed item before
  writing.


  ## Handoff and completion


  Ask the authorized harness to launch the worker and give it the workspace, project,
  work ID, skill occurrence, and factual assignment. A worker can obtain its own instructions
  and delegate again. The worker opens `flowkit session open PROJECT --parent SESSION
  --parent-call CALL --skill OCCURRENCE` and reads its own route rules and the selected
  full skill. A nested worker uses its immediate parent’s keys, the same source project
  and its own occurrence. Each worker uses its new session key on subsequent calls.
  A work item''s parent and a session''s parent describe independent relationships.


  An active tree includes completed or cancelled children of open branches. An item
  has four statuses: open, in progress, done, or cancelled. Waiting for evidence or
  review is a situation on an in-progress item. Record the actual result with `flowkit
  close WORK --note "…"`, or the reason for stopping with `flowkit cancel WORK --note
  "…"`. Specify `--project PROJECT` when needed. Complete or cancel active children
  before closing their parent. Read finished roots with `work list PROJECT --all`
  or read an exact work ID. The work history preserves earlier situations.


  Read the task-specific acceptance rules before closing. A code slice can explicitly
  require a human decision or permit completion after the agent''s checks. When review
  was requested, keep the slice in progress and record what the human reviewed. Link
  published results by exact material reference.


  ## Read and deliver materials


  Use `read INSTANCE ID@VERSION` and `graph INSTANCE ID@VERSION` for exact sources
  and relationships. Core supplies `core.note` and six directed relations. Domain
  types and their required properties come from installed packages. Read the selected
  type and relation rules and cite the precise version actually used. For each publication,
  request `placement context INSTANCE --role ROLE --type TYPE` first. Use its role,
  template if supplied, and `map_revision` with `place … --map-revision N`. Attach
  the exact published reference to the work item and record its outcome. `material
  move` preserves identity, `material rename` publishes a new revision, and `material
  lineage` records split, merge or replacement. Forward the returned exact reference.


  ## Change a package selection or update the CLI


  - Use `install PACKAGE_DIR` or `install --bundled PACKAGE@VERSION` to make exact
  snapshots available. The project keeps its current selection until an upgrade is
  applied.

  - Preview the exact `FROM` and `TO` packages and selected instances with `upgrade
  preview`. Read affected projects, preserved references, conflicts and any saved
  work that would lose its bindings. Pass the returned digest and the same inputs
  to `upgrade apply`. Keep the receipt for a verified return to the previous selection.

  - For a new CLI binary, verify the exact artifact from an isolated environment and
  use `workspace inspect`. When the output identifies a supported legacy schema, stop
  using the older executable for that workspace and use `workspace adopt --expected-schema
  DIGEST`. Read the verified backup path and digest before operating on the adapted
  workspace.


  ## Set up a workspace or inspect history


  `init DIR` creates a workspace with the declared built-in releases and reports the
  recommended core. Use `install PACKAGE_DIR` for an exact package and `register INSTANCE_FILE_OR_DIR`
  for a prepared instance. Re-register changed configuration with `--expected-config
  DIGEST`. Move an instance explicitly with `instance move` and its current digest.
  Build or edit the needed files in the local environment.


  Local agent catalogs receive only explicitly selected `native_skills`. Use `native-skills
  preview PROJECT` to see the file plan and `native-skills sync PROJECT --expected-plan
  DIGEST` to apply it. Use `--recursive` on both commands to select the project and
  its registered descendants. Normal FlowKit skill lookups remain available for the
  whole declared catalog.


  `diagnostic report SESSION --output FILE` retrieves recorded commands, outputs,
  sources and historical snapshots. Use it when the user requests evidence of what
  FlowKit delivered or committed. For ordinary work, return the outcome, exact result
  reference, and any unresolved condition.


  - [Work, handoff and recovery](references/work.md) gives work-tree inputs, handoff
  and completion examples.

  - [Workspace and instruction routes](references/workspaces.md) covers setup, address
  selection, ancestry and recorded sessions.

  - [Materials and publication](references/materials.md) covers exact references,
  relations, placement and compound completion.

  - [Package and CLI upgrades](references/upgrades.md) covers the project plan, rollback
  receipt, compatibility check and backup.


  ROOT-SHARED. Указывай точный идентификатор работы при передаче результата.


  BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно.


  ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную
  запись.


  ALPHA-STYLE. Приводи проверенные байты в кодовом выделении.


  # Use the common ontology


  A project instance owns its live map and policy. A note ID identifies a material
  through revisions and paths. An exact note reference pins the content and the relations
  of one edition. A graph target of kind `instance` identifies the project. To pin
  specific terms or an earlier statement about a project, refer to the exact note
  edition containing them.


  Use `core.note@0.2.0` for general Markdown. A package can supply another exact type
  when its required attributes or permitted relation endpoints carry subject-specific
  meaning. Read the selected rules with the project''s `placement context` before
  publishing. Retain the versions of sources you actually used.


  Each graph edge has a direction and a declared exact relation ID. Use the content,
  meaning and version of each endpoint to verify your choice. The procedure for reading,
  revising and placing material is in [the material guide](../skills/flowkit/references/materials.md).


  # Materials and versions


  A material''s ID is stable across revisions. Use `read INSTANCE ID@VERSION` for
  the edition you actually received or intend to cite. Use `graph INSTANCE ID@VERSION`
  to examine exact edges. `--direction incoming|outgoing|both`, `--scope current|history`
  and `--relation EXACT_TYPE` select the graph view. A relation target may stay historical
  even though the current map contains a newer edition.


  Published notes have a Markdown body and typed frontmatter with `id`, `version`,
  `type`, `relations`, and type-specific attributes when permitted. The foundational
  type `core.note@0.2.0` needs no attributes. Read the type and relation instructions
  for other kinds. Use `{kind: note, id: ID, version: N}` for an exact note target
  or `{kind: instance, id: PROJECT}` for a permitted project target.


  | Relation | Direction |

  |---|---|

  | `core.based_on` | This material uses an identified source or decision. |

  | `core.part_of` | This part belongs to the target whole. |

  | `core.requires` | This material depends on the target to be understood, applied,
  or completed. |

  | `core.refines` | This material makes a target statement more precise while retaining
  its meaning. |

  | `core.illustrates` | This example demonstrates a target idea or behavior. |

  | `core.about` | The target is a main subject of this material. |


  Use the exact definition ID, including its version, in `relations`. Markdown links
  are readable navigation. Graph edges require explicit relation declarations.


  ## Publish into a registered role


  ```bash

  flowkit placement context INSTANCE --role ROLE --type EXACT_TYPE

  flowkit place INSTANCE draft.md --to materials/title.md --role ROLE --type EXACT_TYPE
  --map-revision N

  flowkit read INSTANCE ID@VERSION

  ```


  Choose the recipient and role from the assignment. Use the returned rules, template
  when present, and `map_revision`. The destination is instance-relative. Supply required
  metadata and a nonempty body. For a new revision, retain the established path, ID
  and type and set `based_on` to the current edition. Omit the published `version`
  in a draft. If the role, map revision or material version changed, read the latest
  context and reconcile before retrying.


  ## Publish a report with completion


  Prepare the ordinary result and a separate publication request. Omit the reserved
  field from the result. FlowKit inserts the exact reference before validating the
  transition.


  ```yaml

  draft: report.md                  # Reads the report from the command''s working
  directory.

  to: materials/report.md           # Selects the path under the target instance.

  role: reports                     # Selects its declared publication role.

  type: core.note@0.2.0             # Chooses the exact allowed type.

  expected_map_revision: 3          # Protects the current material map.

  result_field: report              # Receives the exact {id, version} in the result.

  ```


  Use `work finish TARGET WORK --revision N --result-file result.yaml --publish-file
  publication.yaml` with the applicable state and plan selectors. Work, plan, map
  and material revisions commit together. When an already published report is the
  result, pass its exact reference using the workflow''s result contract.


  Use `material move INSTANCE ID@VERSION --to RELPATH --role ROLE --map-revision N`
  to record a new location. `material rename INSTANCE ID@VERSION --title TITLE --map-revision
  N` creates a titled revision. To record a split, merge or replacement, read the
  exact from/to editions and use `material lineage` with the appropriate `--kind`,
  repeated `--from` and `--to` arguments, and the reason.


  Сформулируйте один вопрос, дайте проверяемое объяснение и свяжите его с точными
  использованными материалами.


  # core.based_on


  The source uses the target as evidence, a decision, or earlier content that shaped
  it. Point from an explanation or result to the exact edition actually used. Confirm
  that the target supplies a fact, constraint or decision relevant to the source.
  When a later target edition appears, the existing relationship remains pinned to
  the original.


  # core.part_of


  The source is a component of the whole named by the target. Point from a component
  such as a placement rule to the contract that includes it. Check the target edition
  when updating the current hierarchy.


  # core.requires


  The target supplies something needed to understand, apply or complete the source.
  Point from the dependent material to the exact prerequisite. State what depends
  on it and under which conditions the dependency applies.


  # core.refines


  The source makes a statement in the target more precise while retaining its meaning.
  Point from the specific explanation to the exact earlier statement. Identify the
  question being narrowed and preserve the applicable boundaries.


  # core.illustrates


  The source is a concrete example of the target''s idea, pattern or behavior. Point
  from the example to the exact statement illustrated. Give the relevant inputs and
  observations so the reader can tell what the example demonstrates.


  # core.about


  The target is a main subject of the source. A review of a registered project''s
  readiness can target that instance. A document examining a particular result can
  target its exact note edition. Choose the subject whose identity the reader needs
  to recover.


  BETA-LOCAL-STYLE. Передавай факт совпадения отдельным полем matches.


  BETA-ONTOLOGY. Отчёт фиксирует ожидаемое и прочитанное значения и итог независимой
  проверки.


  BETA-PACKAGE-STYLE. Пиши поля результата буквально и передавай matches как boolean.


  Проверка — проект alpha, владелец beta-local, вхождение create-marker.marker.inspect.check.compare.

  Если общий контекст уже получен, возьми команду `flowkit work instructions`

  из сохранённой работы у beta-local и добавь `--pointer /task`.

  В зарегистрированной сессии передай её ключ через `--session`.


  - compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные
  строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace
  skill instructions alpha create-marker.marker.inspect.check.compare --session eb044c17d5b140399b71866cc8c79499


  - verify-marker (create-marker.marker.inspect.check) — Независимо читает файл и
  сравнивает его с ожиданием.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace
  skill instructions alpha create-marker.marker.inspect.check --session eb044c17d5b140399b71866cc8c79499


  - compare (create-marker.marker.inspect.check.compare) — Сравнивает прочитанные
  строки с точным ожидаемым значением.. flowkit --workspace /home/dmitriy/study/experimental/flowkit-test-workspace
  skill instructions alpha create-marker.marker.inspect.check.compare --session eb044c17d5b140399b71866cc8c79499


  Вход — expected и actual; для двух чтений также repeated.


  Выход — matches, логическое значение точного равенства всех прочитанных значений
  с expected.


  Проверь одно чтение в режиме SINGLE.


  Сравни строки побайтно в UTF-8. Сохрани значимость регистра, пробелов и завершающего
  перевода строки. Передай matches как boolean.

  '
````

</details>

</details>

<a id="call-5.5.2"></a>

<details>
<summary>5.5.2 · flowkit work show alpha w2</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/resources`

Исходный файл · [instances/alpha/work/tree.yaml](#mock-source-f8daf8fff0c6553a5786d07ef7ea52b67c717fb7f888b10c58e557ea06c5a20c)

- `instance:alpha/work/tree.yaml`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · none

<details>
<summary>Дословный stdout</summary>

```markdown
**`w2` · Проверить содержимое файла · В работе · Организуем независимое чтение** · revision 2

Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой последовательностью.

**Main question** — Читает ли потребитель ровно четыре байта BLUE?

### Questions

1. Каковы длина и фактические байты файла?
2. Есть ли лишний пробел или перевод строки?
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
```

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace work show alpha w2 --session eb044c17d5b140399b71866cc8c79499
```

```yaml
target: alpha
work: w2
```

Зафиксированный результат

```yaml
instance: alpha
id: w2
name: w2
parent: w1
description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой
  последовательностью.
main_question: Читает ли потребитель ровно четыре байта BLUE?
questions:
- Каковы длина и фактические байты файла?
- Есть ли лишний пробел или перевод строки?
materials: []
title: Проверить содержимое файла
current_state: Организуем независимое чтение
status: in_progress
outcome: null
revision: 2
path: w1/w2
status_label: В работе
children: []
```

</details>

</details>

</details>

</details>

<a id="call-5.6"></a>

<details>
<summary>5.6 · flowkit close w2 --note &#x27;Прочитаны четыре байта BLUE, значение совпало&#x27;</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/resources`

Исходный файл · [instances/alpha/work/tree.yaml](#mock-source-f8daf8fff0c6553a5786d07ef7ea52b67c717fb7f888b10c58e557ea06c5a20c)

- `instance:alpha/work/tree.yaml`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · synchronized

<details>
<summary>Дословный stdout</summary>

```markdown
**`w2` · Проверить содержимое файла · Выполнено · Организуем независимое чтение** · revision 3

Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой последовательностью.

**Main question** — Читает ли потребитель ровно четыре байта BLUE?

### Questions

1. Каковы длина и фактические байты файла?
2. Есть ли лишний пробел или перевод строки?

### Outcome

Прочитаны четыре байта BLUE, значение совпало
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: done
    outcome: Прочитаны четыре байта BLUE, значение совпало
    revision: 3
    action: status
    at: '2026-12-01T23:27:11+00:00'
```

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace close w2 --note 'Прочитаны четыре байта BLUE, значение совпало' --session 7ea1642aa52c46b9ab32f681de66852f
```

```yaml
work: w2
outcome: Прочитаны четыре байта BLUE, значение совпало
target: alpha
```

Зафиксированный результат

```yaml
instance: alpha
id: w2
name: w2
parent: w1
description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с ожидаемой
  последовательностью.
main_question: Читает ли потребитель ровно четыре байта BLUE?
questions:
- Каковы длина и фактические байты файла?
- Есть ли лишний пробел или перевод строки?
materials: []
title: Проверить содержимое файла
current_state: Организуем независимое чтение
status: done
outcome: Прочитаны четыре байта BLUE, значение совпало
revision: 3
path: w1/w2
status_label: Выполнено
children: []
```

</details>

</details>

</details>

</details>

<a id="call-6"></a>

<details>
<summary>6 · flowkit work update alpha w1 --revision 2</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/resources`

Исходный файл · [instances/alpha/work/tree.yaml](#mock-source-410a571d62efd2f9db9b2b4ba5dae9af705e073806e81c307e30673c5a2b2cf9)

- `instance:alpha/work/tree.yaml`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · synchronized

<details>
<summary>Дословный stdout</summary>

```markdown
**`w1` · Записать метку BLUE · В работе · Проверка пройдена. Ждём ревью человека** · revision 3

Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого чтения.

**Main question** — По каким признакам можно принять записанную метку?

### Questions

1. В каких случаях создание файла нужно остановить?
2. Как убедиться, что в конце BLUE нет перевода строки?
3. Что предъявить человеку для ревью среза?

### Subtasks

- **Проверить содержимое файла** — Выполнено · `w2`
  Организуем независимое чтение
  Итог — Прочитаны четыре байта BLUE, значение совпало
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Проверка пройдена. Ждём ревью человека
    status: in_progress
    outcome: null
    revision: 3
    action: update
    at: '2026-12-01T23:27:12+00:00'
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: done
    outcome: Прочитаны четыре байта BLUE, значение совпало
    revision: 3
    action: status
    at: '2026-12-01T23:27:11+00:00'
```

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace work update alpha w1 --revision 2 --situation 'Проверка пройдена. Ждём ревью человека' --session 4ad6f52ab1e845798f61fe4f024c1888
```

```yaml
target: alpha
work: w1
revision: 2
input:
  current_state: Проверка пройдена. Ждём ревью человека
```

Зафиксированный результат

```yaml
instance: alpha
id: w1
name: w1
parent: null
description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого
  чтения.
main_question: По каким признакам можно принять записанную метку?
questions:
- В каких случаях создание файла нужно остановить?
- Как убедиться, что в конце BLUE нет перевода строки?
- Что предъявить человеку для ревью среза?
materials: []
title: Записать метку BLUE
current_state: Проверка пройдена. Ждём ревью человека
status: in_progress
outcome: null
revision: 3
path: w1
status_label: В работе
children:
- id: w2
  name: w2
  parent: w1
  description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с
    ожидаемой последовательностью.
  main_question: Читает ли потребитель ровно четыре байта BLUE?
  questions:
  - Каковы длина и фактические байты файла?
  - Есть ли лишний пробел или перевод строки?
  materials: []
  title: Проверить содержимое файла
  current_state: Организуем независимое чтение
  status: done
  outcome: Прочитаны четыре байта BLUE, значение совпало
  revision: 3
  path: w1/w2
  status_label: Выполнено
  children: []
```

</details>

</details>

<a id="call-7"></a>

<details>
<summary>7 · flowkit work show alpha w1</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/resources`

Исходный файл · [instances/alpha/work/tree.yaml](#mock-source-8ae2165bdf2bba7d4ada4dcd3c45658c55e2c08640a1f87b354a3af8dcb079c8)

- `instance:alpha/work/tree.yaml`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · none

<details>
<summary>Дословный stdout</summary>

```markdown
**`w1` · Записать метку BLUE · В работе · Проверка пройдена. Ждём ревью человека** · revision 3

Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого чтения.

**Main question** — По каким признакам можно принять записанную метку?

### Questions

1. В каких случаях создание файла нужно остановить?
2. Как убедиться, что в конце BLUE нет перевода строки?
3. Что предъявить человеку для ревью среза?

### Subtasks

- **Проверить содержимое файла** — Выполнено · `w2`
  Организуем независимое чтение
  Итог — Прочитаны четыре байта BLUE, значение совпало
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Проверка пройдена. Ждём ревью человека
    status: in_progress
    outcome: null
    revision: 3
    action: update
    at: '2026-12-01T23:27:12+00:00'
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: done
    outcome: Прочитаны четыре байта BLUE, значение совпало
    revision: 3
    action: status
    at: '2026-12-01T23:27:11+00:00'
```

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace work show alpha w1 --session 4ad6f52ab1e845798f61fe4f024c1888
```

```yaml
target: alpha
work: w1
```

Зафиксированный результат

```yaml
instance: alpha
id: w1
name: w1
parent: null
description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого
  чтения.
main_question: По каким признакам можно принять записанную метку?
questions:
- В каких случаях создание файла нужно остановить?
- Как убедиться, что в конце BLUE нет перевода строки?
- Что предъявить человеку для ревью среза?
materials: []
title: Записать метку BLUE
current_state: Проверка пройдена. Ждём ревью человека
status: in_progress
outcome: null
revision: 3
path: w1
status_label: В работе
children:
- id: w2
  name: w2
  parent: w1
  description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить с
    ожидаемой последовательностью.
  main_question: Читает ли потребитель ровно четыре байта BLUE?
  questions:
  - Каковы длина и фактические байты файла?
  - Есть ли лишний пробел или перевод строки?
  materials: []
  title: Проверить содержимое файла
  current_state: Организуем независимое чтение
  status: done
  outcome: Прочитаны четыре байта BLUE, значение совпало
  revision: 3
  path: w1/w2
  status_label: Выполнено
  children: []
```

</details>

</details>

<a id="call-8"></a>

<details>
<summary>8 · flowkit work list alpha</summary>

Рабочий каталог · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures`

Формат ответа · markdown

<details>
<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>

Исходный файл · [instances/alpha/instance.yaml](#mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c)

- `instance:alpha/instance.yaml#/resources`

Исходный файл · [instances/alpha/work/tree.yaml](#mock-source-8ae2165bdf2bba7d4ada4dcd3c45658c55e2c08640a1f87b354a3af8dcb079c8)

- `instance:alpha/work/tree.yaml`

</details>

### Ответ и доставка

Код завершения · 0

Запись файлов · none

<details>
<summary>Дословный stdout</summary>

```markdown
## Work in `alpha`

- **Записать метку BLUE** — В работе · `w1`
  Проверка пройдена. Ждём ревью человека
  - **Проверить содержимое файла** — Выполнено · `w2`
    Организуем независимое чтение
    Итог — Прочитаны четыре байта BLUE, значение совпало
```

</details>

<details>
<summary>Дословный stderr</summary>

```

```

</details>

```yaml
status: written
```

<details>
<summary>Состояние после команды</summary>

#### Экземпляр `alpha`

**works/tree** · `tree` · work_tree

Путь в примере · `/home/dmitriy/study/experimental/flowkit-test-workspace/project-fixtures/instances/alpha/work/tree.yaml`

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Проверка пройдена. Ждём ревью человека
    status: in_progress
    outcome: null
    revision: 3
    action: update
    at: '2026-12-01T23:27:12+00:00'
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: done
    outcome: Прочитаны четыре байта BLUE, значение совпало
    revision: 3
    action: status
    at: '2026-12-01T23:27:11+00:00'
```

</details>

<details>
<summary>Полная команда и нормализованный вход</summary>

```sh
/home/dmitriy/study/experimental/flowkit/flowkit/__main__.py --workspace /home/dmitriy/study/experimental/flowkit-test-workspace work list alpha --session 4ad6f52ab1e845798f61fe4f024c1888
```

```yaml
target: alpha
```

Зафиксированный результат

```yaml
instance: alpha
works:
- id: w1
  name: w1
  parent: null
  description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат независимого
    чтения.
  main_question: По каким признакам можно принять записанную метку?
  questions:
  - В каких случаях создание файла нужно остановить?
  - Как убедиться, что в конце BLUE нет перевода строки?
  - Что предъявить человеку для ревью среза?
  materials: []
  title: Записать метку BLUE
  current_state: Проверка пройдена. Ждём ревью человека
  status: in_progress
  outcome: null
  revision: 3
  path: w1
  status_label: В работе
  children:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: done
    outcome: Прочитаны четыре байта BLUE, значение совпало
    revision: 3
    path: w1/w2
    status_label: Выполнено
    children: []
```

</details>

</details>

</details>

## Снимки файлов макета

<a id="mock-source-91cbbbec53772332efa74dbf657b5d29abb5b8de8eaae61cee2683548dd79c3c"></a>

<details>
<summary>instances/alpha/instance.yaml · 91cbbbec5377</summary>

```yaml
connections:
  verifier: beta-local
context:
  views:
    baseline:
      assembly:
      - project
      - style
      project:
        file: project/project.md
      style:
        file: project/style.md
    entry:
      include: context:project/baseline
dependencies:
- mock-beta@0.2.0
- core@0.3.0
extension: mock-alpha@0.2.0
id: alpha
parent: mock-branch
resources:
  work_tree: work/tree.yaml
```

</details>

<a id="mock-source-52464d360e1847c98bcb6fcc64e5fbbe581c1f37abcaca1235537b040846bb78"></a>

<details>
<summary>instances/alpha/work/tree.yaml · 52464d360e18</summary>

```yaml
format: 1
works: {}
```

</details>

<a id="mock-source-ac1dad0c6d9a7c60cc7b633f618449de76dc9d8c5a88b63ed3678b741d284977"></a>

<details>
<summary>instances/alpha/work/tree.yaml · ac1dad0c6d9a</summary>

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
```

</details>

<a id="mock-source-a826117e40d78cc67464717844a63aacd9119ae79a97c819ab2190819e72cd4a"></a>

<details>
<summary>instances/alpha/work/tree.yaml · a826117e40d7</summary>

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
```

</details>

<a id="mock-source-8a31af12236c9fec960c235b810a30708091079419d2d60e74aeff4476c1b4f6"></a>

<details>
<summary>instances/beta-local/instance.yaml · 8a31af12236c</summary>

```yaml
connections:
  mirror: beta-mirror
context:
  views:
    baseline:
      assembly:
      - project
      - style
      project:
        file: project/project.md
      style:
        file: project/style.md
    ontology:
      include: pkg:mock-beta@0.2.0/extension.yaml#/context/views/ontology
extension: mock-beta@0.2.0
id: beta-local
parent: mock-branch
resources: {}
```

</details>

<a id="mock-source-d0e78507a0087e1a65f8c8df56ab1a6cd494a6f63132fbdb8e1afe177674bb1a"></a>

<details>
<summary>instances/alpha/work/tree.yaml · d0e78507a008</summary>

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
```

</details>

<a id="mock-source-f8daf8fff0c6553a5786d07ef7ea52b67c717fb7f888b10c58e557ea06c5a20c"></a>

<details>
<summary>instances/alpha/work/tree.yaml · f8daf8fff0c6</summary>

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
```

</details>

<a id="mock-source-410a571d62efd2f9db9b2b4ba5dae9af705e073806e81c307e30673c5a2b2cf9"></a>

<details>
<summary>instances/alpha/work/tree.yaml · 410a571d62ef</summary>

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: done
    outcome: Прочитаны четыре байта BLUE, значение совпало
    revision: 3
    action: status
    at: '2026-12-01T23:27:11+00:00'
```

</details>

<a id="mock-source-8ae2165bdf2bba7d4ada4dcd3c45658c55e2c08640a1f87b354a3af8dcb079c8"></a>

<details>
<summary>instances/alpha/work/tree.yaml · 8ae2165bdf2b</summary>

```yaml
format: 1
works:
  w1:
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Согласованы новый файл и точные байты. Требуется независимая проверка
      и ревью человека.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Записываем метку и проверяем результат
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:10+00:00'
    note: Записываем метку и проверяем результат
  - id: w1
    name: w1
    parent: null
    description: Создать tmp/blue.txt в рабочем каталоге и предоставить результат
      независимого чтения.
    main_question: По каким признакам можно принять записанную метку?
    questions:
    - В каких случаях создание файла нужно остановить?
    - Как убедиться, что в конце BLUE нет перевода строки?
    - Что предъявить человеку для ревью среза?
    materials: []
    title: Записать метку BLUE
    current_state: Проверка пройдена. Ждём ревью человека
    status: in_progress
    outcome: null
    revision: 3
    action: update
    at: '2026-12-01T23:27:12+00:00'
  w2:
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Проверяющему переданы путь файла и ожидаемые байты 42 4c 55 45.
    status: open
    outcome: null
    revision: 1
    action: create
    at: '2026-12-01T23:27:10+00:00'
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: in_progress
    outcome: null
    revision: 2
    action: status
    at: '2026-12-01T23:27:11+00:00'
    note: Организуем независимое чтение
  - id: w2
    name: w2
    parent: w1
    description: Прочитать tmp/blue.txt из рабочего каталога как байты и сравнить
      с ожидаемой последовательностью.
    main_question: Читает ли потребитель ровно четыре байта BLUE?
    questions:
    - Каковы длина и фактические байты файла?
    - Есть ли лишний пробел или перевод строки?
    materials: []
    title: Проверить содержимое файла
    current_state: Организуем независимое чтение
    status: done
    outcome: Прочитаны четыре байта BLUE, значение совпало
    revision: 3
    action: status
    at: '2026-12-01T23:27:11+00:00'
```

</details>
