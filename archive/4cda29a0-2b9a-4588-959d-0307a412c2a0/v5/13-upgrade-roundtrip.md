---
id: 4cda29a0-2b9a-4588-959d-0307a412c2a0
version: 5
type: code-process.scenario@0.7.4
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: b54eec44-6c40-5163-8d58-24014a75b154
    version: 5
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: af90c30b-1f46-42c6-94c2-623fb0f5d9f3
    version: 3
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 60f5351f-8e10-4ff5-9a6a-b038d2c8e820
    version: 1
---

# Что сохраняется при обновлении CLI, пакета и обратном переходе?

**Запрос.** «Проверь новый FlowKit для разработки кодового пакета. Затем в общей wiki обнови два выбранных проекта, оставь карточки на старой версии и покажи, можно ли вернуть прежний выбор вместе с доступом к отчёту».

Обе части выполнены на изолированных копиях. Первая использовала CLI `0.2.0` и `0.2.1` из отдельных wheel. Вторая использовала CLI `0.2.1`, `code-process@0.2.0` из локального `flowkit-code` и временный кандидат `code-process@0.2.1`. Это кандидат проверки, подготовленный из коммита `09b008bb826779b2b4e71a53027b68574dc9181f`, digest `c814fd03f11f12db407fa25d95989a514c57365f707e3b3242df39bc830bac0c`. Подготовка пакета требует локального checkout [flowkit-code](../../../../../flowkit-code/README.md).

## Смена CLI сохраняет незавершённое назначение

Бинарники `OLD` и `NEW` установлены offline каждый в свою временную среду `uv tool` и запускались из каталога вне checkout. `NEW` в проверке — `flowkit-0.2.1-py3-none-any.whl`, SHA-256 `2facfbb0fe209b73d8d1f5b8cc2246ba520cc4e10e886eb5c0546255a03a65ab`. Точный bootstrap двух бинарников, создание исходного workspace для `code-authoring` и сравнение байтов воспроизводит [драйвер прогона](../../../../tests/runtime_rollout.py). Он принимает четыре пути в порядке `OLD_WHEEL NEW_WHEEL PREVIOUS_CODE_EXTENSION NEXT_CODE_EXTENSION`. Для точных сборок CLI использованы коммиты FlowKit `66430d73` и `73aee5fb`. Основные команды из выполненной ветки:

```bash
"$OLD" --version
"$NEW" --version
"$OLD" --workspace "$AUTHORING" work show code-authoring active-before-cli-replacement
"$NEW" --workspace "$AUTHORING" --format yaml workspace inspect
"$NEW" --workspace "$AUTHORING" --format yaml workspace adopt --expected-schema "$SCHEMA"
"$NEW" --workspace "$AUTHORING" workspace inspect
"$NEW" --workspace "$AUTHORING" work show code-authoring active-before-cli-replacement
"$NEW" --workspace "$AUTHORING" work begin code-authoring active-before-cli-replacement --revision 2
```

До смены `code-authoring` содержал работу `active-before-cli-replacement`, статус `open`, ревизию 2, сохранённый план `talk` и точный исторический материал. Новый CLI определил `legacy`, пустые `pending_paths` и выдал `schema_digest`, который подставлен как `$SCHEMA`. Попытка записи до `adopt` вернула `workspace_adoption_required`; заведомо неверный fingerprint дал `stale_workspace_schema` с прежними байтами БД. Корректное принятие вернуло SQLite-резервную копию `before-adopt-8892a0ed25c642208f72078d639fb751.sqlite3` и SHA-256 `6e2bc24b50f47c1841a599727f7107585e0577fd5f747188fa9a9bd0f042d712`. Проверка сравнила выданный digest с байтами и получила `integrity_check = ok`. Новый CLI после этого прочитал ту же работу, план, материал и историческую сессию. Продолжение через `work begin` вернуло `exploring`, ревизию 3. Старый CLI открыл отдельный workspace из резервной копии и прочитал исходную работу на ревизии 2. Независимый workspace сохранил формат `legacy`.

Для неизвестной будущей схемы `workspace inspect` вернул `future`, а `workspace sync` — `unsupported_workspace_format`. Проверка оставила прежний CLI выбранным и сохранила исходные байты. На копии `flowkit-dev` с незавершённой поставкой предпросмотр предметного пакета выдал блокировку `work_binding_changed` и указал работу. При этом вариант смены только явно выбранного нативного `core` давал отдельный план и сохранял `code-process@0.2.0` и текущий слот.

## Два листа wiki обновлены и возвращены по receipt

Начальное состояние и восстановление архива соответствуют [сценарию wiki](05-wiki-projects.md) и [README локальной wiki](../../../../../flowkit-wiki/README.md). Работайте из чистой копии корня wiki с современным CLI. `CODE_NEW` указывает на каталог `extension` кандидата. Для воспроизведения точного кандидата разверните указанный коммит репозитория `flowkit-code` через `git archive` в отдельную папку. В YAML-файлах внутри `extension` меняются точные адреса `core@0.2.0`, `core.*@0.2.0`, `code-process@0.2.0`, `code-process.*@0.2.0` на соответствующий `@0.2.1`, а в `extension/extension.yaml` — первое поле `version: 0.2.0` на `0.2.1`. Источники и все прочие байты берутся из того же снимка.

```bash
# Из checkout FlowKit, рядом с локальным checkout flowkit-code.
CANDIDATE=$(mktemp -d)
git -C ../flowkit-code archive 09b008bb826779b2b4e71a53027b68574dc9181f | tar xf - -C "$CANDIDATE"
CODE_NEW="$CANDIDATE/extension"
python - "$CODE_NEW" <<'PYCODE'
import re
import sys
from pathlib import Path
extension = Path(sys.argv[1])
for path in extension.rglob('*.yaml'):
    data = path.read_bytes()
    updated = re.sub(rb'((?:core|code-process)(?:\.[\w.-]+)?@)0\.2\.0\b', rb'\g<1>0.2.1', data)
    if path == extension / 'extension.yaml':
        updated = updated.replace(b'version: 0.2.0 ', b'version: 0.2.1 ', 1)
    if updated != data:
        path.write_bytes(updated)
PYCODE
```

```bash
flowkit install "$CODE_NEW"
flowkit upgrade preview --from code-process@0.2.0 --to code-process@0.2.1 \
  --instance demo-reading-index --instance demo-release-notes
```

Установка добавила доступный снимок. Первый preview выдал `upgrade_candidate_required` для `demo-reading-index`: его текущие зависимости записаны блоком на нулевом отступе. Проверенный явный кандидат `READER_CANDIDATE` создан из текущего `projects/demo-reading-index/instance.yaml`. У него `extension: code-process@0.2.1`, точные кодовые адреса в `include`, `schema`, `templates/work-summary.md` обновлены. Сохранены точные типы и шаблоны публикации. В `dependencies` после `research@0.2.0` добавлен `code-process@0.2.0` для закреплённых исторических ссылок.

```bash
flowkit --format yaml upgrade preview --from code-process@0.2.0 --to code-process@0.2.1 \
  --instance demo-reading-index --instance demo-release-notes \
  --candidate "demo-reading-index=$READER_CANDIDATE" >preview.yaml
PLAN=$(sed -n 's/^  plan_digest: //p' preview.yaml)
flowkit --format yaml upgrade apply --from code-process@0.2.0 --to code-process@0.2.1 \
  --instance demo-reading-index --instance demo-release-notes \
  --candidate "demo-reading-index=$READER_CANDIDATE" --expected-plan "$PLAN" >receipt.yaml
RECEIPT=$(sed -n 's/^  receipt_id: //p' receipt.yaml)
flowkit instances
flowkit session open demo-reading-index --context
flowkit session open demo-release-notes --context
flowkit skill brief demo-reading-index initialize
flowkit skill brief demo-release-notes initialize
flowkit skill brief demo-reading-index discuss.investigate
flowkit work show research-library check-author-case
flowkit read demo-reading-index dd9d196e-e6d2-4bfe-a539-89d132fc1057@1
flowkit graph demo-reading-index dd9d196e-e6d2-4bfe-a539-89d132fc1057@1 --direction outgoing
```

В фактическом `preview` получены `applicable: true` и `plan_digest: e1caf083e4dcb46fbc6a8c766dc71bcfcf0e2a94905b19fb3ce6282f68afcf29`. После `apply` receipt `a827c6ff35b44fef89c2a12d5e5aa7e9` закрепил два целевых листа на `code-process@0.2.1`. `demo-study-cards` сохранил `0.2.0` и побайтно прежние локальные файлы. Указатель получил тот же путь к исследованию, `research-library` вернул `reported`, точный отчёт и связь с наблюдением остались читаемы.

```bash
flowkit --format yaml upgrade preview --rollback "$RECEIPT" >reverse-preview.yaml
REVERSE=$(sed -n 's/^  plan_digest: //p' reverse-preview.yaml)
flowkit upgrade apply --rollback "$RECEIPT" --expected-plan "$REVERSE"
flowkit instances
flowkit read demo-reading-index dd9d196e-e6d2-4bfe-a539-89d132fc1057@1
```

Обратный план вернул digest `d7a9149f30f1bcc56766f4505269ade7e5ce30db069592be63c37cb6a65ed750`. Второй receipt `7bce992e2d6046ccb6c5a26688fc36a9` сослался на исходный через `rollback_of`. Три дерева проектов после отката совпали с исходными побайтно, все три листа снова выбрали `code-process@0.2.0`. Исторические версии обоих пакетов доступны через установленный реестр. [Сценарий приёмки обновлений](09-project-upgrades.md) · [Контракт обновления пакетов](../../contracts/technical/19-workspace-upgrade.md) · [Контракт совместимости CLI](../../contracts/technical/20-workspace-compatibility.md).

## Проверка после упрощения экземпляров

На копии упрощённой вики `3d4580b` повтор пройден теми же командами. Автоматический предпросмотр снова запросил явный манифест указателя. Применение создало receipt `4236199677d14209b7cdcf56049ab2f8`, обратный переход — `5675ca92f5604bd887cc03dad40e85fc`. Манифесты трёх проектов после отката побайтно совпали с исходными. [Предпросмотр](../../../../../flowkit-scenario-results/wiki/upgrade-preview.yaml) · [применение](../../../../../flowkit-scenario-results/wiki/upgrade-apply.yaml) · [откат](../../../../../flowkit-scenario-results/wiki/rollback-apply.yaml)
