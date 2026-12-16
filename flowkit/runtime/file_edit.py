"""Session-scoped edits for plain Markdown. Only the index and archive are projected."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from .database import digest
from .errors import FlowError
from .materials import (
    _location, _markdown, _replace_row, _role, _store_revision, _target_path, _title,
    _validate_header, material_map,
)
from .navigation import difference, saved_note
from .paths import local_path, read_file, utf8
from .registry import mapping
from .yamlio import dump


def _index(snapshot, instance, path):
    map_path, index, rows, _ = material_map(snapshot, instance, check_files=False)
    if index['format_version'] != 2:
        raise FlowError('invalid_material_map', 'Plain Markdown requires map format 2; use place for format 1',
                        instance=instance)
    if path in rows and 'note' not in rows[path]:
        raise FlowError('placement_not_allowed', 'An ordinary map entry is not a note', path=path)
    return map_path, index, rows.get(path)


def _destination(snapshot, instance, path, role, kind):
    directory, _ = _role(snapshot, instance, role, kind)
    _target_path(snapshot, instance, directory, path)
    if not path.endswith('.md'):
        raise FlowError('placement_not_allowed', 'Expected a Markdown file', path=path)


def _choose(snapshot, instance, path, role, kind):
    options = []
    for key, rule in snapshot.config(instance).get('roles', {}).items():
        if role is not None and key != role:
            continue
        for candidate in rule.get('types', {}):
            if kind is not None and candidate != kind:
                continue
            if local_path(rule['directory']) in local_path(path).parents:
                options.append((key, candidate))
    if len(options) != 1:
        raise FlowError('placement_not_allowed', 'Choose one allowed placement with --role and --type',
                        path=path, options=[{'role': role, 'type': kind} for role, kind in options])
    return options[0]


def open_file(snapshot, instance, path, *, role=None, type=None):
    _, index, entry = _index(snapshot, instance, path)
    if entry is None:
        role, type = _choose(snapshot, instance, path, role, type)
        saved = None
    else:
        if role not in (None, entry['role']) or type not in (None, entry['note']['type']):
            raise FlowError('placement_not_allowed', 'Opening a note cannot change its role or type', path=path)
        role, type = entry['role'], entry['note']['type']
        saved, _, _ = saved_note(snapshot, instance, entry)
    _destination(snapshot, instance, path, role, type)
    result = {'instance': instance, 'path': path, 'role': role, 'type': type, 'map_revision': index['revision'],
              'config_digest': snapshot.registry.instance(instance)['config_digest']}
    if entry:
        result.update(entry['note'], digest=entry['digest'], metadata=entry['metadata'])
    raw = snapshot.read_optional(instance, path)
    if raw is None and entry:
        raise FlowError('material_missing', 'Working file is missing; do not infer deletion', path=path)
    if raw != saved:
        result.update(external_digest=digest(raw), diff=difference(path, result.get('version', 0), saved or b'', raw))
    return result


def _last_edit(snapshot, session, instance, path):
    # Ignore unsuccessful calls and replays: neither is a fresh observation of the working copy.
    row = snapshot.registry.db.execute('''
        SELECT c.call_id, c.data FROM journal_committed c JOIN journal_prepared p ON p.id=c.call_id
        WHERE c.session=? AND json_extract(p.data, '$.operation') IN ('material.open','material.save')
          AND json_extract(c.data, '$.error') IS NULL AND json_extract(c.data, '$.replay_of') IS NULL
          AND json_extract(c.data, '$.result.instance')=? AND json_extract(c.data, '$.result.path')=?
        ORDER BY c.sequence DESC LIMIT 1''', (session, instance, path)).fetchone()
    if row is None:
        raise FlowError('material_not_open', 'Run material open before editing this file', path=path)
    return row['call_id'], json.loads(row['data'])['result']


def capture_candidate(snapshot, request):
    """Keep the submitted bytes in the prepared call, even if a concurrent save wins."""
    instance, path = request.arguments['instance'], request.arguments['path']
    request.edit_basis, base = _last_edit(snapshot, request.session, instance, path)
    _destination(snapshot, instance, path, base['role'], base['type'])
    root = snapshot.registry.instance(instance)['root']
    raw = read_file(root, path)
    request.capture('candidate', Path(root) / path, raw)


def save_file(snapshot, instance, path, *, session, candidate, edit_basis, metadata=None, accept_external=False):
    latest, base = _last_edit(snapshot, session, instance, path)
    if edit_basis != latest:
        raise FlowError('stale_revision', 'Another open or save changed the session basis', path=path)
    map_path, index, old = _index(snapshot, instance, path)
    role, kind = base['role'], base['type']
    _destination(snapshot, instance, path, role, kind)
    if (snapshot.registry.instance(instance)['config_digest'] != base['config_digest']
            or (old is None) != ('id' not in base)
            or old and (old['role'] != role or old['digest'] != base['digest']
                        or any(base[key] != value for key, value in old['note'].items()))):
        raise FlowError('stale_revision', 'Placement or saved basis changed; compare before reopening', path=path)
    if old:
        saved_note(snapshot, instance, old)
    content_digest = digest(candidate)
    if ('external_digest' in base) != accept_external or (accept_external and base['external_digest'] != content_digest):
        raise FlowError('source_changed', 'Show the external difference and ask before accepting that exact file',
                        path=path, command='material open')
    body = utf8(candidate, path)
    if not body.strip():
        raise FlowError('invalid_material', 'Material body must not be empty', path=path)
    changes = {} if metadata is None else mapping(metadata, 'metadata')
    if 'human_accepted' in changes and not isinstance(changes['human_accepted'], bool):
        raise FlowError('invalid_material', 'human_accepted must be a Boolean')
    if changes.keys() - {'relations', 'attributes', 'human_accepted'}:
        raise FlowError('invalid_material', 'Only relations, attributes and human_accepted may be specified')
    previous = old['metadata'] if old else {'relations': []}
    fields = {**previous, **changes}
    unchanged = old is not None and content_digest == old['digest'] and fields == previous
    if not unchanged and 'human_accepted' not in changes:
        fields.pop('human_accepted', None)
    note = {'id': base['id'] if old else str(uuid4()), 'type': kind,
            'version': base.get('version', 0) + (0 if unchanged else 1)}
    header = {**note, **fields}
    _validate_header(snapshot, instance, header)
    if read_file(snapshot.registry.instance(instance)['root'], path) != candidate:
        raise FlowError('source_changed', 'Working file changed during save; the candidate was not published', path=path)
    if not unchanged:
        if index['revision'] >= 2**63 - 1 or note['version'] >= 2**63:
            raise FlowError('invalid_revision', 'Cannot increment the map or note revision', path=path)
        entry = {'path': path, 'role': role, 'note': note, 'digest': content_digest, 'metadata': fields}
        index = _replace_row(index, old, entry)
        _store_revision(snapshot, instance, header, _markdown(header, body), path, _title(body, path),
                        {'operation': 'material.save', 'external': accept_external})
        _location(snapshot, instance, note, path, role, 'save')
        snapshot.save_bytes(instance, map_path, dump(index).encode())
    incoming = [row['path'] for row in index['files'] if any(
        link['target']['kind'] == 'note' and link['target']['id'] == note['id']
        for link in row['metadata']['relations'])]
    return {**note, 'instance': instance, 'path': path, 'role': role, 'digest': content_digest,
            'referenced_by': sorted(incoming),
            'config_digest': base['config_digest'], 'map_revision': index['revision'],
            'status': 'unchanged' if unchanged else 'saved'}


def markdown(result):
    ref = f"`{result['id']}@{result['version']}`" if 'id' in result else 'new file'
    lines = [f"`{result['path']}` · {ref} · {result['role']} · `{result['type']}`"]
    if 'status' in result:
        lines.append(f"{result['status']} · map {result['map_revision']}")
    if result.get('referenced_by'):
        lines.append('Check related notes: ' + ', '.join(f'`{path}`' for path in result['referenced_by']))
    if 'diff' in result:
        lines.extend(['Unpublished change. Show the difference and ask whether to accept, merge or leave it.',
                      '```diff', result['diff'].rstrip('\n'), '```',
                      'Use `material save --accept-external` only to accept this exact change.'])
    elif 'status' not in result:
        lines.append('Edit the Markdown directly, then run `material save` for this path in the same session.')
    return '\n'.join(lines) + '\n'
