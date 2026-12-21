# Как дать исследование только архитектору

В этом примере владелец `cards` подключает `lab` к конкретному шагу, не меняя ни один пакет. `library` объединяет знания своих потомков, но не лаборатории. Сама связь `research` не добавляет навык. Место применения задаёт `occurrences`, местные ограничения исполнителя и его помощников — `shared`. Контракт предоставляет лаборатория.

Запустите из корня репозитория в Bash с FlowKit 0.8.0 и PyYAML. Для краткости возьмём объявление из [проверочного набора](../../tests/fixtures/spaces/extensions.yaml).

```bash
W=$(mktemp -d)
fk() { flowkit --workspace "$W" "$@"; }
flowkit init "$W"
for package in wiki research code-process; do fk install "extensions/$package"; done
fk project create wiki@0.7.0 space library "$W/library" --language русский
fk project create research@0.7.0 laboratory lab "$W/lab" --language русский
fk project create code-process@0.7.0 development cards "$W/cards" --language русский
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
(root / 'limits.md').write_text('Проверяйте только синтетические данные поручения. Сеть не использовать.\n')
PY
fk register "$W/cards"
fk skill children cards discuss
fk skill children cards discuss.architecture
fk skill view cards discuss.architecture.investigate contract
fk skill instructions cards discuss.architecture.investigate.prototype
fk material find cards ISBN --wiki
```

Сравните два списка: `investigate` есть только во втором. В полном поручении прототипирования виден запрет сети. Общий поиск по пустым проектам пока не найдёт карточек. Наличие связи не даёт разрешения публиковать материалы от имени другого проекта.
