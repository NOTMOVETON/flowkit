# Portal, research, and prototyping

Portal explores how to recover the result of creating a request after a timeout. The research workflow tests a hypothesis in a minimal model, compares observations, and publishes a report in Portal. Run the commands below from the repository root with the [CLI installed](../README.md#installation).

- [Prepare the demo instance](#prepare-the-demo-instance)
- [Read the plan](#read-the-plan)
- [Start and delegate runs](#start-and-delegate-runs)
- [Review and publish the result](#review-and-publish-the-result)
- [Save project state](#save-project-state)

| Component | Role in the example |
| --- | --- |
| [Portal / slate@0.5.1](portal/guide.md) | The project where people discuss scenarios, prepare implementation, and accept the result. Only `slate-discuss` can call `research`. |
| [research@0.4.1](research/README.md) | The base research package, including a standalone synthesis skill and report type. |
| [research-code](research-code/README.md) | A Research instance with an extended catalog and a separate prototyping call. |
| [prototyping@0.1.1](prototyping/README.md) | A skill that builds a minimal model and returns a verifiable observation. |

```mermaid
sequenceDiagram
    participant P as Portal discussion
    participant R as research-code worker
    participant T as Prototyping
    participant F as FlowKit
    P->>R: Question, report format, and destination instance
    R->>T: Check behavior in a minimal model
    T-->>R: Observations and limitations
    R->>R: Compare observations with synthesize
    R->>F: Read Portal rules and publish the report
    F-->>R: Exact version reference
    R-->>P: Conclusion and reference for resuming the discussion
```

## Prepare the demo instance

Work with a copy of Portal so the result is written there. Register Portal and `research-code` using their existing `instance.yaml` files. The [quickstart](../README.md#quickstart) uses `create` to set up a fresh instance. The helper explicitly selects YAML for the script fragments that parse responses; ordinary interactive commands use readable text by default. Use the helper functions to select the workspace and read a response field.

```bash
demo="$(mktemp -d)"
flowkit init "$demo"
fk() { flowkit --workspace "$demo" --format yaml "$@"; }
field() {
    python -c 'import sys, yaml; x=yaml.safe_load(sys.stdin); assert x["ok"], x; x=x["result"]
for key in sys.argv[1:]:
    x=x[key]
print(x)' "$@"
}

cp -R examples/portal "$demo/portal"
fk install examples/portal/extension
fk install examples/research/extension
fk install examples/prototyping/extension
fk register examples/research-code/instance.yaml
fk register "$demo/portal/instance.yaml"
```

## Read the plan

```bash
fk call roadmap.context --args '{instance: portal, entry: slate-discuss, work: discussion-07}'
fk call roadmap.context --args '{instance: portal, entry: slate-discuss, mode: next}'
```

The first response shows where the safe retry discussion paused at architecture review. The second selects the next discussion, on invitation-based registration. The [snapshot guide](portal/guide.md) links work items to assignments and implementation slices. The commands below create new runs with separate UUIDs for the demonstration.

## Start and delegate runs

```bash
cat > "$demo/discussion.yaml" <<'YAML'
question: Can a request be created safely by retrying with the same key after a timeout?
context: Test this in a local model. The guarantees of the live API are unknown.
YAML
discussion="$(fk start portal slate-discuss --input-file "$demo/discussion.yaml" | field id)"
fk call connection.describe --args "{run: '$discussion', connection: research}"

cat > "$demo/research.yaml" <<'YAML'
question: Will two requests with the same key leave one record in the local model?
YAML
research_call="$(fk delegate "$discussion" research --revision 1 --input-file "$demo/research.yaml")"
research="$(field child id <<< "$research_call")"
field worker_command <<< "$research_call"
fk resume "$research"

prototype_call="$(fk delegate "$research" prototype --revision 1 --input 'In a model using a Python dict, process the same key twice and check the record count.')"
prototype="$(field child id <<< "$prototype_call")"
fk resume "$prototype"
```

In an agent environment, give the worker its `worker_command`. The [caller instructions](portal/connections/research/caller.md) define settings for the research subagent. The [Portal catalog](portal/process.yaml) binds `destination` and `report_format` for the worker.

## Review and publish the result

```bash
python - <<'PY'
from collections import Counter

same_keys = Counter()
distinct_keys = Counter()
for key in ("request-1", "request-1"):
    same_keys.setdefault(key, 1)
for key in ("request-1", "request-2"):
    distinct_keys.setdefault(key, 1)

assert len(same_keys) == 1
assert len(distinct_keys) == 2
PY

fk finish "$prototype" --revision 1 --result 'The local model kept one record for repeated use of a key and two records for distinct keys.'
fk call skill.context --args "{run: '$research', skill: synthesize, input: {materials: 'One record for a repeated key and two for distinct keys. Requests ran sequentially.'}}"
fk context portal --for place --role research_reports --type research.report@0.4.1

cat > "$demo/report.md" <<'MARKDOWN'
## Question and scope

How does the key affect the number of records in a sequential local model?

## Conclusion and evidence

The Python check produced one record for two requests with the same key and two records for distinct keys.

## Limitations and open questions

The live API, concurrent requests, key retention, and response after a timeout require separate verification.
MARKDOWN

cat > "$demo/report-metadata.yaml" <<'YAML'
attributes:
  evidence_origin: illustrative
YAML

report="$(fk place portal "$demo/report.md" \
    --to 'Research/Request creation/Retry with the same key.md' \
    --type research.report@0.4.1 --metadata "$demo/report-metadata.yaml" \
    --role research_reports --request-id portal-example-report)"
report_ref="$(field ref <<< "$report")"
test -f "$demo/portal/archive/$(field id <<< "$report")/v1/Retry with the same key.md"
fk read portal "$(field id <<< "$report")@$(field version <<< "$report")"

research_revision="$(fk call run.get --args "{run: '$research'}" | field revision)"
fk call run.finish --args "{run: '$research', revision: $research_revision, result: 'The illustrative check establishes the behavior of the model alone. Report $report_ref.', materials: [{id: '$(field id <<< "$report")', revision: $(field revision <<< "$report")}]}"
fk resume "$discussion"
discussion_revision="$(fk call run.get --args "{run: '$discussion'}" | field revision)"
fk finish "$discussion" --revision "$discussion_revision" --result "Report $report_ref is saved. The live API contract remains open pending verification of its guarantees."
```

The current report appears in its topic folder, and the exact version is saved in the archive of the Portal copy. `map.yaml` points to the current file. The `run.finish` call stores the exact report revision in the research run’s `result_materials`. Run records retain their individual results and references to child runs.

## Save project state

After running the preceding commands, begin preparing the recovery slice in the demo plan. Read the current documents, add a project work item at the `slate-prepare` stage, and link it to the `recovery` item.

```bash
fk state portal active implementation_plan > "$demo/state-current.yaml"
python - "$demo/state-current.yaml" "$demo/state-changes.yaml" <<'PY'
from pathlib import Path
import sys
import yaml

current = yaml.safe_load(Path(sys.argv[1]).read_text())
documents = {doc["role"]: doc for doc in current["result"]["documents"]}
active = documents["active"]["value"]
plan = documents["implementation_plan"]["value"]
item = next(entry for entry in plan["items"] if entry["id"] == "recovery")
work = "recovery-demo"
item["work"] = work
active["work"].append({
    "id": work,
    "entry": "slate-implement",
    "stage": "slate-prepare",
    "status": "active",
    "task": item["task"],
    "refs": [],
})
changes = [
    {"role": role, "expected": doc["digest"], "value": doc["value"]}
    for role, doc in documents.items()
]
Path(sys.argv[2]).write_text(yaml.safe_dump(changes, allow_unicode=True))
PY
fk state portal --save "$demo/state-changes.yaml" --request-id portal-example-recovery
fk call roadmap.context --args '{instance: portal, entry: slate-implement, work: recovery-demo}'
```

The final response links `recovery-demo` to the `recovery` item and the preparation task. If the worker needs its own CLI run, call `start` or `delegate` separately.
