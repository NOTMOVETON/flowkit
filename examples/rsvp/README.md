# RSVP: one application, two instances

`rsvp-dev` is where the RSVP extension is developed. `reading` is where readers use it. The `rsvp@0.1.2` package contains a [small application](extension/app/read.py), rules, and the `read-book` skill. Developers need `code-process`; readers do not. Neither project inherits the other's materials or permissions.

## Read a text

In Bash from `examples/rsvp/`, with FlowKit 0.8.2 and Python 3:

```bash
demo="$(mktemp -d)"
cp -R reading "$demo/reading"
flowkit init "$demo/workspace"
fk() { flowkit --workspace "$demo/workspace" "$@"; }
fk install "$PWD/extension"
fk register "$demo/reading"
fk session open reading --context
fk skill instructions reading read-book
fk instructions pkg:rsvp@0.1.2 app/read.py
```

Installation records the text of `app/read.py` in the package snapshot but does not run it or install dependencies. The last command shows the installed source. Review the code before running it. For this demonstration, use the supplied source without modifications:

```bash
python3 extension/app/read.py "$demo/reading/sample.txt" --start 2 --delay 0
```

The application prints `рекой.`, `Лодка`, and `ждёт.` from the supplied Russian sample, one word per line. Without `--delay 0`, it pauses between words. Press Ctrl+C to see the next index. It does not change the book or save your position automatically.

## Make prototyping available only to the architect

Continue in the same shell. Create a **separate** source project and a laboratory. Only the author prepares the configuration from the [static input](../../tests/fixtures/spaces/extensions.yaml) with Python and PyYAML. Readers skip this step and do not need PyYAML.

```bash
fk install ../../extensions/research
fk install ../../extensions/code-process
fk project create research@0.7.3 laboratory lab "$demo/lab" --language English
fk project create code-process@0.7.3 development rsvp-dev "$demo/rsvp-dev" --language English
cp -R extension "$demo/rsvp-dev/extension"
python3 - "$demo/rsvp-dev" <<'PY'
from pathlib import Path
import sys, yaml
project = Path(sys.argv[1])
manifest = project / 'instance.yaml'
local = yaml.safe_load(Path('../../tests/fixtures/spaces/extensions.yaml').read_text())['rsvp']['development']
config = yaml.safe_load(manifest.read_text())
config.setdefault('occurrences', {}).update(local.pop('occurrences'))
manifest.write_text(yaml.safe_dump({**config, **local}, allow_unicode=True, sort_keys=False))
(project / 'project.md').write_text('Develop the RSVP extension in extension/. Use only synthetic text. Reader data is unavailable.\n')
PY
fk register "$demo/lab"
fk register "$demo/rsvp-dev"
fk session open rsvp-dev --context
fk skill children rsvp-dev discuss
fk skill children rsvp-dev architecture
fk skill children rsvp-dev discuss.architecture
fk skill view rsvp-dev discuss.architecture.prototype contract
```

```text
rsvp-dev · code-process                reading · rsvp
├── discuss                             └── read-book
│   ├── scenarios
│   ├── architecture
│   │   └── prototype → lab
│   └── document
├── architecture (without prototype)
└── implement
```

This is part of the tree. `connections.experiments` points to the laboratory, and `occurrences.discuss.architecture` defines where the skill is available. The local `instructions` ask the architect to agree on the question **before** running a probe. The `brief` explains why the probe is needed, and the `contract` lists the five inputs to prepare. `shared` sets the constraints for the agent carrying out the work. If inspecting the source is enough, skip the experiment. At handoff, the agent receives the assignment through `work instructions`, not the full discussion. See the [handoff check](../../tests/test_coordinators.py).

Edits in `rsvp-dev/extension` do not change the registered library. To ship an update, release a new package version and agree separately on the [instance upgrade](../../process/knowledge/contracts/technical/19-workspace-upgrade.md).
