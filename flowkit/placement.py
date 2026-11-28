"""Publish a draft in a layout directory and index its exact version."""

from contextlib import contextmanager
from copy import deepcopy
import os
from pathlib import Path, PurePosixPath
import shlex
import stat
from uuid import uuid4

from . import catalog_runtime as catalog, materials, packages
from .storage import digest, encode
from .storage_error import FlowError
from .yamlio import dump, load


def _path(value):
    catalog.relative_path(value)
    path = PurePosixPath(value)
    if not path.parts or any(ord(char) < 32 for char in value):
        raise FlowError(f'Unsafe placement path: {value}')
    return path


@contextmanager
def _directory(base, parts=(), *, create=False):
    """Walk using directory descriptors so filesystem links cannot redirect writes."""
    if not hasattr(os, 'O_NOFOLLOW') or os.open not in os.supports_dir_fd:
        raise FlowError('Publication and placement context require POSIX directory descriptor support')
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root = Path(base)
    current = os.open(root.anchor, flags)
    try:
        for index, part in enumerate((*root.parts[1:], *parts)):
            try:
                child = os.open(part, flags, dir_fd=current)
            except FileNotFoundError:
                if not create or index < len(root.parts) - 1:
                    raise
                try:
                    os.mkdir(part, dir_fd=current)
                except FileExistsError:
                    pass
                child = os.open(part, flags, dir_fd=current)
            os.close(current)
            current = child
        yield current
    finally:
        os.close(current)


def _read_file(directory, name):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=directory), encoding='utf-8', newline='') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise FlowError(f'Expected a regular file: {name}')
        return stream.read()


def _read_relative(base, path):
    with _directory(base, path.parts[:-1]) as directory:
        return _read_file(directory, path.name)


def _layout(engine, instance):
    config, base, _ = engine._config(instance)
    package = engine.store.get('package', config['extension'])
    return base, package, catalog.instance_layout(package, config, base)


def _roles(layout):
    return {name: definition for name, definition in layout.get('roles', {}).items()
            if isinstance(definition, dict) and 'directory' in definition and 'reference' not in definition}


def _role_context(instance, role, base, package, layout, definition):
    root = _path(definition['directory'])
    try:
        with _directory(base, root.parts) as directory:
            folders = [name for name in sorted(os.listdir(directory))
                       if stat.S_ISDIR(os.stat(name, dir_fd=directory, follow_symlinks=False).st_mode)]
    except FileNotFoundError:
        folders = []
    except OSError as exc:
        raise FlowError(f'Cannot open placement directory: {root}: {exc.strerror}') from exc
    result = {'instance': instance, 'role': role, 'directory': definition['directory'], 'subfolders': folders}
    if 'instructions' in definition:
        path = (PurePosixPath(layout['source']).parent / _path(definition['instructions'])).as_posix()
        if path not in package['files']:
            raise FlowError(f'Missing layout instructions: {path}')
        result['instructions'] = {'source': f"{package['id']}/{path}", 'text': package['files'][path]}
    return result


def context(engine, instance, role=None, type=None):
    base, package, layout = _layout(engine, instance)
    roles = _roles(layout)
    command = ['flowkit', 'place', instance, 'SOURCE', '--to', 'DEST']
    if role is not None:
        if role not in roles:
            raise FlowError(f'Unknown placement directory role: {role}')
        command.extend(['--role', role])
        result = _role_context(instance, role, base, package, layout, roles[role])
    else:
        result = {'instance': instance, 'roles': {
            name: _role_context(instance, name, base, package, layout, definition)
            for name, definition in roles.items()
        }}
    if roles:
        result['next'] = {'command': shlex.join(command), 'missing': ['SOURCE', 'DEST']}
    if type is not None:
        provider, pinned_type = _provider(engine.store, package, type)
        result['type_info'] = materials.describe(engine.store.get('package', provider), pinned_type)
    return result


def _scope(layout, destination, role):
    roles = _roles(layout)
    if role is not None:
        if role not in roles:
            raise FlowError(f'Unknown placement directory role: {role}')
        roles = {role: roles[role]}
    matches = []
    for name, definition in roles.items():
        directory = _path(definition['directory'])
        if directory in destination.parents:
            matches.append((len(directory.parts), name))
    if not matches:
        raise FlowError(f'Placement destination is outside the allowed directory: {destination}')
    most_specific = max(depth for depth, _ in matches)
    names = [name for depth, name in matches if depth == most_specific]
    if len(names) != 1:
        raise FlowError(f'Placement destination matches multiple directory roles: {destination}; specify role')
    return names[0]


def _map_path(layout):
    role = layout.get('roles', {}).get('map')
    if not isinstance(role, dict) or 'reference' not in role or 'directory' in role:
        raise FlowError('Publication requires a map role with a file reference')
    return _path(role['reference'])


def _map(text):
    value = {'format_version': 1, 'files': []} if text is None else load(text)
    if (not isinstance(value, dict) or type(value.get('format_version')) is not int
            or value['format_version'] != 1 or not isinstance(value.get('files'), list)):
        raise FlowError('Instance map requires format_version: 1 and a files list')
    paths = set()
    for entry in value['files']:
        if not isinstance(entry, dict):
            raise FlowError('Instance map files require mappings')
        path = _path(entry.get('path'))
        if path in paths:
            raise FlowError(f'Duplicate instance map path: {path}')
        paths.add(path)
    return value


def _optional_read(base, path):
    try:
        return _read_relative(base, path)
    except FileNotFoundError:
        return None


def _provider(store, recipient, kind):
    if not isinstance(kind, str) or not kind:
        raise FlowError('Material type must be a nonempty string')
    name, separator, version = kind.partition('@')
    candidates = [item for item in store.list('package')
                  if name in item['manifest']['material_types']
                  and (not separator or version == item['manifest']['version'])]
    core = packages.bundled_core()['id']
    preferred = core if kind == 'core.note' else recipient['id']
    selected = next((item for item in candidates if item['id'] == preferred), None)
    if selected is None:
        if not candidates:
            raise FlowError(f'No installed package defines material type {kind}')
        if len(candidates) != 1:
            raise FlowError(f'Material type is ambiguous: {kind}; specify its version')
        selected = candidates[0]
    return selected['id'], name + '@' + selected['manifest']['version']


def _import_mapped_version(store, instance, base, map_files, identifier, version):
    matches = [entry for entry in map_files if isinstance(entry.get('note'), dict)
               and entry['note'].get('id') == identifier and entry['note'].get('version') == version]
    if not matches:
        raise FlowError(f'Unknown material revision: {identifier}@{version}')
    if len(matches) != 1:
        raise FlowError(f'Duplicate exact material in instance map: {identifier}@{version}')
    entry = matches[0]
    kind = entry['note'].get('type')
    if not isinstance(kind, str):
        raise FlowError(f"Mapped material requires a type: {entry['path']}")
    material = _read_version(instance, base, _path(entry['path']), identifier, version, kind)
    store.db.execute("INSERT INTO materials VALUES (?,?,?,?)",
                     (identifier, version, instance, encode(material)))
    return material


def _read_version(instance, base, path, identifier, version, kind=None):
    text = _read_relative(base, path)
    header, _ = materials.draft(text)
    packages.safe_id(identifier)
    if (header.get('id') != identifier or type(header.get('version')) is not int or header['version'] != version
            or not isinstance(header.get('type'), str) or (kind is not None and header['type'] != kind)):
        raise FlowError(f'Material frontmatter does not match its index: {path}')
    # Validate the graph edges before indexing a file authored outside this workspace.
    schema = packages.schema('material')
    edge_schema = {'$defs': schema['$defs'], **schema['properties']['relations']}
    packages.validate(header.get('relations', []), edge_schema, 'Mapped material relations')
    return {'id': identifier, 'revision': version, 'instance': instance, 'header': header,
            'markdown': text, 'digest': digest(text), 'title': path.stem, 'path': path.as_posix(),
            'instance_file': True}


class InstanceMaterials:
    """Read exact registered project files without importing them into the workspace."""

    def __init__(self, engine, instance):
        self.store = engine.store
        self.instance = instance
        self.base, _, layout = _layout(engine, instance)
        role = layout.get('roles', {}).get('map')
        self.entries = {}
        if role is None:
            return
        for entry in _map(_optional_read(self.base, _map_path(layout)))['files']:
            if 'note' not in entry:
                continue
            note = entry['note']
            if (not isinstance(note, dict) or not isinstance(note.get('type'), str)
                    or type(note.get('version')) is not int or not 1 <= note['version'] <= 2**63 - 1):
                raise FlowError(f"Invalid material in instance map: {entry['path']}")
            key = (packages.safe_id(note.get('id')), note['version'])
            if key in self.entries:
                raise FlowError(f'Duplicate exact material in instance map: {key[0]}@{key[1]}')
            self.entries[key] = (_path(entry['path']), note['type'])

    def _archive_entries(self, key):
        identifier, version = key
        directory = PurePosixPath('archive', identifier, f'v{version}')
        try:
            with _directory(self.base, directory.parts) as fd:
                filenames = sorted(name for name in os.listdir(fd) if name.lower().endswith(('.md', '.markdown')))
        except FileNotFoundError:
            return None
        if len(filenames) != 1:
            raise FlowError(f'Expected one archived note in {directory}')
        return _path((directory / filenames[0]).as_posix()), None

    def get(self, identifier, version, *, required=True):
        key = (packages.safe_id(identifier), version)
        row = self.store.db.execute('SELECT data FROM materials WHERE id=? AND revision=?', key).fetchone()
        if row is not None:
            material = load(row[0])
            if material['instance'] == self.instance:
                return material
        source = self.entries.get(key) or self._archive_entries(key)
        if source is not None:
            path, kind = source
            return _read_version(self.instance, self.base, path, *key, kind)
        if required:
            raise FlowError(f'Unknown material revision in {self.instance}: {identifier}@{version}')
        return None

    def snapshots(self):
        keys = dict.fromkeys(self.entries)
        try:
            with _directory(self.base, ('archive',)) as archive:
                identifiers = sorted(name for name in os.listdir(archive)
                                     if stat.S_ISDIR(os.stat(name, dir_fd=archive, follow_symlinks=False).st_mode))
        except FileNotFoundError:
            identifiers = []
        for identifier in identifiers:
            packages.safe_id(identifier)
            with _directory(self.base, ('archive', identifier)) as folder:
                for version in sorted(os.listdir(folder)):
                    digits = version.removeprefix('v')
                    if (version.startswith('v') and digits.isascii() and digits.isdecimal()
                            and len(digits) <= 19 and 1 <= int(digits) <= 2**63 - 1 and digits == str(int(digits))):
                        keys[(identifier, int(digits))] = None
        return [self.get(*key) for key in keys]


def _mapped_target(store, instance, base, map_files, identifier, version):
    target = _import_mapped_version(store, instance, base, map_files, identifier, version)
    pending = [target]
    while pending:
        current = pending.pop()
        for relation in current['header'].get('relations', []):
            key = materials.relation_target(relation)
            if not store.db.execute('SELECT 1 FROM materials WHERE id=? AND revision=?', key).fetchone():
                pending.append(_import_mapped_version(store, instance, base, map_files, *key))
    return target


def _entry(result):
    return {'path': result['path'], 'note': {key: result[key] for key in ('id', 'version', 'type')}}


def _find_entry(document, path):
    return next((entry for entry in document['files'] if _path(entry['path']) == path), None)


def _markdown(store, result):
    return store.material(result['id'], result['revision'])['markdown']


def _mapped_predecessor(store, instance, base, document, indexed, header):
    note = indexed.get('note', {})
    identifier = header['id']
    version = header.get('based_on')
    if type(version) is not int or note.get('id') != identifier or note.get('version') != version:
        raise FlowError('Draft ID and based_on must match the current mapped note')
    try:
        item = store.material(identifier, version)
    except FlowError:
        item = _mapped_target(store, instance, base, document['files'], identifier, version)
    if item['instance'] != instance or item['markdown'] != _read_relative(base, _path(indexed['path'])):
        raise FlowError('Mapped note conflicts with its stored version')
    return {'id': identifier, 'revision': version, 'version': version,
            'path': indexed['path'], 'type': note['type']}


def _placement_header(header, draft_type, metadata):
    supplied = deepcopy(metadata or {})
    if supplied.keys() - {'attributes', 'relations', 'based_on', 'id'}:
        raise FlowError('Placement metadata accepts attributes, relations, based_on and id')
    if draft_type is not None:
        supplied['type'] = draft_type
    for key, value in supplied.items():
        if key in header and header[key] != value:
            if key == 'attributes' and isinstance(header[key], dict) and isinstance(value, dict):
                if all(header[key][name] == value[name] for name in header[key].keys() & value.keys()):
                    header[key] = {**header[key], **value}
                    continue
            raise FlowError(f'Conflicting placement {key} in draft and command arguments')
        header[key] = value
    return header


def place(engine, instance, path, to, role=None, *, material_type=None, metadata=None):
    base, recipient, layout = _layout(engine, instance)
    destination = _path(to)
    if destination.parts[0] == 'archive':
        raise FlowError('The instance archive is reserved for immutable versions')
    role = _scope(layout, destination, role)
    if destination.suffix.lower() != '.md' or destination.name.startswith('.'):
        raise FlowError('Placement destination requires a named Markdown file')
    map_path = _map_path(layout)
    if destination == map_path or destination in map_path.parents or map_path in destination.parents:
        raise FlowError('Placement destination conflicts with the instance map')
    store = engine.store
    try:
        source = engine._input_file(path)['content']
        fingerprint = digest(encode({'body': source, 'type': material_type, 'metadata': metadata})
                             if material_type is not None or metadata else source)
        key = digest(str(base / destination))
        reservation = store.find('placement', key)
        previous = reservation['result'] if reservation else None
        if previous and (previous['instance'] != instance or previous['role'] != role):
            raise FlowError(f'Placement destination is already reserved: {destination}')
        if previous and reservation['source_digest'] == fingerprint:
            return previous
        document = _map(_optional_read(base, map_path))
        indexed = _find_entry(document, destination)
        header, body = materials.draft(source, plain=True)
        header = _placement_header(header, material_type, metadata)
        if header.keys() & {'version', 'revision'}:
            raise FlowError('Placement assigns the published version; drafts use id and based_on for revisions')
        if 'based_on' in header and 'id' not in header:
            if previous:
                header['id'] = previous['id']
            elif indexed and indexed.get('note', {}).get('id'):
                header['id'] = indexed['note']['id']
        if previous is None and indexed is not None and 'id' in header:
            previous = _mapped_predecessor(store, instance, base, document, indexed, header)
        if previous:
            if header.get('id') != previous['id']:
                raise FlowError(f'Placement destination is already reserved: {destination}')
            if type(header.get('based_on')) is not int or header['based_on'] != previous['version']:
                raise FlowError(f"Placement draft is stale or missing based_on. Current version is {previous['version']}")
            if reservation and not reservation['published']:
                raise FlowError(f'Placement destination is awaiting synchronization: {destination}')
            if indexed is None or indexed.get('note') != _entry(previous)['note']:
                raise FlowError(f'Instance map entry changed: {destination}')
            if _optional_read(base, destination) != _markdown(store, previous):
                raise FlowError(f'Published material changed or is missing: {destination}')
        else:
            if header.keys() & {'id', 'based_on'}:
                raise FlowError('A revision requires the existing placement destination')
            if indexed is not None:
                raise FlowError(f'Placement destination is already in the instance map: {destination}')
            try:
                with _directory(base, destination.parts[:-1]) as directory:
                    os.stat(destination.name, dir_fd=directory, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise FlowError(f'Placement destination already exists: {destination}')
        default_type = previous['type'] if previous else 'core.note'
        draft_type = header.get('type', default_type)
        if previous and draft_type == default_type.split('@', 1)[0]:
            draft_type = default_type
        provider, header['type'] = _provider(store, recipient, draft_type)
        if previous and header['type'] != previous['type']:
            raise FlowError(f"A placed note keeps its type: {previous['type']}")
        result = materials.save(store, instance, provider, destination.stem, header, body,
                                placed_path=destination.as_posix(),
                                mapped_target=lambda identifier, version: _mapped_target(
                                    store, instance, base, document['files'], identifier, version))
    except (OSError, UnicodeError) as exc:
        raise FlowError(f'Cannot place material {destination}: {exc}') from exc
    result.update(role=role, version=result['revision'], ref=f"{result['id']}@{result['revision']}")
    store.put('placement', key, {'result': result, 'previous': previous,
                                 'base': str(base), 'map': map_path.as_posix(),
                                 'source_digest': fingerprint, 'published': False})
    return result


def _write(directory, name, content, *, expected=None):
    temporary = '.flowkit-' + uuid4().hex
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(temporary, flags, 0o644, dir_fd=directory), 'w', encoding='utf-8') as stream:
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            if expected is not None:
                if _read_file(directory, name) != expected:
                    raise FlowError(f'File changed during publication: {name}')
                os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
            else:
                os.link(temporary, name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
            os.fsync(directory)
        finally:
            try:
                os.unlink(temporary, dir_fd=directory)
            except FileNotFoundError:
                pass


def _archive(base, result, markdown):
    filename = _path(result['path']).name
    folders = ('archive', packages.safe_id(result['id']), f"v{result['version']}")
    with _directory(base, folders, create=True) as directory:
        try:
            _write(directory, filename, markdown)
        except FileExistsError:
            if _read_file(directory, filename) != markdown:
                raise FlowError(f'Conflicting archived version: {result["id"]}@{result["version"]}')


def _publish(store, record):
    try:
        import fcntl
    except ImportError as exc:
        raise FlowError('Publication requires POSIX file locking support') from exc

    result = record['result']
    base = record['base']
    path = _path(result['path'])
    index = _path(record['map'])
    entry = _entry(result)
    markdown = _markdown(store, result)
    previous_result = record.get('previous')
    previous_entry = _entry(previous_result) if previous_result else None
    with _directory(base, index.parts[:-1], create=True) as map_directory:
        fcntl.flock(map_directory, fcntl.LOCK_EX)
        try:
            previous = _read_file(map_directory, index.name)
        except FileNotFoundError:
            previous = None
        document = _map(previous)
        existing = _find_entry(document, path)
        if existing is not None:
            if existing.get('note') not in (entry['note'], (previous_entry or {}).get('note', {})):
                raise FlowError(f'Instance map entry changed: {path}')
            entry = {**existing, 'note': entry['note']}
        elif previous_entry is not None:
            raise FlowError(f'Instance map entry changed: {path}')
        if previous_result is not None:
            _archive(base, previous_result, _markdown(store, previous_result))
        _archive(base, result, markdown)
        with _directory(base, path.parts[:-1], create=True) as directory:
            if previous_result is None:
                try:
                    _write(directory, path.name, markdown)
                except FileExistsError:
                    if _read_file(directory, path.name) != markdown:
                        raise FlowError(f'Existing placement destination preserved: {path}')
            else:
                current = _read_file(directory, path.name)
                if current == _markdown(store, previous_result):
                    _write(directory, path.name, markdown, expected=current)
                elif current != markdown:
                    raise FlowError(f'Existing placement destination preserved: {path}')
        if existing != entry:
            if existing is None:
                document['files'].append(entry)
            else:
                document['files'][document['files'].index(existing)] = entry
            _write(map_directory, index.name, dump(document), expected=previous)


def sync(store):
    errors = []
    for row in store.db.execute("SELECT id, data FROM records WHERE kind='placement' ORDER BY rowid").fetchall():
        record = load(row['data'])
        if record['published']:
            continue
        try:
            _publish(store, record)
        except (OSError, UnicodeError, FlowError) as exc:
            errors.append(f"Publication of {record['result']['path']}: {exc}")
        else:
            record['published'] = True
            store.put('placement', row['id'], record)
    return errors
