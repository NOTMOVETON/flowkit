"""Versioned material publication and placement in an instance map."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import json
from pathlib import Path
import re
from uuid import UUID, uuid4

from .assembly import assemble
from .contracts import Scope
from .database import digest, encoded
from .errors import FlowError
from .ownership import overlaps
from .paths import local_path, read_file, utf8
from .registry import definition_version, mapping
from .resolver import Resolver
from .schema import validate
from .state import compare_revision, positive_revision
from .yamlio import dump, load


@dataclass(frozen=True)
class PublicationRequest:
    draft: str
    to: str
    role: str
    type: str
    expected_map_revision: int
    result_field: str
    raw: bytes

    @classmethod
    def parse(cls, value, raw: bytes) -> PublicationRequest:
        fields = {'draft', 'to', 'role', 'type', 'expected_map_revision', 'result_field'}
        request = mapping(value, 'publication request')
        if set(request) != fields:
            raise FlowError('invalid_publication', 'Publication request must contain all six declared fields',
                            missing=sorted(fields - set(request)), unexpected=sorted(set(request) - fields))
        positive_revision(request['expected_map_revision'], 'expected_map_revision')
        for field in fields - {'expected_map_revision'}:
            if not isinstance(request[field], str) or not request[field].strip():
                raise FlowError('invalid_publication', f'Publication {field} must be a nonempty string', field=field)
        return cls(**request, raw=raw)


@dataclass(frozen=True)
class PreparedMaterial:
    instance: str
    path: str
    role: str
    map_path: str
    new_map: dict
    header: dict
    raw: bytes
    title: str
    source: str | None

    @property
    def reference(self) -> dict:
        return {key: self.header[key] for key in ('id', 'version')}


def _id(value) -> str:
    try:
        valid = isinstance(value, str) and str(UUID(value)) == value.lower()
    except ValueError:
        valid = False
    if not valid:
        raise FlowError('invalid_material_ref', f'Material ID must be a UUID: {value!r}', id=value)
    return value


def parse_ref(ref) -> dict:
    if isinstance(ref, str):
        id, separator, version = ref.rpartition('@')
        if not separator or not version.isascii() or not version.isdecimal():
            raise FlowError('invalid_material_ref', f'Expected material ID@VERSION: {ref}', ref=ref)
        return {'kind': 'note', 'id': _id(id), 'version': positive_revision(int(version), 'version')}
    target = mapping(ref, 'material reference')
    if target.get('kind') == 'instance' and set(target) == {'kind', 'id'} and isinstance(target['id'], str):
        return dict(target)
    if target.get('kind', 'note') == 'note' and set(target) in ({'id', 'version'}, {'kind', 'id', 'version'}):
        return {'kind': 'note', 'id': _id(target['id']), 'version': positive_revision(target['version'], 'version')}
    raise FlowError('invalid_material_ref', f'Expected an exact material reference: {target}', ref=target)


def _parts(raw: bytes, source: str, *, published=False) -> tuple[dict, str]:
    text = utf8(raw, source)
    if not text.startswith(('---\n', '---\r\n')):
        if published:
            raise FlowError('invalid_material', f'Missing Markdown front matter: {source}', path=source)
        return {}, text
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines[1:], 1):
        if line.rstrip('\r\n') == '---':
            header = mapping(load(''.join(lines[1:index]), source=source), 'material front matter')
            return header, ''.join(lines[index + 1:])
    raise FlowError('invalid_material', f'Unterminated Markdown front matter: {source}', path=source)


def _markdown(header, body):
    return ('---\n' + dump(header) + '---\n' + body).encode('utf-8')


def _heading(body):
    position = 0
    fence = None
    html_close = None
    for line in body.splitlines(keepends=True):
        text = line.rstrip('\r\n')
        fence_marker = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', text)
        if fence is not None:
            if fence_marker and fence_marker[1].startswith(fence) and not fence_marker[2].strip():
                fence = None
        elif html_close is not None:
            if html_close in text.lower():
                html_close = None
        elif fence_marker:
            fence = fence_marker[1]
        else:
            html = re.match(r'^ {0,3}<(pre|code|script|style|textarea)(?:\s|>)', text, re.I)
            if html:
                html_close = f'</{html[1].lower()}>'
            elif re.match(r'^ {0,3}<!--', text):
                html_close = '-->'
            if html_close is not None and html_close in text.lower():
                html_close = None
            matched = re.match(r'^ {0,3}#[ \t]+(.+?)\s*$', text)
            if matched:
                title = re.sub(r'[ \t]+#+$', '', matched[1]).strip()
                return position, position + len(text), title
        position += len(line)
    return None


def _title(body, path):
    heading = _heading(body)
    return heading[2] if heading else Path(path).stem


def _scope(snapshot, instance, session=None):
    return snapshot.instance_owner(instance), Scope(instance, instance, session,
                                                    workspace=str(snapshot.registry.store.root))


def _definition(snapshot, instance, kind, id):
    return snapshot.registry.definition(kind, id, owner=snapshot.instance_owner(instance))


def _role(snapshot, instance, role, type):
    roles = mapping(snapshot.config(instance).get('roles', {}), 'roles')
    if role not in roles:
        raise FlowError('unknown_role', f'Unknown placement role: {role}', role=role)
    declaration = mapping(roles[role], f'role {role}')
    types = mapping(declaration.get('types', {}), f'role {role} types')
    if not types:
        raise FlowError('placement_not_allowed', f'Role {role} has no placement types', role=role)
    if type not in types:
        raise FlowError('placement_type_not_allowed', f'Role {role} does not allow {type}', role=role, type=type,
                        allowed_types=sorted(types))
    return local_path(declaration.get('directory')), mapping(types[type], f'role {role} type {type}')


def _target_path(snapshot, instance, directory, to):
    path = local_path(to)
    protected = {record['path'] for record in snapshot.resources(instance).values()}
    protected.add(snapshot.instance_owner(instance).path)
    protected.update(snapshot.config(instance)[key] for key in ('material_map', 'state_index')
                     if key in snapshot.config(instance))
    destination = Path(snapshot.registry.instance(instance)['root']) / path
    work_trees = (
        Path(record['root']) / local_path(tree)
        for record in snapshot.registry.instances()
        if record['id'] != instance and (tree := record['config'].get('resources', {}).get('work_tree')) is not None
    )
    if (path == directory or directory not in path.parents or
            any(overlaps(path, local_path(p)) for p in protected) or
            any(overlaps(destination, tree) for tree in work_trees)):
        raise FlowError('placement_not_allowed', f'Path is outside the permitted material destination: {path}',
                        directory=directory.as_posix(), path=path.as_posix())
    return path.as_posix()


def _check_indexed_body(instance, row, raw: bytes) -> None:
    path = row['path']
    actual = digest(raw)
    if actual != row['digest']:
        raise FlowError('source_changed', f'Current material was changed outside FlowKit: {path}',
                        instance=instance, path=path, reference=row['note'],
                        expected_digest=row['digest'], actual_digest=actual)
    utf8(raw, path)


def _indexed_rows(snapshot, instance, path, value, *, check_files):
    if set(value) != {'format_version', 'revision', 'files'}:
        raise FlowError('invalid_material_map', f'Unsupported material map structure: {path}', path=path)
    revision = positive_revision(value['revision'], 'material_map.revision')
    if revision >= 2**63 or not isinstance(value['files'], list):
        raise FlowError('invalid_material_map', 'Expected a supported revision and a list of files', path=path)
    roles = mapping(snapshot.config(instance).get('roles', {}), 'roles')
    by_path, by_id = {}, {}
    identities = set()
    for index, entry in enumerate(value['files']):
        row = mapping(entry, f'{path} files/{index}')
        if set(row) != {'path', 'role', 'note', 'digest', 'metadata'}:
            raise FlowError('invalid_material_map', 'Expected path, role, note, digest, and metadata', path=path, index=index)
        local = local_path(row['path']).as_posix()
        if local in by_path or local != row['path']:
            raise FlowError('invalid_material_map', f'Duplicate or non-normalized map path: {local}', path=path, index=index)
        role = row['role']
        if not isinstance(role, str) or role not in roles:
            raise FlowError('unknown_role', f'Unknown map role: {role}', path=path, index=index)
        note = mapping(row['note'], f'{path} files/{index}/note')
        if set(note) != {'id', 'version', 'type'} or not isinstance(note['type'], str):
            raise FlowError('invalid_material_map', 'Expected exact ID, version, and type in map', path=path, index=index)
        identity = _id(note['id']).lower()
        version = positive_revision(note['version'], 'material version')
        definition_version(note['type'])
        if version >= 2**63 or identity in identities:
            raise FlowError('invalid_material_map', f'Invalid or repeated material identity in {local}', path=path, index=index)
        if not isinstance(row['digest'], str) or not re.fullmatch(r'[0-9a-f]{64}', row['digest']):
            raise FlowError('invalid_material_map', f'Expected a SHA-256 body digest at {local}', path=path, index=index)
        metadata = mapping(row['metadata'], f'{path} files/{index}/metadata')
        if ('relations' not in metadata or set(metadata) - {'relations', 'attributes', 'human_accepted'}
                or 'human_accepted' in metadata and not isinstance(metadata['human_accepted'], bool)):
            raise FlowError('invalid_material_map', f'Invalid material metadata at {local}', path=path, index=index)
        for _ in _relation_targets(metadata):
            pass
        identities.add(identity)
        by_path[local] = row
        by_id[note['id']] = row
        if check_files:
            directory, _ = _role(snapshot, instance, role, note['type'])
            _target_path(snapshot, instance, directory, local)
            _definition(snapshot, instance, 'type', note['type'])
            stored = snapshot.read_optional(instance, local)
            if stored is None:
                raise FlowError('material_missing', f'Current material file does not exist: {local}', path=local)
            _check_indexed_body(instance, row, stored)
    return by_path, by_id


def material_map(snapshot, instance, *, check_files=True):
    return _material_map(snapshot, instance, check_files=check_files)


def _material_map(snapshot, instance, *, check_files=True, legacy_operation=None):
    resources = snapshot.config(instance)
    path = resources.get('material_map')
    if not path:
        raise FlowError('map_missing', f'Instance has no declared material map: {instance}', instance=instance)
    path = local_path(path).as_posix()
    try:
        raw = snapshot.read(instance, path)
    except FileNotFoundError as exc:
        raise FlowError('map_missing', f'Material map does not exist: {path}', instance=instance, path=path) from exc
    value = mapping(load(raw, source=path), 'material map')
    format_version = value.get('format_version')
    if type(format_version) is int and format_version == 2:
        if legacy_operation is not None:
            raise FlowError('unsupported_material_map_format',
                            f'{legacy_operation} does not support material map format 2: {path}',
                            instance=instance, path=path, format_version=format_version, operation=legacy_operation)
        by_path, by_id = _indexed_rows(snapshot, instance, path, value, check_files=check_files)
        return path, value, by_path, by_id
    if set(value) != {'format_version', 'revision', 'files'} or type(format_version) is not int or format_version != 1:
        raise FlowError('invalid_material_map', f'Unsupported material map structure: {path}', path=path)
    positive_revision(value['revision'], 'material_map.revision')
    if not isinstance(value['files'], list):
        raise FlowError('invalid_material_map', 'Material map files must be a list', path=path)
    roles = mapping(resources.get('roles', {}), 'roles')
    by_path, by_id = {}, {}
    for index, entry in enumerate(value['files']):
        row = mapping(entry, f'{path} files/{index}')
        if set(row) - {'path', 'role', 'note'}:
            raise FlowError('invalid_material_map', 'Unexpected material map entry field', path=path, index=index)
        local = local_path(row.get('path')).as_posix()
        if local in by_path or local != row['path']:
            raise FlowError('invalid_material_map', f'Duplicate or non-normalized map path: {local}', path=path, index=index)
        by_path[local] = row
        if 'role' in row and (not isinstance(row['role'], str) or row['role'] not in roles):
            raise FlowError('unknown_role', f'Unknown map role: {row["role"]}', path=path, index=index)
        if 'note' not in row:
            continue
        header = mapping(row['note'], f'{path} files/{index}/note')
        if set(header) != {'id', 'version', 'type'}:
            raise FlowError('invalid_material_map', 'Expected exact ID, version, and type in map', path=path, index=index)
        id = _id(header['id'])
        positive_revision(header['version'], 'material version')
        definition_version(header['type'])
        if id in by_id:
            raise FlowError('invalid_material_map', f'Multiple current paths for material {id}', path=path, index=index)
        by_id[id] = row
        if check_files:
            _definition(snapshot, instance, 'type', header['type'])
            stored = snapshot.read_optional(instance, local)
            if stored is None:
                raise FlowError('material_missing', f'Current material file does not exist: {local}', path=local)
            actual, _ = _parts(stored, local, published=True)
            if {k: actual.get(k) for k in header} != header:
                raise FlowError('material_map_mismatch', f'Material header and map differ at {local}', path=local)
    return path, value, by_path, by_id


def read_record(snapshot, id, version, *, required=True):
    key = _id(id), positive_revision(version, 'version')
    row = snapshot.registry.store.db.execute('SELECT * FROM material_revisions WHERE id=? AND version=?', key).fetchone()
    if not row and required:
        raise FlowError('material_missing', f'Material {id}@{version} does not exist', id=id, version=version)
    if row:
        snapshot.touch(row['instance'])
    return row


def check_refs(snapshot, instance, value, *, provisional=()):
    known = {(r['id'], r['version']) for r in provisional}
    stack = [value]
    while stack:
        subject = stack.pop()
        if isinstance(subject, list):
            stack.extend(subject)
        elif isinstance(subject, dict):
            keys = set(subject)
            if subject.get('kind') in ('note', 'instance') and 'id' in subject or keys == {'id', 'version'}:
                target = parse_ref(subject)
                if target['kind'] == 'instance':
                    snapshot.registry.instance(target['id'])
                elif (target['id'], target['version']) not in known:
                    read_record(snapshot, target['id'], target['version'])
            else:
                stack.extend(subject.values())


def _relation_targets(header):
    if not isinstance(header.get('relations'), list):
        raise FlowError('invalid_material', 'Material relations must be a list')
    if 'attributes' in header and not isinstance(header['attributes'], dict):
        raise FlowError('invalid_material', 'Material attributes must be a mapping')
    seen = set()
    for relation in header['relations']:
        rel = mapping(relation, 'material relation')
        if (set(rel) != {'relation', 'target'} or not isinstance(rel['relation'], str)
                or not isinstance(rel['target'], dict) or 'kind' not in rel['target']):
            raise FlowError('invalid_material', 'Relation must contain its exact name and a typed target', relation=rel)
        relation_id = rel['relation']
        definition_version(relation_id)
        target = parse_ref(rel['target'])
        key = relation_id, target['kind'], target['id'], target.get('version')
        if key in seen:
            raise FlowError('duplicate_relation', f'Duplicate relation: {rel}', relation=relation_id)
        seen.add(key)
        yield relation_id, target


def _validate_header(snapshot, instance, header, *, archive=None):
    owner, scope = _scope(snapshot, instance)
    retired = archive is not None and archive.covers(header)
    if retired:
        archive.validate(header)
    else:
        definition = _definition(snapshot, instance, 'type', header['type'])
        validate(header, definition.address + '/schema', definition.owner, scope, snapshot)
    for relation_id, target in _relation_targets(header):
        if retired:
            rules = mapping(archive.relations.get(relation_id), relation_id)
        else:
            rules = mapping(snapshot.registry.definition('relation', relation_id, owner=owner).value, relation_id)
        if target['kind'] == 'note':
            row = read_record(snapshot, target['id'], target['version'])
            target_type = json.loads(row['header'])['type']
        else:
            snapshot.registry.instance(target['id'])
            target_type = None
        for endpoint, type in [('source', header['type']), ('target', target_type)]:
            field = f'{endpoint}_types'
            if field in rules and type not in rules[field]:
                raise FlowError('relation_type_not_allowed', f'{relation_id} does not allow {endpoint} {type or "instance"}',
                                relation=relation_id, endpoint=endpoint, type=type, allowed_types=rules[field])


def placement_context(snapshot, instance, *, role, type, session=None):
    directory, settings = _role(snapshot, instance, role, type)
    _, value, _, _ = material_map(snapshot, instance)
    definition = _definition(snapshot, instance, 'type', type)
    owner, scope = _scope(snapshot, instance, session)
    resolver = Resolver(snapshot.registry)
    instruction = resolver.resolve(definition.address + '/instructions', definition.owner, scope, snapshot)
    rendered = assemble(instruction, scope, snapshot)
    configured = settings.get('template')
    template = None
    if configured is not None:
        resource = resolver.resolve(configured, owner, scope, snapshot)
        if not isinstance(resource.value, str):
            raise FlowError('invalid_template', f'Placement template is not Markdown text: {configured}')
        template = {'text': resource.value, 'source': resource.source()}
    return {'instance': instance, 'role': role, 'type': type, 'directory': directory.as_posix(),
            'map_revision': value['revision'], 'files': [row for row in value['files'] if row.get('role') == role],
            'instructions': rendered.text, 'fragments': rendered.fragments, 'template': template}


def _replace_row(value, old, new):
    changed = deepcopy(value)
    rows = changed['files']
    if old is None:
        rows.append(new)
    else:
        rows[value['files'].index(old)] = new
    changed['revision'] += 1
    return changed


def _check_current(snapshot, instance, row):
    ref = row['note']
    stored = read_record(snapshot, ref['id'], ref['version'])
    current = snapshot.read(instance, row['path'])
    if digest(current) != stored['digest']:
        raise FlowError('source_changed', f'Current material was changed outside FlowKit: {row["path"]}',
                        path=row['path'], expected_digest=stored['digest'], actual_digest=digest(current))
    return stored


def prepare_placement(snapshot, instance, *, raw, to, role, type, expected_map_revision, draft=None):
    directory, _ = _role(snapshot, instance, role, type)
    path = _target_path(snapshot, instance, directory, to)
    map_path, value, by_path, by_id = _material_map(snapshot, instance, legacy_operation='place')
    compare_revision(value['revision'], expected_map_revision, 'material_map')
    header, body = _parts(raw, draft or '<draft>')
    if not body.strip():
        raise FlowError('invalid_material', 'Material draft must have a nonempty Markdown body', path=draft)
    if set(header) - {'type', 'attributes', 'relations', 'id', 'based_on', 'human_accepted'} or header.get('type', type) != type:
        raise FlowError('invalid_material', 'Draft metadata contains a mismatched type or unsupported field', path=draft)
    if 'human_accepted' in header and not isinstance(header['human_accepted'], bool):
        raise FlowError('invalid_material', 'human_accepted must be a boolean in a material draft', path=draft)
    old = by_path.get(path)
    if 'id' in header and 'based_on' in header:
        id = _id(header['id'])
        expected = positive_revision(header['based_on'], 'based_on')
        if id not in by_id or old is None or old != by_id[id]:
            raise FlowError('material_placement_mismatch', f'Existing material {id} must be revised at its current path', path=path)
        compare_revision(old['note']['version'], expected, f'material/{id}')
        if old['note']['type'] != type:
            raise FlowError('material_type_changed', f'Material revisions must keep their exact type: {id}', id=id)
        _check_current(snapshot, instance, old)
        version = expected + 1
    elif 'id' in header or 'based_on' in header:
        raise FlowError('invalid_material', 'Revising a material needs both id and based_on', path=draft)
    else:
        if old is not None or snapshot.read_optional(instance, path) is not None:
            raise FlowError('placement_exists', f'Destination already exists: {path}', path=path)
        id, version = str(uuid4()), 1
    metadata = {'id': id, 'version': version, 'type': type, 'relations': header.get('relations', [])}
    if 'attributes' in header:
        metadata['attributes'] = header['attributes']
    if 'human_accepted' in header:
        metadata['human_accepted'] = header['human_accepted']
    _validate_header(snapshot, instance, metadata)
    row = {'path': path, 'role': role, 'note': {'id': id, 'version': version, 'type': type}}
    return PreparedMaterial(instance, path, role, map_path, _replace_row(value, old, row), metadata,
                            _markdown(metadata, body), _title(body, path), draft)


def _ensure_archive(db, archive_path, raw, id, version):
    try:
        existing = read_file(db.root, archive_path)
    except FileNotFoundError:
        existing = None
    if existing is not None and existing != raw:
        raise FlowError('archive_conflict', f'Archive identity already contains different bytes: {id}@{version}',
                        path=archive_path, expected_digest=digest(raw), actual_digest=digest(existing))
    db.stage(db.root, archive_path, existing, raw)


def _store_revision(snapshot, instance, header, raw, path, title, source, *, archive_name=None):
    db = snapshot.registry.store
    id, version = header['id'], header['version']
    if read_record(snapshot, id, version, required=False) is not None:
        raise FlowError('material_version_exists', f'Material revision already exists: {id}@{version}',
                        id=id, version=version)
    archive_path = f'archive/{id}/v{version}/{archive_name or Path(path).name}'
    _ensure_archive(db, archive_path, raw, id, version)
    digest_key = db.snapshot(raw)
    db.db.execute('INSERT INTO material_revisions VALUES (?,?,?,?,?,?,?,?,?)', (
        id, version, instance, digest_key, encoded(header), title, path, archive_path, encoded(source)))
    return digest_key


def _location(snapshot, instance, ref, path, role, action):
    db = snapshot.registry.store.db
    args = instance, ref['id'], ref['version'], path, role
    db.execute('''INSERT INTO material_locations VALUES (?,?,?,?,?) ON CONFLICT(instance,id)
                  DO UPDATE SET version=excluded.version,path=excluded.path,role=excluded.role''', args)
    db.execute('''INSERT INTO material_placements(instance,id,version,path,role,action)
                  VALUES (?,?,?,?,?,?)''', (*args, action))


def apply_placement(snapshot, prepared, *, action='place'):
    material = prepared
    ref = material.reference
    digest_key = _store_revision(snapshot, material.instance, material.header, material.raw,
                                 material.path, material.title, {'draft': material.source, 'operation': action})
    snapshot.save_bytes(material.instance, material.path, material.raw)
    snapshot.save_bytes(material.instance, material.map_path, dump(material.new_map).encode())
    _location(snapshot, material.instance, ref, material.path, material.role, action)
    return {**ref, 'type': material.header['type'], 'path': material.path, 'role': material.role,
            'map_revision': material.new_map['revision'], 'digest': digest_key}


def place(snapshot, instance, *, raw, to, role, type, expected_map_revision, draft=None):
    prepared = prepare_placement(snapshot, instance, raw=raw, to=to, role=role, type=type,
                                 expected_map_revision=expected_map_revision, draft=draft)
    return apply_placement(snapshot, prepared)


def visible_record(snapshot, instance, id, version, *, required=True):
    """An exact reference is not permission to inspect a different project's record."""
    key = _id(id), positive_revision(version, 'version')
    row = snapshot.registry.db.execute('''SELECT r.* FROM material_revisions r
        WHERE r.id=? AND r.version=? AND (r.instance=? OR EXISTS (
            SELECT 1 FROM material_imports i WHERE i.id=r.id AND i.version=r.version AND i.instance=?
        ))''', (*key, instance, instance)).fetchone()
    if row is None and required:
        raise FlowError('material_missing', f'Material {id}@{version} is not available in {instance}',
                        id=id, version=version)
    return row


def read_material(snapshot, instance, id, version):
    snapshot.registry.instance(instance)
    snapshot.touch(instance)
    row = visible_record(snapshot, instance, id, version)
    db = snapshot.registry.store
    location = db.db.execute('SELECT path,version FROM material_locations WHERE instance=? AND id=?', (instance,id)).fetchone()
    imported = db.db.execute('SELECT provenance FROM material_imports WHERE instance=? AND id=? AND version=?',
                             (instance, id, version)).fetchone()
    header = json.loads(row['header'])
    path = location['path'] if location is not None and location['version'] == version else row['source_path']
    placements = [dict(p) for p in db.db.execute('''SELECT version,path,role,action FROM material_placements
        WHERE instance=? AND id=? AND version=? ORDER BY sequence''', (instance, id, version))]
    for placement in placements:
        if placement['role'] == '':
            del placement['role']
    return {'instance': instance, 'id': id, 'version': version, 'type': header['type'], 'title': row['title'],
            'path': path, 'archive': str(db.root / row['archive_path']), 'digest': row['digest'],
            'header': header, 'markdown': utf8(db.captured(row['digest']), row['archive_path']),
            'provenance': json.loads(imported['provenance'] if imported else row['provenance']),
            'placements': placements}


def _selected(snapshot, instance, id, version, expected_map_revision, *, operation):
    map_path, value, by_path, by_id = _material_map(snapshot, instance, legacy_operation=operation)
    compare_revision(value['revision'], expected_map_revision, 'material_map')
    if id not in by_id:
        raise FlowError('material_missing', f'Material {id} has no current location in {instance}', id=id)
    row = by_id[id]
    compare_revision(row['note']['version'], version, f'material/{id}')
    return map_path, value, by_path, row, _check_current(snapshot, instance, row)


def move_material(snapshot, instance, id, version, *, to, role, expected_map_revision):
    map_path, value, by_path, row, stored = _selected(snapshot, instance, id, version, expected_map_revision, operation='move')
    directory, _ = _role(snapshot, instance, role, row['note']['type'])
    path = _target_path(snapshot, instance, directory, to)
    if path == row['path'] and row.get('role') == role:
        raise FlowError('placement_exists', 'Material already has the requested path and role', path=path)
    if path != row['path'] and (path in by_path or snapshot.read_optional(instance, path) is not None):
        raise FlowError('placement_exists', f'Destination already exists: {path}', path=path)
    changed = _replace_row(value, row, {**row, 'path': path, 'role': role})
    if path != row['path']:
        snapshot.save_bytes(instance, path, snapshot.registry.store.captured(stored['digest']))
        snapshot.save_bytes(instance, row['path'], None)
    snapshot.save_bytes(instance, map_path, dump(changed).encode())
    _location(snapshot, instance, row['note'], path, role, 'move')
    return {**row['note'], 'path': path, 'role': role, 'map_revision': changed['revision'], 'digest': stored['digest']}


def rename_material(snapshot, instance, id, version, *, title, expected_map_revision):
    if not isinstance(title, str) or not title.strip() or '\n' in title or '\r' in title:
        raise FlowError('invalid_title', 'Material title must be a nonempty single line')
    _, _, _, row, stored = _selected(snapshot, instance, id, version, expected_map_revision, operation='rename')
    header, body = _parts(snapshot.registry.store.captured(stored['digest']), row['path'], published=True)
    if title.strip() == stored['title']:
        raise FlowError('invalid_title', 'Material already uses the requested title', title=title)
    if heading := _heading(body):
        start, stop, _ = heading
        body = body[:start] + '# ' + title.strip() + body[stop:]
    else:
        body = '# ' + title.strip() + '\n\n' + body
    header.pop('version')
    header['based_on'] = version
    if 'human_accepted' in header:
        header['human_accepted'] = False
    prepared = prepare_placement(snapshot, instance, raw=_markdown(header, body), to=row['path'],
                                 role=row.get('role'), type=header['type'], expected_map_revision=expected_map_revision)
    return apply_placement(snapshot, prepared, action='rename')


def record_lineage(snapshot, instance, *, kind, from_refs, to_refs, reason):
    snapshot.registry.instance(instance)
    snapshot.touch(instance)
    if not isinstance(from_refs, list) or not isinstance(to_refs, list):
        raise FlowError('invalid_lineage', 'Lineage expects lists of exact from and to references')
    shape = {'split': len(from_refs) == 1 and len(to_refs) > 1,
             'merge': len(from_refs) > 1 and len(to_refs) == 1,
             'replacement': len(from_refs) == len(to_refs) == 1}
    if not isinstance(kind, str) or not shape.get(kind) or not isinstance(reason, str) or not reason.strip():
        raise FlowError('invalid_lineage', 'Lineage operation has invalid cardinality or missing reason', kind=kind)
    before, after = [parse_ref(r) for r in from_refs], [parse_ref(r) for r in to_refs]
    selected = before + after
    ids = {ref['id'] for ref in selected}
    if len(ids) != len(selected) or any(ref['kind'] != 'note' for ref in selected):
        raise FlowError('invalid_lineage', 'Lineage connects distinct material identities')
    for ref in selected:
        read_record(snapshot, ref['id'], ref['version'])
    event = {'kind': kind, 'from': before, 'to': after, 'reason': reason, 'instance': instance}
    cursor = snapshot.registry.store.db.execute('INSERT INTO material_lineage(instance,action,event) VALUES (?,?,?)',
                                               (instance, kind, encoded(event)))
    db = snapshot.registry.store
    location = f'archive/lineage/{cursor.lastrowid}.yaml'
    result = {'event': cursor.lastrowid, **event}
    db.stage(db.root, location, None, dump(result).encode())
    return result


def import_materials(snapshot, instance, source_snapshot, source_instance, *, expected_map_revision=None):
    """Import exact snapshots from a local workspace with its current placements."""
    source_store = source_snapshot.registry.store
    store = snapshot.registry.store
    if source_store.root == store.root:
        raise FlowError('invalid_import', 'Select a different local source workspace')
    src_map = _material_map(source_snapshot, source_instance, check_files=False, legacy_operation='import')
    map_path, current, paths, identities = _material_map(snapshot, instance, legacy_operation='import')
    if expected_map_revision is not None:
        compare_revision(current['revision'], expected_map_revision, 'material_map')
    records = source_store.db.execute('''SELECT DISTINCT r.* FROM material_revisions r
        LEFT JOIN material_imports i ON r.id=i.id AND r.version=i.version AND i.instance=?
        WHERE r.instance=? OR i.instance IS NOT NULL ORDER BY r.id,r.version''', (source_instance, source_instance))
    queue = list(records)
    gathered = {}
    while queue:
        row = queue.pop()
        key = row['id'], row['version']
        if key in gathered:
            continue
        header = json.loads(row['header'])
        gathered[key] = row, header
        for relation in header.get('relations', []):
            target = parse_ref(relation['target'])
            if target['kind'] == 'note':
                queue.append(read_record(source_snapshot, target['id'], target['version']))
    copied = 0
    for (id, version), (row, header) in sorted(gathered.items()):
        source_owner = row['instance']
        original = _definition(source_snapshot, source_owner, 'type', header['type'])
        selected = _definition(snapshot, instance, 'type', header['type'])
        if original.value != selected.value:
            raise FlowError('definition_conflict', f'Type definitions differ: {header["type"]}', type=header['type'])
        known = read_record(snapshot, id, version, required=False)
        origin = {'workspace': str(source_store.root), 'instance': source_owner, 'path': row['source_path'],
                  'archive': row['archive_path'], 'digest': row['digest'], 'type_definition': original.source(),
                  'previous': json.loads(row['provenance'])}
        if known is not None:
            if known['digest'] != row['digest']:
                raise FlowError('material_import_conflict', f'Existing bytes differ for material {id}@{version}',
                                id=id, version=version, expected_digest=known['digest'], actual_digest=row['digest'])
        else:
            raw = source_store.captured(row['digest'])
            _store_revision(snapshot, instance, header, raw, row['source_path'], row['title'], origin)
            copied += 1
        store.db.execute('INSERT OR IGNORE INTO material_imports VALUES (?,?,?,?)',
                         (instance, id, version, encoded(origin)))
    # Validate edges after registering every exact version, including dependency targets.
    for row, header in gathered.values():
        for relation in header.get('relations', []):
            id = relation['relation']
            origin = _definition(source_snapshot, row['instance'], 'relation', id)
            chosen = _definition(snapshot, instance, 'relation', id)
            if origin.value != chosen.value:
                raise FlowError('definition_conflict', f'Relation definitions differ: {id}', relation=id)
        _validate_header(snapshot, instance, header)
    changed = deepcopy(current)
    added = 0
    for row in src_map[3].values():
        ref = row['note']
        path = row['path']
        role = row.get('role')
        directory, _ = _role(snapshot, instance, role, ref['type'])
        path = _target_path(snapshot, instance, directory, path)
        if identities.get(ref['id']) == row:
            _check_current(snapshot, instance, row)
            continue
        if path in paths or ref['id'] in identities or snapshot.read_optional(instance, path) is not None:
            raise FlowError('material_import_conflict', f'Current material destination already exists: {path}', path=path)
        stored = read_record(snapshot, ref['id'], ref['version'])
        snapshot.save_bytes(instance, path, store.captured(stored['digest']))
        changed['files'].append(dict(row))
        _location(snapshot, instance, ref, path, role, 'import')
        added += 1
    if added:
        changed['revision'] += 1
        snapshot.save_bytes(instance, map_path, dump(changed).encode())
    return {'instance': instance, 'source': source_instance, 'workspace': str(source_store.root),
            'versions': len(gathered), 'copied': copied, 'placements': added, 'map_revision': changed['revision']}
