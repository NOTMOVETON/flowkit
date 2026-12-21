# How to make research available only to the architect

In this example, the owner of `cards` connects `lab` to a specific step without changing either package. `library` brings together knowledge from its descendants, but not from laboratories. The `research` connection alone does not add a skill. `occurrences` defines where the skill is available, and `shared` defines the local constraints for the agent carrying out the work and its helpers. The laboratory provides the contract.

Run the following from the repository root in Bash with FlowKit 0.8.2 and PyYAML. For brevity, use the declaration from the [test fixture](../../tests/fixtures/spaces/extensions.yaml).

```bash
W=$(mktemp -d)
fk() { flowkit --workspace "$W" "$@"; }
flowkit init "$W"
for package in wiki research code-process; do fk install "extensions/$package"; done
fk project create wiki@0.7.3 space library "$W/library" --language English
fk project create research@0.7.3 laboratory lab "$W/lab" --language English
fk project create code-process@0.7.3 development cards "$W/cards" --language English
fk register "$W/library"
fk register "$W/lab"
python3 - "$W/cards" <<'PY'
from pathlib import Path
import sys, yaml
root = Path(sys.argv[1])
path = root / 'instance.yaml'
config = yaml.safe_load(path.read_text())
local = yaml.safe_load(Path('tests/fixtures/spaces/extensions.yaml').read_text())['projects']['cards']
config.update(parent='library', connections=local['connections'])
config.setdefault('occurrences', {}).update(local['occurrences'])
path.write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False))
(root / 'limits.md').write_text('Check only the synthetic data supplied with the assignment. Do not use the network.\n')
PY
fk register "$W/cards"
fk skill children cards discuss
fk skill children cards discuss.architecture
fk skill view cards discuss.architecture.investigate contract
fk skill instructions cards discuss.architecture.investigate.prototype
fk material find cards ISBN --wiki
```

Compare the two lists: `investigate` appears only in the second. The full prototyping instructions include the restriction on network use. A shared search across the empty projects will not find any cards yet. A connection does not grant permission to publish materials on behalf of another project.
