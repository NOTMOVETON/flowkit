"""Read-only validation of retired types, never a provider for publication."""
from __future__ import annotations

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError
from referencing import Registry
from referencing.exceptions import Unresolvable

from .database import digest
from .errors import FlowError
from .paths import local_path
from .registry import mapping
from .yamlio import load


class ArchiveContracts:
    def __init__(self, snapshot, instance, placements):
        self.snapshot = snapshot
        self.placements = placements
        self.types, self.relations, self.unplaced = {}, {}, {}
        manifest = snapshot.registry.instance(instance)['config']
        if 'archive_contracts' not in manifest:
            return
        source = mapping(manifest['archive_contracts'], 'archive_contracts')
        path = local_path(source.get('path')).as_posix()
        raw = snapshot.read(instance, path)
        if digest(raw) != source.get('digest'):
            raise FlowError('source_changed', f'Archive contracts changed: {path}', path=path)
        data = mapping(load(raw, source=path), path)
        self.unplaced = mapping(data.get('unplaced', {}), 'unplaced')
        self.relations = mapping(data.get('relations'), 'relations')
        scope = snapshot.registry.package_scope(snapshot.instance_owner(instance))
        for kind, schema in mapping(data.get('types'), 'types').items():
            if any(snapshot.registry.declared_definition(key, 'type', kind) for key in scope):
                continue  # Installed data contracts always take precedence.
            try:
                Draft202012Validator.check_schema(schema)
            except SchemaError as exc:
                raise FlowError('invalid_schema', f'{path}: {exc.message}', path=path) from exc
            self.types[kind] = Draft202012Validator(schema, registry=Registry(),
                                                    format_checker=FormatChecker(formats=['uuid']))

    def covers(self, header):
        if header['type'] not in self.types:
            return False
        identifier, version = header['id'], header['version']
        if identifier in self.placements:
            return version < self.placements[identifier]['note']['version']
        expected = self.unplaced.get(f'{identifier}@{version}')
        if not expected:
            return False
        from .materials import read_record
        return read_record(self.snapshot, identifier, version)['digest'] == expected

    def validate(self, header):
        try:
            error = next(self.types[header['type']].iter_errors(header), None)
        except (Unresolvable, RecursionError) as exc:
            raise FlowError('invalid_schema_reference', 'Archive schemas must be self-contained') from exc
        if error:
            raise FlowError('schema_validation', error.message, id=header['id'], version=header['version'])
