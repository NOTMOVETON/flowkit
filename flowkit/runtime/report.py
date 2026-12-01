"""Render explicitly requested diagnostics from immutable journal evidence."""
from __future__ import annotations

import base64
from collections import defaultdict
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


def _tree(root, nodes) -> str:
    lines = []
    for kind, value, depth, closing in _walk(root, nodes):
        if not closing:
            label = (f'Session {value.id} ({value.project})' if kind == 'session' else
                     f"Call {value['id']}: {value['prepared']['operation']}")
            lines.append('\t' * depth + label)
    return fenced('\n'.join(lines), 'text')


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
            f'Original path: {location} · {_link(location, "Open original")}',
            f'Historical snapshot: {_link(self.export(digest), digest)}',
            _bytes(self.database.captured(digest), language),
        ]

    def source(self, item: dict) -> list[str]:
        parts = [
            f"Address: {item['address']}",
            f"Requested address: {item.get('requested', item['address'])}",
            f"Original path: {item['origin']} · {_link(item['origin'], 'Open original')}",
        ]
        if item.get('snapshot_path'):
            parts.append(f"Snapshot path at call: {item['snapshot_path']}")
        parts.append(f"Historical bytes: {_link(self.export(item['digest']), item['digest'])}")
        return parts


def _fragments(call_id: str, values: list[dict], evidence: Evidence) -> list[str]:
    parts = ['### Delivered instruction fragments']
    for index, value in enumerate(values, 1):
        parts.append(f'<a id="fragment-{call_id}-{index}"></a>\n\n#### Fragment {index}')
        if value.get('text') is not None:
            parts.extend(('<details>\n<summary>Exact fragment</summary>',
                          fenced(value['text'], 'markdown'), '</details>'))
        seen = set()
        for source in _sources(value):
            marker = (source['address'], source['origin'], source['digest'])
            if marker not in seen:
                parts.extend(evidence.source(source))
                seen.add(marker)
        details = {key: value for key, value in value.items() if key != 'text'}
        if details:
            parts.extend(('<details>\n<summary>Assembly sources and selected values</summary>',
                          fenced(dump(details), 'yaml'), '</details>'))
    return parts


def _post_state(resources: dict, evidence: Evidence) -> list[str]:
    parts = ['### Post-state']
    if not resources:
        return [*parts, 'No state or roadmap resources in the recorded scope.']
    for instance, documents in resources.items():
        parts.append(f'#### Instance `{instance}`')
        if not documents:
            parts.append('No declared state or roadmap resources.')
        for name, item in documents.items():
            parts.append(f'**{name}** · `{item.get("id", name)}` · {item.get("type", "resource")}')
            if item.get('digest'):
                parts.extend(evidence.file(item['path'], item['digest'], 'yaml'))
            else:
                if item.get('path'):
                    parts.append(f"Original path: {item['path']}")
                parts.append(fenced(dump(item.get('error', item)), 'yaml'))
    return parts


def _call_details(call: dict, evidence: Evidence) -> list[str]:
    key = call['id']
    prepared = call['prepared']
    event = call['event']
    parts = [
        f"Session: [{call['session']}](#session-{call['session']})",
    ]
    if call['parent_call']:
        parts.append(f"[Parent call {call['parent_call']}](#call-{call['parent_call']})")
    if event and event['replay_of']:
        parts.append(f"[Replay of {event['replay_of']}](#call-{event['replay_of']})")
    parts.extend((
        '### Command', fenced(shlex.join(prepared['argv']), 'sh'),
        f"Working directory: {prepared['cwd']}",
        f"Response format: {prepared['format']}",
        fenced(dump(prepared['argv']), 'yaml'), '### Normalized input',
        fenced(dump(prepared['arguments']), 'yaml'),
    ))
    if prepared['request_id']:
        parts.append(f"Request ID: {prepared['request_id']}")
    for source in prepared['input_files']:
        parts.append(f"#### Input file · {source['role']}")
        parts.extend(evidence.file(source['path'], source['digest']))
    if event is None:
        return [*parts, '### Status', 'Prepared call. No committed command event is recorded.']
    parts.extend(('### Error' if event['error'] else '### Result',
                  fenced(dump(event['error'] or event['result']), 'yaml')))
    if event['fragments']:
        parts.extend(_fragments(key, event['fragments'], evidence))
    parts.extend(_post_state(event['post_state'], evidence))
    parts.append('### Response and delivery')
    if call['exit_code'] is None:
        return [*parts, 'The command event was committed. No final response was recorded.']
    parts.extend((f"Prepared exit code: {call['exit_code']}", f"File projection: {call['projection']}",
                  '<details>\n<summary>Exact stdout</summary>', _bytes(call['stdout']), '</details>',
                  '<details>\n<summary>Exact stderr</summary>', _bytes(call['stderr']), '</details>'))
    if call['delivery'] is None:
        parts.append('No CLI stream-write outcome was recorded.')
    else:
        parts.append(fenced(dump(call['delivery']), 'yaml'))
    return parts


def render(database, session_id: str) -> tuple[str, dict]:
    """The caller holds a history-only transaction with recovery disabled."""
    sessions, calls = journal.history(database, session_id)
    evidence = Evidence(database)
    nodes = _nodes(sessions, calls)
    root = sessions[0]
    parts = ['# FlowKit session report', _tree(root, nodes)]
    for kind, entry, _, closing in _walk(root, nodes):
        if closing:
            parts.append('</details>')
        elif kind == 'session':
            parts.append(f'<a id="session-{entry.id}"></a>')
            parts.append(f'<details open>\n<summary>Session {entry.id}</summary>')
            parts.append(f'Project: {entry.project}')
            parts.append('Initial route: ' + ' → '.join(entry.route))
            if entry.parent:
                parts.append(f'Parent session: [{entry.parent}](#session-{entry.parent})')
            if entry.parent_call:
                parts.append(f'Initiating call: [{entry.parent_call}](#call-{entry.parent_call})')
        else:
            key = entry['id']
            operation = entry['prepared']['operation']
            parts.append(f'<a id="call-{key}"></a>')
            parts.append(f'<details open>\n<summary>Call {key} · {operation}</summary>')
            try:
                parts.extend(_call_details(entry, evidence))
            except FlowError as exc:
                details = {**exc.details, 'call_id': key}
                raise FlowError(exc.code, f'Call {key}: {exc.message}', **details) from exc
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
