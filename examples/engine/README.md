# Engine examples

Use a fresh temporary directory for each walkthrough. Run these commands from the repository root with `flowkit-engine` on your path. In a checkout, run `uv sync --locked` and `source .venv/bin/activate` first.

## Try a project with an optional research link

Follow the [workspace walkthrough](../../process/knowledge/packages/engine/context.md#compare-two-calls). Compare `lab.code.discuss.architecture` and `sandbox.code.discuss.architecture`. The lab route exposes a research contract. The sandbox has a separate instance of the same code extension. Neither preview runs code.

## Save progress with one Python operation

Review [the manifest](progress/extension.yaml) and [the handler](progress/handler.py) before enabling it. This package has no skills. It accepts a milestone and proposes a new snapshot. The engine checks, records and returns the result. The code runs with your operating-system permissions.

```bash
demo="$(mktemp -d)"
cp examples/engine/progress-project.yaml "$demo/flowkit.yaml"
flowkit-engine --root "$demo" install examples/engine/progress
flowkit-engine --root "$demo" validate
flowkit-engine --root "$demo" --session guide brief first.progress
flowkit-engine --root "$demo" --session guide request state --args '{"instance":"first"}'
```

Compare the digest shown by the install with a fresh validation of the reviewed source. Grant execution only if they match and you trust that code. Use a disposable user configuration directory for this example.

```bash
export XDG_CONFIG_HOME="$(mktemp -d)"
digest="$(flowkit-engine --json validate examples/engine/progress | python3 -c 'import json,sys; print(json.load(sys.stdin)["digest"])')"
flowkit-engine --root "$demo" trust progress@1.0.0 --digest "$digest"
request='{"instance":"first","operation":"progress","inputs":{"done":"Verified the parser"},"expected_revision":0,"request_id":"parser-1"}'
flowkit-engine --root "$demo" --session guide request call --args "$request"
```

Expect `ok: true`, `revision: 1` and `mutation.status: saved`. Continue from this receipt. The next steps deliberately simulate a lost response and inspect the other instance.

```bash
flowkit-engine --root "$demo" --session guide request call --args "$request"
flowkit-engine --root "$demo" --session guide request state --args '{"instance":"second"}'
flowkit-engine --root "$demo" revoke progress@1.0.0
```

The repeated call returns `replayed` at revision 1. The second instance stays at revision 0. See the [operation contract](../../process/knowledge/packages/engine/operations.md) for stale writes and retry rules. The [acceptance scenarios](../../process/knowledge/packages/engine/scenarios.md) connect each file ending in `-cases.yaml` to its intended behavior.
