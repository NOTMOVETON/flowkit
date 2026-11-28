"""Read and update an instance's declared active state and roadmaps."""

from contextlib import contextmanager
import os
from pathlib import Path
import re

from . import catalog_runtime as catalog
from .placement import _directory, _path, _read_file, _write
from .storage import digest
from .storage_error import FlowError
from .yamlio import dump, load


@contextmanager
def _locked(base, *, write=False, required=True):
    try:
        import fcntl
    except ImportError:
        fcntl = None
    if fcntl is None or not hasattr(os, 'O_NOFOLLOW') or os.open not in os.supports_dir_fd:
        if required:
            raise FlowError('Instance state requires POSIX file locking support')
        yield
        return
    with _directory(base) as directory:
        fcntl.flock(directory, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        yield


def _check_pending(store, base, instance):
    if store.find('state_batch', digest(str(base))):
        raise FlowError(f'Instance state is awaiting synchronization: {instance}. Run workspace.sync.')


@contextmanager
def read_lock(store, base, instance, *, required=True):
    try:
        with _locked(base, required=required):
            _check_pending(store, base, instance)
            yield
    except (OSError, UnicodeError) as exc:
        raise FlowError(f'Cannot read instance state: {exc}') from exc


def _catalogue(engine, instance):
    config, base, _ = engine._config(instance)
    settings = engine._instance_settings(instance)
    process = catalog.process(engine, settings)
    package = engine.store.get('package', settings['package'])
    layout = catalog.instance_layout(package, config, base).get('roles', {})
    allowed = {'active'}
    if catalog.is_catalog(process):
        definitions = process['definitions']
        for skill in definitions.values():
            for call in skill.get('calls', {}).values():
                if call.get('source') or 'roadmap' not in definitions[call['use']]['contract']['inputs']:
                    continue
                binding = call.get('bind', {}).get('roadmap')
                if isinstance(binding, dict) and 'from_layout' in binding:
                    allowed.add(binding['from_layout'])
    protected = {_path('map.yaml'), _path('instance.yaml'),
                 _path(Path(engine.store.get('instance', instance)['config_path']).name)}
    process_file = config.get('process')
    if process_file and not process_file.startswith('package:'):
        protected.add(_path(process_file))
    if 'layout' in config:
        protected.add(_path(config['layout']))
    map_role = layout.get('map', {})
    if isinstance(map_role, dict) and 'reference' in map_role:
        protected.add(_path(map_role['reference']))
    return base, layout, allowed - {'map'}, protected


def _overlaps(path, others):
    return any(path == other or path in other.parents or other in path.parents for other in others)


def _paths(engine, instance, roles):
    base, layout, allowed, protected = _catalogue(engine, instance)
    if not isinstance(roles, list) or not roles or any(not isinstance(role, str) for role in roles):
        raise FlowError('State roles must be a nonempty list of role names')
    if len(set(roles)) != len(roles):
        raise FlowError('State roles must be unique')
    result = {}
    for role in roles:
        if role not in allowed:
            raise FlowError(f'Unknown or disallowed state role: {role}')
        definition = layout.get(role, {'reference': 'state.yaml'} if role == 'active' else None)
        if not isinstance(definition, dict) or 'directory' in definition:
            raise FlowError(f'State role requires a YAML file reference: {role}')
        reference = definition.get('reference', 'state.yaml' if role == 'active' else None)
        if reference is None:
            raise FlowError(f'State role requires a YAML file reference: {role}')
        path = _path(reference)
        if path.suffix.lower() not in {'.yaml', '.yml'} or _overlaps(path, protected):
            raise FlowError(f'State role requires an allowed instance YAML file: {role}: {path}')
        if _overlaps(path, result.values()):
            raise FlowError(f'State paths must be unique and cannot overlap: {path}')
        result[role] = path
    return base, result


def _text(base, path):
    try:
        with _directory(base, path.parts[:-1]) as directory:
            return _read_file(directory, path.name)
    except FileNotFoundError:
        return None


def _digest(text):
    return digest(text) if text is not None else None


def _document(role, path, text):
    value = load(text) if text is not None else None
    if text is not None and not isinstance(value, dict):
        raise FlowError(f'State document must be a YAML mapping: {role}: {path}')
    return {'role': role, 'path': path.as_posix(), 'digest': _digest(text), 'value': value}


def read(engine, instance, roles=None):
    base, paths = _paths(engine, instance, ['active'] if roles is None else roles)
    with read_lock(engine.store, base, instance):
        documents = [_document(role, path, _text(base, path)) for role, path in paths.items()]
    return {'instance': instance, 'documents': documents}


def _drafts(documents):
    if not isinstance(documents, list) or not documents:
        raise FlowError('State documents must be a nonempty list')
    for doc in documents:
        if not isinstance(doc, dict) or set(doc) != {'role', 'expected', 'value'}:
            raise FlowError('Each state document requires role, expected and value')
        expected = doc['expected']
        if expected is not None and (not isinstance(expected, str) or not re.fullmatch('[0-9a-f]{64}', expected)):
            raise FlowError('Expected state digest must be a SHA-256 digest or null')
        if not isinstance(doc['value'], dict):
            raise FlowError('State document value must be a YAML mapping')
    return documents


def save(engine, instance, documents):
    drafts = _drafts(documents)
    base, paths = _paths(engine, instance, [draft['role'] for draft in drafts])
    key = digest(str(base))
    store = engine.store
    updates = []
    result = {'instance': instance, 'documents': []}
    try:
        with _locked(base, write=True):
            _check_pending(store, base, instance)
            for draft in drafts:
                role = draft['role']
                path = paths[role]
                current = _text(base, path)
                _document(role, path, current)
                if _digest(current) != draft['expected']:
                    raise FlowError(f'Stale state document: {role}: {path}')
                text = dump(draft['value'])
                saved = _document(role, path, text)
                result['documents'].append(saved)
                updates.append({'path': saved['path'], 'expected': draft['expected'],
                                'text': text, 'digest': saved['digest']})
            store.put('state_batch', key, {'instance': instance, 'base': str(base), 'updates': updates})
    except (OSError, UnicodeError) as exc:
        raise FlowError(f'Cannot save instance state: {exc}') from exc
    return result


def _publish(batch):
    base = batch['base']
    with _locked(base, write=True):
        remaining = []
        for update in batch['updates']:
            path = _path(update['path'])
            current = _text(base, path)
            actual = _digest(current)
            if actual == update['digest']:
                continue
            if actual != update['expected']:
                raise FlowError(f'Changed state document preserved: {path}')
            remaining.append((path, current, update['text']))
        for path, expected, text in remaining:
            with _directory(base, path.parts[:-1], create=True) as directory:
                _write(directory, path.name, text, expected=expected)


def sync(store):
    errors = []
    for row in store.db.execute("SELECT id, data FROM records WHERE kind='state_batch' ORDER BY rowid").fetchall():
        batch = load(row['data'])
        try:
            _publish(batch)
        except (OSError, UnicodeError, FlowError) as exc:
            errors.append(f"State update for {batch['instance']}: {exc}")
        else:
            store.db.execute("DELETE FROM records WHERE kind='state_batch' AND id=?", (row['id'],))
    return errors
