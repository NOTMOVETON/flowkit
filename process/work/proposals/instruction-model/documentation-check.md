# Проверка документации перед реализацией

1 декабря 2026 года проверен корпус в коммите `da8a56f4b0f88981bb75e693ae0fb7f79441718a`. SHA-256 файла `process/map.yaml` в проверенном срезе — `9e5c1943b3ecd655eb0362820014aaa26ec556efe8fe4a479a0ddb5d11c32969`. В область проверки вошли системный канон, концепты, контракты, архитектура, исследования, перспективные расширения, пакеты, восемь целевых сценариев, технический справочник, README и статус реализации.

| Проверка | Наблюдаемый результат |
|---|---|
| Карта, текущие файлы, архив и чтение в `flowkit-dev` | В корпусе 91 документ. Для 89 опубликованных заметок совпали ID, версия, тип и байты всех трёх представлений. README и ранний набросок «Расширение» учтены как обычные файлы. |
| Точные связи | Проверены 203 связи с 53 точными редакциями целей. Все 79 связей `part_of` ведут к текущим версиям родителей, циклов в этой иерархии нет. |
| Публичный `flowkit graph` | Входящие `part_of` сверены для корней концептов, семантических и технических контрактов, архитектуры, исследований, расширений, пакетов и сценариев. Все ожидаемые рёбра с точными версиями присутствуют. Старый CLI может также показывать архивные редакции. |
| Ссылки и схемы | Разрешаются 332 локальные Markdown-ссылки. Все 13 диаграмм разбирает Mermaid 12.4.0. |
| Размер содержательных заметок | 958–7775 токенов `o200k_base`. Семь заметок имеют 958–998 токенов. Индексы и служебный статус посчитаны отдельно. |

Финальная проверка охватила 24 изменённые заметки после обновления навигации и служебных записей. Для всех 24 совпали данные карты и байты текущего файла, архива и ответа `flowkit read`. Проверены 111 локальных ссылок. Входящий граф технического индекса v2 содержит все 16 актуальных рёбер `part_of`, включая карту v4 и определения онтологии v2 под графом материалов v3. Исходный сценарий v17 доступен в архиве по ссылке из задания v13. [Технический индекс](../../../knowledge/contracts/technical/00-index.md) · [Задание](task.md)

Проверка подтверждает целостность опубликованного корпуса. Целевой движок и целевые пакеты ещё предстоит реализовать и испытать по [сценариям приёмки](../../../knowledge/scenarios/runtime/index.md). Отдельная [проверка прежней реализации](baseline-tests.md) служит исходным измерением покрытия.

## Воспроизведение чтения и графа

Команды рассчитаны на корень репозитория с зарегистрированным `flowkit-dev` и установленными Python-зависимостями FlowKit. Они берут исходные байты из проверенного коммита, читают те же редакции публичной командой прежнего CLI и сверяют архив. Реализация CLI извлекается из `64a4c0c` во временный каталог.

```bash
FLOWKIT_AUDIT_SNAPSHOT=da8a56f4b0f88981bb75e693ae0fb7f79441718a .venv/bin/python - <<'PY'
import hashlib
import io
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import yaml

root = Path.cwd()
snapshot = os.environ['FLOWKIT_AUDIT_SNAPSHOT']
prefixes = tuple('process/knowledge/' + p + '/' for p in (
    'system', 'concepts', 'contracts', 'architecture', 'research', 'extensions', 'packages', 'scenarios/runtime',
)) + ('docs/reference/',)

def git(*args):
    return subprocess.check_output(['git', *args], cwd=root)

def committed(path):
    return git('show', f'{snapshot}:{path}')

map_bytes = committed('process/map.yaml')
assert hashlib.sha256(map_bytes).hexdigest() == '9e5c1943b3ecd655eb0362820014aaa26ec556efe8fe4a479a0ddb5d11c32969'
indexed = {e['path']: e['note'] for e in yaml.safe_load(map_bytes)['files'] if 'note' in e}
selected = {p: n for p, n in indexed.items() if p.startswith(prefixes) or p == 'docs/implementation-status.md'}
assert len(selected) == 89
with tempfile.TemporaryDirectory(prefix='flowkit-doc-publisher-') as publisher:
    with tarfile.open(fileobj=io.BytesIO(git('archive', '64a4c0c', 'flowkit')), mode='r:') as archive:
        archive.extractall(publisher, filter='data')
    app = [sys.executable, '-m', 'flowkit', '--workspace', str(root), '--format', 'yaml']
    for path, meta in selected.items():
        ref = f"{meta['id']}@{meta['version']}"
        output = subprocess.check_output([*app, 'read', 'flowkit-dev', ref], cwd=publisher)
        result = yaml.safe_load(output)['result']
        archived = f"archive/{meta['id']}/v{meta['version']}/{Path(path).name}"
        assert result['markdown'].encode() == committed(path) == committed(archived), path
        assert result['digest'] == hashlib.sha256(committed(path)).hexdigest(), path
    subprocess.run([*app, 'graph', 'flowkit-dev', 'b594c9fd-02ac-577d-beae-1cd938a066a2@1',
                    '--direction', 'incoming', '--relation', 'core.part_of@0.1.5'], cwd=publisher, check=True)
print(f'Сверено {len(selected)} опубликованных заметок')
PY
```

Для остальных графов используют корневые `ID@VERSION` из карты проверенного коммита. Исходящие `part_of` из шапок дочерних заметок сопоставляют с рёбрами графа по обеим точным версиям. Для статической проверки в этом же срезе относительные ссылки разрешают от файла-владельца, каждый блок `mermaid` проверяют через `mermaid.parse`, а токены Markdown-тела считают кодировкой `o200k_base`.
