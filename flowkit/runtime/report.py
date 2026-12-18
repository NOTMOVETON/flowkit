"""Render explicitly requested diagnostics from immutable journal evidence."""
from __future__ import annotations

import base64
from collections import defaultdict
from html import escape
import os
from pathlib import Path
import re
import shlex
import tempfile
from urllib.parse import quote

from . import journal
from .errors import FlowError
from .yamlio import dump


def fenced(text: str, language: str = '') -> str:
    """An authored source can itself contain Markdown fences of arbitrary length."""
    fence = '`' * max(3, max((len(run) + 1 for run in re.findall(r'`+', text)), default=0))
    return f'{fence}{language}\n{text}' + ('' if text.endswith('\n') else '\n') + fence


def _bytes(raw: bytes, language: str = '') -> str:
    try:
        return fenced(raw.decode('utf-8'), language)
    except UnicodeDecodeError:
        return fenced(base64.b64encode(raw).decode('ascii'), 'base64')


def _link(path: str | Path, title: str) -> str:
    return f'[{title}]({quote(str(path), safe="/")})'


def _nodes(sessions, calls):
    nodes = defaultdict(list)
    positions = {call['id']: index for index, call in enumerate(calls)}
    known_calls = {call['id']: call for call in calls}
    for value in sessions[1:]:
        parent = ('call', value.parent_call) if value.parent_call in known_calls else ('session', value.parent)
        nodes[parent].append(('session', value))
    openings = {value.opening_call for value in sessions}
    for call in calls:
        parent = known_calls.get(call['parent_call'])
        key = ('session', call['session'])
        if parent and parent['session'] == call['session'] and call['id'] not in openings:
            key = ('call', parent['id'])
        nodes[key].append(('call', call))
    for siblings in nodes.values():
        siblings.sort(key=lambda pair: positions[pair[1].opening_call if pair[0] == 'session' else pair[1]['id']])
    return nodes


def _walk(root, nodes):
    stack = [('session', root, 0, False)]
    while stack:
        kind, value, depth, closing = stack.pop()
        yield kind, value, depth, closing
        if not closing:
            key = value.id if kind == 'session' else value['id']
            stack.append((kind, value, depth, True))
            stack.extend((child_kind, child, depth + 1, False)
                         for child_kind, child in reversed(nodes.get((kind, key), ())))


def _short_command(prepared: dict) -> str:
    argv = prepared['argv']
    hidden = {'--workspace', '--session', '--parent-call', '--request-id'}
    if prepared['operation'].startswith('work.'):
        hidden.update({'--description', '--question', '--questions', '--situation', '--note'})
    if prepared['operation'] == 'session.open':
        hidden.add('--parent')
    filtered = ['flowkit']
    tokens = iter(argv[1:])
    for token in tokens:
        if token == '--':
            filtered.extend((token, *tokens))
            break
        flag, equal, _ = token.partition('=')
        if flag in hidden:
            if not equal:
                next(tokens, None)
        else:
            filtered.append(token)
    return shlex.join(filtered).replace('\n', r'\n').replace('\r', r'\r')


def _call_numbers(root, nodes):
    positions = {}
    counts = defaultdict(int)
    ancestors = []
    for kind, value, _, closing in _walk(root, nodes):
        if kind != 'call':
            continue
        if closing:
            ancestors.pop()
            continue
        parent = ancestors[-1] if ancestors else ''
        counts[parent] += 1
        number = '.'.join(filter(None, (parent, str(counts[parent]))))
        positions[value['id']] = number
        ancestors.append(number)
    return positions


def _tree(root, nodes, numbers) -> str:
    lines = []
    pending = [('session', root, '', '', '')]
    while pending:
        kind, value, prefix, branch, continuation = pending.pop()
        if kind == 'session':
            label = f'Сессия {value.id} ({value.project})'
            border = '━' * (len(label) + 2)
            lines.extend((prefix + branch + '┏' + border + '┓',
                          prefix + continuation + f'┃ {label} ┃',
                          prefix + continuation + '┗' + border + '┛'))
            child_prefix = prefix + continuation
            key = value.id
        else:
            key = value['id']
            lines.append(f"{prefix}{branch}{numbers[key]}  {_short_command(value['prepared'])}")
            child_prefix = prefix + continuation
        children = nodes.get((kind, key), ())
        for index in range(len(children) - 1, -1, -1):
            child_kind, child = children[index]
            last = index == len(children) - 1
            pending.append((child_kind, child, child_prefix, '└── ' if last else '├── ', '    ' if last else '│   '))
    return fenced('\n'.join(lines), 'text')


def _index(sessions, calls, numbers) -> list[str]:
    grouped = defaultdict(list)
    for call in calls:
        number = numbers[call['id']]
        grouped[call['session']].append(f'[{number}](#call-{number})')
    return ['## Указатель ответов', *(
        f"- {value.project} · " + ' → '.join(grouped[value.id])
        for value in sessions if grouped[value.id]
    )]


def _sources(value):
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            if {'origin', 'address', 'digest'} <= item.keys() and isinstance(item['origin'], str):
                yield item
            stack.extend(reversed(list(item.values())))
        elif isinstance(item, list):
            stack.extend(reversed(item))


class Evidence:
    def __init__(self, database):
        self.database = database
        self.exports: dict[str, Path] = {}

    def export(self, digest: str) -> Path:
        if digest not in self.exports:
            self.exports[digest] = self.database.export_snapshot(digest)
        return self.exports[digest]

    def file(self, location: str, digest: str, language: str = '') -> list[str]:
        return [
            f'Исходный путь · {location} · {_link(location, "Открыть исходник")}',
            f'Историческая копия · {_link(self.export(digest), digest)}',
            _bytes(self.database.captured(digest), language),
        ]

    def source(self, items: list[dict]) -> list[str]:
        first = items[0]
        parts = [f"Исходный путь · {first['origin']} · {_link(first['origin'], 'Открыть исходник')}"]
        if first.get('snapshot_path'):
            parts.append(f"Путь установленной копии на момент вызова · {first['snapshot_path']}")
        parts.append(f"Историческая копия · {_link(self.export(first['digest']), first['digest'])}")
        selectors = []
        for item in items:
            address = item['address']
            requested = item.get('requested', address)
            selectors.append(f'- `{address}`' + (f' ← `{requested}`' if requested != address else ''))
        return [*parts, '\n'.join(selectors)]


def _source_files(sources, evidence: Evidence) -> list[str]:
    files = defaultdict(list)
    for item in sources:
        files[item['origin'], item['digest']].append(item)
    return [part for items in files.values() for part in evidence.source(items)]


def _unique_sources(value):
    seen = set()
    for source in _sources(value):
        key = source['address'], source['origin'], source['digest']
        if key not in seen:
            seen.add(key)
            yield source


def _annotated_instruction(event: dict) -> list[str]:
    text = event.get('text')
    if not isinstance(text, str) or not text:
        return []
    parts = []
    offset = 0
    for fragment in event['fragments']:
        start, end = fragment.get('start'), fragment.get('end')
        body = fragment.get('text')
        if not isinstance(start, int) or not isinstance(end, int) or not isinstance(body, str):
            continue
        if not (offset <= start <= end <= len(text)) or text[start:end] != body:
            continue
        source = fragment.get('source') or fragment.get('origin') or {}
        addresses = [source['address']] if 'address' in source else []
        addresses.extend(item['address'] for item in _unique_sources(fragment.get('dependencies', [])))
        parts.append(text[offset:start])
        if addresses:
            label = 'Шаблон и данные' if 'template_text' in fragment else 'Источник'
            parts.append('<!-- ' + label + ' · ' + ' · '.join(dict.fromkeys(addresses)) + ' -->\n')
        parts.append(body)
        offset = end
    if not parts:
        return []
    parts.append(text[offset:])
    return ['<details>\n<summary>Полная инструкция с комментариями об источниках</summary>',
            fenced(''.join(parts), 'markdown'), '</details>']


def _fragments(values: list[dict], evidence: Evidence) -> list[str]:
    parts = ['### Порядок сборки', 'Фрагменты приведены в порядке выдачи. Источники указаны рядом с каждым фрагментом.']
    for index, value in enumerate(values, 1):
        parts.append(f'<details>\n<summary>Фрагмент {index}</summary>')
        if value.get('text') is not None:
            parts.append(fenced(value['text'], 'markdown'))
        elif 'value' in value or 'values' in value:
            parts.append(fenced(dump(value.get('value', value.get('values'))), 'yaml'))
        source = value.get('source') or value.get('origin')
        if isinstance(source, dict):
            parts.append('**Шаблон**' if 'template_text' in value else '**Источник фрагмента**')
            parts.extend(evidence.source([source]))
        for title, field in [('**Объявления сборки**', 'chain'),
                             ('**Выбранные поля источников**', 'dependencies'),
                             ('**Зафиксированные источники**', 'sources')]:
            sources = list(_unique_sources(value.get(field, [])))
            if sources:
                parts.append(title)
                parts.extend(_source_files(sources, evidence))
        if 'data' in value:
            parts.extend(('<details>\n<summary>Значения шаблона</summary>', fenced(dump(value['data']), 'yaml'),
                          '</details>'))
        parts.append('</details>')
    return parts


def _definitions(event: dict, evidence: Evidence) -> list[str]:
    delivered = {source['address'] for source in _sources(event.get('fragments', []))}
    definitions = [source for source in _unique_sources(event.get('definitions', []))
                   if source['address'] not in delivered]
    if not definitions:
        return []
    parts = ['<details>\n<summary>Объявления проекта, маршрут и прочитанные ресурсы</summary>']
    parts.extend(_source_files(definitions, evidence))
    return [*parts, '</details>']


def _post_state(resources: dict, evidence: Evidence) -> list[str]:
    parts = ['<details>\n<summary>Состояние после команды</summary>']
    if not resources:
        return [*parts, 'В записанной области нет ресурсов состояния или дорожной карты.', '</details>']
    for instance, documents in resources.items():
        parts.append(f'#### Экземпляр `{instance}`')
        if not documents:
            parts.append('Ресурсы состояния или дорожной карты не объявлены.')
        for name, item in documents.items():
            parts.append(f'**{name}** · `{item.get("id", name)}` · {item.get("type", "resource")}')
            if item.get('digest'):
                parts.extend(evidence.file(item['path'], item['digest'], 'yaml'))
            else:
                if item.get('path'):
                    parts.append(f"Исходный путь · {item['path']}")
                parts.append(fenced(dump(item.get('error', item)), 'yaml'))
    return [*parts, '</details>']


def _call_details(call: dict, evidence: Evidence, numbers: dict[str, str]) -> list[str]:
    prepared = call['prepared']
    event = call['event']
    parts = [f"Рабочий каталог · `{prepared['cwd']}`", f"Формат ответа · {prepared['format']}"]
    if call['parent_call'] in numbers:
        number = numbers[call['parent_call']]
        parts.append(f'[Родительская команда {number}](#call-{number})')
    if event and event['replay_of'] in numbers:
        number = numbers[event['replay_of']]
        parts.append(f'[Повтор команды {number}](#call-{number})')
    for source in prepared['input_files']:
        parts.append(f"<details>\n<summary>Входной файл · {escape(source['role'])}</summary>")
        parts.extend(evidence.file(source['path'], source['digest']))
        parts.append('</details>')
    if event is None:
        parts.append('Команда подготовлена. Итог и состояние после команды ещё не зафиксированы.')
    else:
        parts.extend(_definitions(event, evidence))
        if event['fragments']:
            parts.extend(_annotated_instruction(event))
            parts.extend(_fragments(event['fragments'], evidence))
    parts.append('### Ответ и доставка')
    if call['exit_code'] is None:
        parts.append('Итоговый ответ не записан.')
    else:
        language = 'yaml' if prepared['format'] == 'yaml' else 'markdown'
        parts.extend((f"Код завершения · {call['exit_code']}", f"Запись файлов · {call['projection']}",
                      '<details>\n<summary>Дословный stdout</summary>', _bytes(call['stdout'], language), '</details>',
                      '<details>\n<summary>Дословный stderr</summary>', _bytes(call['stderr']), '</details>'))
    if call['delivery'] is not None:
        parts.append(fenced(dump(call['delivery']), 'yaml'))
    elif call['exit_code'] is not None:
        parts.append('Результат записи в поток CLI не зафиксирован.')
    if event is not None:
        parts.extend(_post_state(event['post_state'], evidence))
    parts.extend(('<details>\n<summary>Полная команда и нормализованный вход</summary>',
                  fenced(shlex.join(prepared['argv']), 'sh'), fenced(dump(prepared['arguments']), 'yaml')))
    if prepared['request_id']:
        parts.append(f"ID запроса · {prepared['request_id']}")
    if event is not None:
        parts.extend(('Зафиксированная ошибка' if event['error'] else 'Зафиксированный результат',
                      fenced(dump(event['error'] or event['result']), 'yaml')))
    return [*parts, '</details>']


def summary(database, session_id: str) -> tuple[str, dict]:
    """Export only CLI-controlled fields. Never render or redact a full report."""
    from flowkit import __version__
    from .operations import BY_NAME

    sessions, calls = journal.history(database, session_id)
    nodes = _nodes(sessions, calls)
    numbers = _call_numbers(sessions[0], nodes)
    sessions_by_id = {entry.id: index for index, entry in enumerate(sessions, 1)}
    lines = [f'# FlowKit {__version__} · сводка диагностики', '',
             '| Сессия | Вызов | Операция | Итог | Код |', '|---|---|---|---|---|']
    for kind, call, _, closing in _walk(sessions[0], nodes):
        if closing or kind != 'call':
            continue
        operation = call['prepared']['operation']
        if operation not in BY_NAME:
            operation = 'unknown'
        error = (call['envelope'] or {}).get('error') or (call['event'] or {}).get('error') or {}
        code = error.get('code', '')
        if not re.fullmatch(r'[a-z][a-z0-9_]{0,80}', code):
            code = '—'
        if call['exit_code'] is None:
            status = 'committed' if call['event'] is not None else 'prepared'
        elif call['projection'] == 'pending':
            status = 'publication_pending'
        elif (call['delivery'] or {}).get('status') == 'write_error':
            status = 'write_error'
        else:
            status = 'error' if call['exit_code'] else 'ok'
        lines.append(f"| {sessions_by_id[call['session']]} | {numbers[call['id']]} | `{operation}` | {status} | {code} |")
    return '\n'.join(lines) + '\n', {'sessions': len(sessions), 'calls': len(calls)}


def render(database, session_id: str) -> tuple[str, dict]:
    """The caller holds a history-only transaction with recovery disabled."""
    sessions, calls = journal.history(database, session_id)
    evidence = Evidence(database)
    nodes = _nodes(sessions, calls)
    root = sessions[0]
    numbers = _call_numbers(root, nodes)
    parts = ['# Отчёт о сессии FlowKit', _tree(root, nodes, numbers), *_index(sessions, calls, numbers)]
    for kind, entry, _, closing in _walk(root, nodes):
        if closing:
            parts.append('</details>')
        elif kind == 'session':
            parts.append(f'<details open>\n<summary>Сессия {entry.id} ({escape(entry.project)})</summary>')
            parts.append('Исходный маршрут · ' + ' → '.join(entry.route))
            if entry.parent_call in numbers:
                number = numbers[entry.parent_call]
                parts.append(f'[Инициирующая команда {number}](#call-{number})')
        else:
            key = entry['id']
            number = numbers[key]
            parts.append(f'<a id="call-{number}"></a>')
            parts.append(f'<details>\n<summary>{number} · {escape(_short_command(entry["prepared"]))}</summary>')
            try:
                parts.extend(_call_details(entry, evidence, numbers))
            except FlowError as exc:
                details = {**exc.details, 'call_id': key}
                raise FlowError(exc.code, f'Command {number}: {exc.message}', **details) from exc
    return '\n\n'.join(parts) + '\n', {'sessions': len(sessions), 'calls': len(calls)}


def check_output(database, output: Path) -> None:
    """A diagnostic export must not write over any registered runtime resource."""
    from .protected import overlaps, protected_paths
    from .registry import Registry
    from .state import Snapshot

    resolved = output.resolve()
    snapshot = Snapshot(Registry(database))
    if any(overlaps(resolved, path) for path in protected_paths(snapshot, [resolved])):
        raise FlowError('output_write_failed', 'Report output would overwrite a protected workspace resource',
                        path=str(output))


def write(output: Path, document: str) -> None:
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(document.encode('utf-8'))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, output)
    except OSError as exc:
        raise FlowError('output_write_failed', f'Cannot write the diagnostic report to {output}: {exc.strerror or exc}',
                        path=str(output)) from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
