"""Command-local project snapshots and typed state documents."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import TypedDict
from urllib.parse import quote
from uuid import uuid4

from .contracts import Data, Owner, Resource, Scope
from .errors import FlowError
from .ownership import WriteClaim, overlaps
from .paths import local_path, read_file
from .registry import Registry, mapping, name
from .schema import validate
from .yamlio import dump, load


class ResourceDeclaration(TypedDict, total=False):
    path: str
    type: str
    schema: str
    workflows: list[str]
    roadmap: str


class DocumentEvidence(TypedDict, total=False):
    id: str
    type: str
    path: str
    digest: str
    error: dict[str, Data]
    exists: bool


@dataclass
class StateDocument:
    id: str
    resource: str
    type: str
    path: str
    value: dict[str, Data]

    def __getitem__(self, key):
        return getattr(self, key)


def positive_revision(value, name='revision') -> int:
    if type(value) is not int or value < 1:
        raise FlowError('invalid_revision', f'{name} must be a positive integer', field=name, value=value)
    return value


def compare_revision(actual, expected, resource: str) -> None:
    positive_revision(actual, f'{resource}.revision')
    positive_revision(expected)
    if actual != expected:
        raise FlowError('stale_revision', f'{resource} is at revision {actual}, expected {expected}',
                        resource=resource, expected_revision=expected, actual_revision=actual)


def _yaml_path(value) -> str:
    path = local_path(value)
    if path.suffix not in {'.yaml', '.yml'}:
        raise FlowError('invalid_resource', f'Resource must be a YAML file: {path}', path=str(path))
    return path.as_posix()


def _workflows(value) -> list[str]:
    if not isinstance(value, list) or not value:
        raise FlowError('invalid_resource', 'Managed resource workflows must be a nonempty list')
    values = [name(entry, 'workflow') for entry in value]
    if len(set(values)) != len(values):
        raise FlowError('invalid_resource', 'Duplicate workflow in resource policy')
    return values


class Snapshot:
    def __init__(self, registry: Registry) -> None:
        self.registry = registry
        self.files: dict[tuple[str, str], bytes | None] = {}
        self.docs: dict[tuple[str, str], StateDocument] = {}
        self.catalog: dict[str, tuple[dict[str, ResourceDeclaration], list[WriteClaim]]] = {}
        self.checked: set[str] = set()
        self.touched: set[str] = set()
        self.definition_reads: dict[str, tuple[dict, bytes]] | None = None
        self._recorded_configs: set[tuple[str, tuple[str, ...]]] = set()

    def remember_definition(self, resource: Resource) -> None:
        if self.definition_reads is not None and resource.address not in self.definition_reads:
            self.definition_reads[resource.address] = (resource.source(), resource.raw)

    def remember_config(self, instance: str, parts: tuple[str, ...] = ()) -> None:
        key = (instance, parts)
        if self.definition_reads is None or key in self._recorded_configs:
            return
        from .resolver import Resolver

        resolver = Resolver(self.registry)
        resource = resolver.read(resolver.instance_owner(instance), None, parts or None)
        self.remember_definition(resource)
        self._recorded_configs.add(key)

    def touch(self, instance: str) -> None:
        self.touched.add(instance)

    def instance_owner(self, key: str) -> Owner:
        instance = self.registry.instance(key)
        origin = Path(instance['path'])
        if origin.is_absolute():
            origin = origin.relative_to(instance['root'])
        return Owner('instance', key, origin.as_posix())

    def config(self, instance: str) -> dict:
        self.touch(instance)
        config = self.registry.instance(instance)['config']
        self.remember_config(instance, ('resources',) if 'resources' in config else ())
        return mapping(config.get('resources', {}), 'resources')

    def read_optional(self, instance: str, path: str) -> bytes | None:
        path = local_path(path).as_posix()
        self.touch(instance)
        key = (instance, path)
        if key not in self.files:
            root = self.registry.instance(instance)['root']
            pending, content = self.registry.store.pending_content(root, path)
            try:
                self.files[key] = content if pending else read_file(root, path)
            except FileNotFoundError:
                self.files[key] = None
            raw = self.files[key]
            if self.definition_reads is not None and raw is not None:
                digest = sha256(raw).hexdigest()
                address = f'instance:{instance}/{quote(path, safe="/")}'
                self.remember_definition(Resource(None, Owner('instance', instance, path), address,
                                                  str(Path(root) / path), str(self.registry.store.snapshot_path(digest)),
                                                  digest, raw))
        return self.files[key]

    def read(self, instance: str, path: str) -> bytes:
        raw = self.read_optional(instance, path)
        if raw is None:
            raise FileNotFoundError(Path(self.registry.instance(instance)['root']) / path)
        return raw

    def save_bytes(self, instance: str, path: str, raw: bytes | None) -> None:
        path = local_path(path).as_posix()
        old = self.read_optional(instance, path)
        self.registry.store.stage(self.registry.instance(instance)['root'], path, old, raw)
        self.files[(instance, path)] = raw

    def state_index(self, instance: str) -> tuple[str | None, dict]:
        config = self.config(instance)
        location = config.get('state_index')
        if location is None:
            return None, {'states': {}}
        path = _yaml_path(location)
        raw = self.read_optional(instance, path)
        if raw is None:
            return path, {'states': {}}
        value = mapping(load(raw, source=path), 'state index')
        positive_revision(value.get('revision'), 'state_index.revision')
        if set(value) != {'revision', 'states'}:
            raise FlowError('invalid_resource', f'Invalid dynamic state index: {path}', path=path)
        mapping(value['states'], 'state index states')
        return path, value

    def resources(self, instance: str) -> dict[str, ResourceDeclaration]:
        declarations, claims = self._resource_catalog(instance)
        if instance not in self.checked:
            self._check_claims(instance, claims)
            self.checked.add(instance)
        return declarations

    def write_claims(self, instance: str) -> list[WriteClaim]:
        return self._resource_catalog(instance)[1]

    def _check_claims(self, instance: str, claims: list[WriteClaim]) -> None:
        # Ownership checks inspect other registrations without making them sources
        # of the active project's subject data.
        peers = Snapshot(self.registry)
        for record in self.registry.instances():
            peer = record['id']
            if peer == instance:
                continue
            relevant = [claim for claim in claims if overlaps(claim.path, Path(record['root']))]
            if relevant:
                for other in peers.write_claims(peer):
                    for claim in relevant:
                        claim.check(other)

    def _resource_catalog(self, instance: str, proposed_index: dict | None = None
                          ) -> tuple[dict[str, ResourceDeclaration], list[WriteClaim]]:
        self.touch(instance)
        if proposed_index is None and instance in self.catalog:
            return self.catalog[instance]
        record = self.registry.instance(instance)
        root = Path(record['root'])
        config = self.config(instance)
        static = mapping(config.get('states', {}), 'states')
        planned = mapping(config.get('roadmaps', {}), 'roadmaps')
        claims = [WriteClaim(instance, 'config', Path(record['path']))]

        def claim(resource: str, path: str, *, directory: bool = False,
                  state_type: str | None = None) -> None:
            candidate = WriteClaim(instance, resource, root / path, directory, state_type)
            for existing in claims:
                candidate.check(existing)
            claims.append(candidate)

        for field in ('material_map', 'state_index'):
            if field in config:
                claim(field, _yaml_path(config[field]))
        declarations = {}
        if 'work_tree' in config:
            path = _yaml_path(config['work_tree'])
            claim('works/tree', path)
            work_path = root / path
            for record in self.registry.instances():
                owner = Path(record['root'])
                if not overlaps(work_path, owner):
                    continue
                locations = self.registry.store.db.execute(
                    'SELECT path FROM material_locations WHERE instance=?', (record['id'],))
                for placed in locations:
                    claims[-1].check(WriteClaim(record['id'], 'material', owner / local_path(placed['path'])))
            declarations['works/tree'] = {'path': path, 'type': 'work_tree'}
        for state_type, definition in mapping(config.get('state_types', {}), 'state types').items():
            name(state_type, 'state type')
            directory = local_path(mapping(definition, f'state type {state_type}').get('directory'))
            claim(f'state_types/{state_type}', directory.as_posix(), directory=True, state_type=state_type)

        def add(group: str, records: dict, *, dynamic: bool = False) -> None:
            for id, definition in records.items():
                name(id, f'{group} ID')
                key = f'{group}/{id}'
                declaration = dict(mapping(definition, key))
                path = _yaml_path(declaration.get('path'))
                declaration['path'] = path
                if group == 'states':
                    name(declaration.get('type'), 'state type')
                    if 'workflows' in declaration:
                        _workflows(declaration['workflows'])
                    if 'roadmap' in declaration and declaration['roadmap'] not in planned:
                        raise FlowError('unknown_roadmap', f'Unknown roadmap: {declaration["roadmap"]}')
                claim(key, path, state_type=declaration.get('type') if dynamic else None)
                declarations[key] = declaration

        add('states', static)
        add('roadmaps', planned)
        index = proposed_index if proposed_index is not None else self.state_index(instance)[1]
        dynamic = index['states']
        repeated = sorted(static.keys() & dynamic.keys())
        if repeated:
            raise FlowError('invalid_resource', 'State IDs collide in static and dynamic resources', states=repeated)
        add('states', dynamic, dynamic=True)
        result = declarations, claims
        if proposed_index is None:
            self.catalog[instance] = result
        return result

    def document(self, instance: str, resource: str) -> StateDocument:
        key = instance, resource
        if key not in self.docs:
            declaration = self.resources(instance).get(resource)
            if declaration is None:
                raise FlowError('unknown_resource', f'Unknown resource: {instance}/{resource}', resource=resource)
            path = declaration['path']
            try:
                raw = self.read(instance, path)
            except FileNotFoundError as exc:
                raise FlowError('resource_missing', f'Missing declared file: {instance}/{path}',
                                resource=resource, path=path) from exc
            value = mapping(load(raw, source=path), resource)
            if resource != 'works/tree':
                positive_revision(value.get('revision'), f'{resource}.revision')
            self.validate(instance, declaration, value)
            doc = StateDocument(resource.split('/', 1)[1], resource, declaration.get('type', 'roadmap'), path, value)
            self.docs[key] = doc
        return self.docs[key]

    def validate(self, instance: str, declaration: ResourceDeclaration, value: dict) -> None:
        if schema := declaration.get('schema'):
            validate(value, schema, self.instance_owner(instance), Scope(instance, instance), self)

    def save(self, instance: str, document: StateDocument, value: dict[str, Data]) -> None:
        self.validate(instance, self.resources(instance)[document.resource], value)
        self.save_bytes(instance, document.path, dump(value).encode('utf-8'))
        document.value = value

    def dynamic(self, instance: str, state_type: str, workflow: str) -> tuple[StateDocument, ResourceDeclaration]:
        config = self.config(instance)
        declarations = mapping(config.get('state_types', {}), 'state types')
        declaration = declarations.get(state_type)
        if declaration is None:
            raise FlowError('unknown_state_type', f'Unknown dynamic state type: {state_type}', type=state_type)
        definition = mapping(declaration, f'state type {state_type}')
        allowed = _workflows(definition.get('workflows'))
        if workflow not in allowed:
            raise FlowError('workflow_not_allowed', f'Workflow {workflow} is not allowed for {state_type}', workflows=allowed)
        directory = local_path(definition.get('directory'))
        state_id = uuid4().hex
        path = (directory / f'{state_id}.yaml').as_posix()
        descriptor: ResourceDeclaration = {'type': state_type, 'path': path, 'workflows': allowed}
        for field in ('schema', 'roadmap'):
            if field in definition:
                descriptor[field] = definition[field]
        key = f'states/{state_id}'
        return StateDocument(state_id, key, state_type, path, {}), descriptor

    def install_dynamic(self, instance: str, document: StateDocument, declaration: ResourceDeclaration) -> None:
        path, current = self.state_index(instance)
        if path is None:
            raise FlowError('invalid_resource', 'Dynamic states require resources.state_index', instance=instance)
        entries = deepcopy(current['states'])
        resources = self.resources(instance)
        if document.resource in resources:
            raise FlowError('state_exists', f'Dynamic state ID or path already exists: {document.id}')
        entries[document.id] = dict(declaration)
        index = {'revision': current.get('revision', 0) + 1, 'states': entries}
        catalog = self._resource_catalog(instance, index)
        self._check_claims(instance, catalog[1])
        if self.read_optional(instance, document.path) is not None:
            raise FlowError('state_exists', f'Dynamic state ID or path already exists: {document.id}')
        self.save_bytes(instance, path, dump(index).encode())
        self.catalog[instance] = catalog
        self.checked.add(instance)
        self.docs[(instance, document.resource)] = document

    def select(self, instance: str, work: str, state_id: str | None = None) -> StateDocument:
        if state_id is not None:
            candidates = [f'states/{state_id}']
        else:
            candidates = [k for k, r in self.resources(instance).items()
                          if k.startswith('states/') and 'workflows' in r]
        matches = []
        for key in candidates:
            doc = self.document(instance, key)
            subject = doc.value.get('work')
            if isinstance(subject, dict) and subject.get('id') == work:
                matches.append(doc)
        if not matches:
            raise FlowError('unknown_work', f'Unknown work {work} in {instance}', work=work, state=state_id)
        if len(matches) > 1:
            raise FlowError('ambiguous_work', f'Select a state for work {work}', work=work,
                            states=[match.id for match in matches])
        return matches[0]

    def history(self, instance: str, *, include_map=True) -> dict[str, DocumentEvidence]:
        state = self.config(instance)
        documents = {}
        try:
            declarations = dict(self.resources(instance))
        except FlowError as exc:
            # A damaged index must not hide the declared static state and roadmap bytes.
            declarations = {f'{group}/{key}': entry for group in ('states', 'roadmaps')
                            for key, entry in state.get(group, {}).items()}
            documents['resource_catalog'] = {'id': 'resource_catalog', 'type': 'resource_catalog',
                                             'path': self.instance_owner(instance).path, 'error': exc.as_dict()}
        for key in ('material_map', 'state_index'):
            if (key != 'material_map' or include_map) and (path := state.get(key)):
                declarations[key] = {'type': key, 'path': path}
        if (path := state.get('work_tree')) is not None:
            declarations['works/tree'] = {'type': 'work_tree', 'path': path}
        for key, desc in declarations.items():
            path = desc['path']
            record: DocumentEvidence = {'id': key.split('/', 1)[-1], 'path': path,
                                        'type': desc.get('type', 'roadmap')}
            try:
                raw = self.read_optional(instance, path)
                if key == 'works/tree' and raw is None:
                    record['exists'] = False
                elif raw is None:
                    record['error'] = {'code': 'resource_missing', 'message': f'Declared file does not exist: {path}'}
                else:
                    record['digest'] = self.registry.store.snapshot(raw)
            except (OSError, FlowError) as exc:
                record['error'] = {'code': 'resource_unreadable', 'message': str(exc)}
            documents[key] = record
        return documents


def _document_output(snapshot, instance, doc):
    managed = 'workflows' in snapshot.resources(instance)[doc.resource]
    output = {'instance': instance, 'state': doc.id, 'type': doc.type, 'path': doc.path,
              'revision': doc.value['revision'], 'value': deepcopy(doc.value), 'managed': managed}
    work = doc.value.get('work')
    if managed and isinstance(work, dict) and isinstance(work.get('id'), str):
        from .work import _saved

        summary = {'id': work['id']}
        try:
            _, _, _, _, status_field = _saved(snapshot, instance, work['id'], doc.id)
        except FlowError:
            # Keep the state readable when its saved workflow binding needs repair.
            pass
        else:
            summary['status'] = work[status_field]
        output['work_summary'] = summary
    return output


def get_state(snapshot: Snapshot, instance: str, state_id: str | None = None) -> dict:
    resources = snapshot.resources(instance)
    types = mapping(snapshot.config(instance).get('state_types', {}), 'state types')
    state_types = {key: _workflows(declaration['workflows']) for key, declaration in types.items()}
    states = [key for key in resources if key.startswith('states/')]
    if state_id is not None or len(states) == 1:
        key = f'states/{state_id}' if state_id is not None else states[0]
        doc = snapshot.document(instance, key)
        return {**_document_output(snapshot, instance, doc),
                'workflows': list(resources[key].get('workflows', [])), 'state_types': state_types}
    documents = [snapshot.document(instance, key) for key in states]
    return {'instance': instance, 'state_types': state_types, 'states': [
        {'id': doc.id, 'type': doc.type, 'path': doc.path, 'revision': doc.value['revision'],
         'workflows': list(resources[doc.resource].get('workflows', [])),
         'command': f'flowkit state {instance} --state {doc.id}'} for doc in documents]}


def replace_state(snapshot: Snapshot, instance: str, state_id: str, *, revision: int, value: dict) -> dict:
    doc = snapshot.document(instance, f'states/{state_id}')
    if 'workflows' in snapshot.resources(instance)[doc.resource]:
        raise FlowError('managed_state', f'{state_id} must be changed through work operations', state=state_id,
                        command=f'flowkit work list {instance}')
    compare_revision(doc.value['revision'], revision, doc.resource)
    replacement = deepcopy(mapping(value, 'replacement state'))
    replacement['revision'] = revision + 1
    snapshot.save(instance, doc, replacement)
    return _document_output(snapshot, instance, doc)
