"""Installed package snapshots and registered instance configuration."""
from __future__ import annotations

from collections.abc import Iterator
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import re
from typing import TYPE_CHECKING, TypedDict

from .contracts import Data, Owner, Resource
from .errors import FlowError
from .paths import local_path, read_file, utf8
from .yamlio import load

if TYPE_CHECKING:
    from .database import Database


NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]*\Z')
VERSION = re.compile(r'[0-9]+\.[0-9]+\.[0-9]+\Z')
EXACT_DEFINITION = re.compile(r'[^@\s]+@([0-9]+\.[0-9]+\.[0-9]+)\Z')
_EXCLUDED = {'.git', '.flowkit', '__pycache__'}
_SUFFIXES = {'.md', '.yaml', '.yml'}

_TABLES = (
    'CREATE TABLE IF NOT EXISTS packages (id TEXT PRIMARY KEY, digest TEXT NOT NULL,'
    ' manifest BLOB NOT NULL, origin TEXT NOT NULL)',
    'CREATE TABLE IF NOT EXISTS package_files (package TEXT NOT NULL REFERENCES packages(id),'
    ' path TEXT NOT NULL, raw BLOB NOT NULL, PRIMARY KEY (package,path))',
    'CREATE TABLE IF NOT EXISTS instances (id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL,'
    ' config BLOB NOT NULL, digest TEXT NOT NULL)',
    'CREATE TABLE IF NOT EXISTS ontology_definitions (id TEXT NOT NULL, kind TEXT NOT NULL,'
    ' package TEXT NOT NULL REFERENCES packages(id), path TEXT NOT NULL, PRIMARY KEY (id,kind))',
)


class PackageRecord(TypedDict):
    id: str
    manifest: dict[str, Data]
    origin: str
    snapshot: str
    digest: str


class InstanceRecord(TypedDict):
    id: str
    root: str
    path: str
    config: dict[str, Data]
    config_digest: str


class RegistrationResult(InstanceRecord, total=False):
    native_skills: dict[str, Data]


def name(value: Data, label: str = 'name') -> str:
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise FlowError('invalid_name', f'Invalid {label}: {value!r}', field=label, value=value)
    return value


def mapping(value: Data, label: str) -> dict[str, Data]:
    if not isinstance(value, dict):
        raise FlowError('invalid_declaration', f'{label} must be a mapping', field=label)
    return value


def exact(value: Data) -> str:
    if not isinstance(value, str) or value.count('@') != 1:
        raise FlowError('invalid_package_id', f'An exact package ID and version are required: {value!r}', package=value)
    identifier, version = value.split('@')
    name(identifier, 'package ID')
    if not VERSION.fullmatch(version):
        raise FlowError('invalid_package_id', f'Invalid package version: {version!r}', package=value)
    return value


def definition_version(value: str) -> str:
    matched = EXACT_DEFINITION.fullmatch(value)
    if matched is None:
        raise FlowError('invalid_definition_id', f'Expected exact definition ID, got {value!r}', definition=value)
    return matched[1]


def dependencies(value: Data) -> list[str]:
    if not isinstance(value, list):
        raise FlowError('invalid_dependencies', 'dependencies must be a list of exact package keys')
    items = [exact(item) for item in value]
    if len(set(items)) != len(items):
        raise FlowError('invalid_dependencies', 'Dependency keys must be unique', dependencies=items)
    return items


def _walk_error(error: OSError) -> None:
    raise error


def _application_files(manifest: dict) -> set[str]:
    paths = manifest.get('application_files', [])
    if not isinstance(paths, list):
        raise FlowError('invalid_declaration', 'application_files must be a list of app/ paths')
    result = set()
    for value in paths:
        path = local_path(value)
        if (len(path.parts) < 2 or path.parts[0] != 'app' or path.as_posix() != value
                or set(path.parts) & _EXCLUDED):
            raise FlowError('invalid_path', f'Expected a canonical file path in app/: {value}', path=value)
        if value in result:
            raise FlowError('invalid_declaration', f'Duplicate application file: {value}', path=value)
        result.add(value)
    return result


def capture_package(directory: str | Path) -> dict[str, bytes]:
    try:
        root = Path(directory).resolve(strict=True)
        if not root.is_dir():
            raise FileNotFoundError(root)
        captured = {}
        for folder, directories, filenames in os.walk(root, onerror=_walk_error, followlinks=False):
            location = Path(folder)
            directories[:] = sorted(part for part in directories if part not in _EXCLUDED)
            for part in directories:
                if (location / part).is_symlink():
                    raise FlowError('invalid_path', f'Package directory is a symbolic link: {location / part}')
            for filename in sorted(filenames):
                path = location / filename
                if path.suffix not in _SUFFIXES:
                    continue
                relative = path.relative_to(root).as_posix()
                raw = read_file(root, relative)
                utf8(raw, str(path))
                captured[relative] = raw
        if 'extension.yaml' in captured:
            manifest = mapping(load(captured['extension.yaml'], source=str(root / 'extension.yaml')), 'extension.yaml')
            for relative in sorted(_application_files(manifest) - captured.keys()):
                raw = read_file(root, relative)
                utf8(raw, relative)
                captured[relative] = raw
        return captured
    except OSError as exc:
        raise FlowError('source_unavailable', f'Cannot read package directory {directory}: {exc}',
                        path=os.fspath(directory)) from exc


def _package_digest(files: dict[str, bytes]) -> str:
    digest = sha256()
    for path, raw in sorted(files.items()):
        for value in (path.encode('utf-8'), raw):
            digest.update(len(value).to_bytes(8, 'big'))
            digest.update(value)
    return digest.hexdigest()


def instance_location(path: str | Path) -> Path:
    given = Path(path)
    if given.is_dir():
        given = given / 'instance.yaml'
    return given.parent.resolve() / given.name


class Registry:
    @staticmethod
    def initialize(database: Database) -> None:
        from .native_skills import initialize as initialize_native_skills

        for statement in _TABLES:
            database.db.execute(statement)
        initialize_native_skills(database)

    def __init__(self, store: Database, *, candidate_instances: dict[str, tuple[InstanceRecord, bytes]] | None = None) -> None:
        self.store = store
        self.db = store.db
        self._candidate_instances = candidate_instances or {}
        self._parsed_yaml: dict[bytes, Data] = {}
        self._validating_packages: dict[str, tuple[PackageRecord, dict[str, bytes]]] = {}
        self._validating_instances: dict[str, tuple[InstanceRecord, bytes]] = {}

    def parse_yaml(self, raw: bytes, *, source: str) -> Data:
        # A registry belongs to one command view. Exact bytes keep candidates
        # independent, and consumers receive their own mutable value.
        if raw not in self._parsed_yaml:
            value = load(raw, source=source)
            if len(self._parsed_yaml) >= 128:
                return value
            self._parsed_yaml[raw] = value
        return deepcopy(self._parsed_yaml[raw])

    def package(self, key: str) -> PackageRecord:
        key = exact(key)
        if key in self._validating_packages:
            return self._validating_packages[key][0]
        row = self.db.execute('SELECT digest,manifest,origin FROM packages WHERE id=?', (key,)).fetchone()
        if row is None:
            raise FlowError('unknown_package', f'Package is not installed: {key}', package=key)
        return self._package_record(key, row['digest'], row['manifest'], row['origin'])

    def _package_record(self, key: str, digest: str, raw: bytes, origin: str) -> PackageRecord:
        manifest = self.parse_yaml(raw, source=f'{key}/extension.yaml')
        return {'id': key, 'digest': digest, 'manifest': mapping(manifest, 'extension.yaml'),
                'origin': origin, 'snapshot': str(self.store.folder / 'packages' / key)}

    def files(self, key: str) -> dict[str, bytes]:
        self.package(key)
        if key in self._validating_packages:
            return dict(self._validating_packages[key][1])
        return dict(self.db.execute('SELECT path,raw FROM package_files WHERE package=?', (key,)))

    def package_file(self, key: str, path: str) -> bytes:
        key = exact(key)
        path = str(local_path(path))
        pending = self._validating_packages.get(key)
        if pending is not None:
            raw = pending[1].get(path)
        else:
            self.package(key)
            row = self.db.execute('SELECT raw FROM package_files WHERE package=? AND path=?', (key, path)).fetchone()
            raw = row[0] if row is not None else None
        if raw is None:
            raise FlowError('unknown_source', f'Package {key} has no source {path}', package=key, path=path)
        return raw

    def install(self, directory: str | Path, *, files: dict[str, bytes] | None = None) -> PackageRecord:
        root = Path(directory).resolve()
        files = capture_package(root) if files is None else files
        raw = files.get('extension.yaml')
        if not isinstance(raw, bytes):
            raise FlowError('invalid_declaration', 'Package must declare extension.yaml')
        manifest = mapping(load(raw, source=str(root / 'extension.yaml')), 'extension.yaml')
        application = _application_files(manifest)
        if missing := sorted(application - files.keys()):
            raise FlowError('source_unavailable', f'Missing application file: {missing[0]}', path=missing[0])
        for path, data in files.items():
            parsed_path = local_path(path)
            if (parsed_path.as_posix() != path or (parsed_path.suffix not in _SUFFIXES and path not in application)
                    or set(parsed_path.parts) & _EXCLUDED or not isinstance(data, bytes)):
                raise FlowError('invalid_path', f'Invalid captured package file: {path}', path=path)
            utf8(data, path)
        identifier = name(manifest.get('id'), 'package ID')
        version = manifest.get('version')
        if not isinstance(version, str) or not VERSION.fullmatch(version):
            raise FlowError('invalid_package_id', 'extension.yaml version must be a major.minor.patch string', value=version)
        key = f'{identifier}@{version}'
        checksum = _package_digest(files)
        existing = self.db.execute('SELECT digest FROM packages WHERE id=?', (key,)).fetchone()
        if existing is not None:
            if existing[0] != checksum or self.files(key) != files:
                raise FlowError('immutable_package_conflict', f'Package {key} has different immutable contents', package=key)
            return self.package(key)

        for dependency in dependencies(manifest.get('dependencies', [])):
            self.package(dependency)
        candidate = self._package_record(key, checksum, raw, str(root))
        self._validating_packages[key] = (candidate, files)
        try:
            from .definitions import validate_package
            definitions = validate_package(self, candidate)
            self._check_contracts(key, definitions)
        finally:
            del self._validating_packages[key]
        self.db.execute('INSERT INTO packages(id,digest,manifest,origin) VALUES (?,?,?,?)',
                        (key, checksum, raw, str(root)))
        for path, content in sorted(files.items()):
            self.db.execute('INSERT INTO package_files(package,path,raw) VALUES (?,?,?)', (key, path, content))
            self.store.stage(self.store.folder, f'packages/{key}/{path}', None, content)
        # Keep the original index as a contract witness, not a global instruction binding.
        self.db.executemany('INSERT INTO ontology_definitions(id,kind,package,path) VALUES (?,?,?,?) '
                            'ON CONFLICT(id,kind) DO NOTHING',
                            ((exact_id, kind, key, path) for exact_id, kind, path in definitions))
        return candidate

    def instance(self, key: str) -> InstanceRecord:
        key = name(key, 'instance ID')
        if key in self._validating_instances:
            return self._validating_instances[key][0]
        if key in self._candidate_instances:
            return self._candidate_instances[key][0]
        row = self.db.execute('SELECT path,config,digest FROM instances WHERE id=?', (key,)).fetchone()
        if row is None:
            raise FlowError('unknown_instance', f'Instance is not registered: {key}', instance=key)
        return self._instance_record(key, row['path'], row['config'], row['digest'])

    def _instance_record(self, key: str, path: str, raw: bytes, digest: str) -> InstanceRecord:
        config = mapping(self.parse_yaml(raw, source=path), path)
        return {'id': key, 'root': str(Path(path).parent), 'path': path, 'config': config, 'config_digest': digest}

    def instance_bytes(self, key: str) -> bytes:
        if key in self._validating_instances:
            return self._validating_instances[key][1]
        if key in self._candidate_instances:
            return self._candidate_instances[key][1]
        row = self.db.execute('SELECT config FROM instances WHERE id=?', (key,)).fetchone()
        if row is None:
            raise FlowError('unknown_instance', f'Instance is not registered: {key}', instance=key)
        return row[0]

    def instances(self) -> list[InstanceRecord]:
        return [self.instance(row[0]) for row in self.db.execute('SELECT id FROM instances ORDER BY id')]

    def register(self, path: str | Path, *, expected_config: str | None = None,
                 raw: bytes | None = None) -> RegistrationResult:
        from .native_skills import reconcile_registration
        from .state import Snapshot

        location = instance_location(path)
        current = self._read_config(location)
        raw = current if raw is None else raw
        if raw != current:
            raise FlowError('config_changed', f'Configuration changed after input capture: {location}', path=str(location))
        config = mapping(load(raw, source=str(location)), 'instance configuration')
        key = name(config.get('id'), 'instance ID')
        candidate = self._instance_record(key, str(location), raw, sha256(raw).hexdigest())
        previous = self.db.execute('SELECT path,config,digest FROM instances WHERE id=?', (key,)).fetchone()
        if previous is not None:
            if previous['path'] != str(location):
                raise FlowError('instance_conflict', f'Instance {key} is registered at {previous["path"]}',
                                instance=key, registered=previous['path'], requested=str(location))
            if previous['config'] != raw:
                self._expect_config(key, expected_config, previous['digest'])
                old_config = mapping(load(previous['config'], source=str(location)), 'registered config')
                if candidate['config'].get('parent') != old_config.get('parent'):
                    raise FlowError('explicit_move_required', f'Use instance move {key} to change parent',
                                    instance=key, expected_config=previous['digest'])
        elif expected_config is not None:
            self._expect_config(key, expected_config, None)
        claimed = self.db.execute('SELECT id FROM instances WHERE path=?', (str(location),)).fetchone()
        if claimed is not None and claimed[0] != key:
            raise FlowError('instance_conflict', f'{location} is registered as {claimed[0]}', path=str(location))
        if previous is None or previous['config'] != raw:
            self._check_instance(candidate, raw)
        else:
            Snapshot(self).resources(key)

        self.db.execute('SAVEPOINT register_instance')
        try:
            self.db.execute('INSERT INTO instances(id,path,config,digest) VALUES (?,?,?,?) ON CONFLICT(id)'
                            ' DO UPDATE SET config=excluded.config,digest=excluded.digest',
                            (key, str(location), raw, candidate['config_digest']))
            native = reconcile_registration(Snapshot(self), key)
        except BaseException:
            self.db.execute('ROLLBACK TO register_instance')
            self.db.execute('RELEASE register_instance')
            raise
        self.db.execute('RELEASE register_instance')
        return {**candidate, 'native_skills': native} if native is not None else candidate

    def move(self, key: str, *, parent: str | None, expected_config: str) -> InstanceRecord:
        from .yamlio import dump

        previous = self.instance(key)
        self._expect_config(key, expected_config, previous['config_digest'])
        location = Path(previous['path'])
        old = self.instance_bytes(key)
        if self._read_config(location) != old:
            raise FlowError('config_changed', f'Registered configuration file has changed: {location}', path=str(location))
        config = dict(previous['config'])
        if parent is None:
            config.pop('parent', None)
        else:
            config['parent'] = name(parent, 'parent')
        if config == previous['config']:
            return previous
        raw = dump(config).encode('utf-8')
        candidate = self._instance_record(key, str(location), raw, sha256(raw).hexdigest())
        self._check_instance(candidate, raw)
        self.db.execute('UPDATE instances SET config=?,digest=? WHERE id=?', (raw, candidate['config_digest'], key))
        self.store.stage(location.parent, location.name, old, raw)
        return candidate

    @staticmethod
    def _expect_config(key: str, expected: str | None, actual: str | None) -> None:
        if expected is None or expected != actual:
            raise FlowError('stale_config', f'Expected configuration digest differs for {key}', instance=key,
                            expected_config=expected, actual_config=actual)

    @staticmethod
    def _read_config(location: Path) -> bytes:
        try:
            return read_file(location.parent, location.name)
        except OSError as exc:
            raise FlowError('source_unavailable', f'Cannot read configuration {location}: {exc}', path=str(location)) from exc

    def _check_instance(self, candidate: InstanceRecord, raw: bytes) -> None:
        from .definitions import validate_instance
        from .native_skills import validate_configuration

        key, config = candidate['id'], candidate['config']
        self.package(exact(config.get('extension')))
        for dependency in dependencies(config.get('dependencies', [])):
            self.package(dependency)
        if 'parent' in config:
            name(config['parent'], 'parent')
        for alias, target in mapping(config.get('connections', {}), 'connections').items():
            name(alias, 'connection alias')
            name(target, 'connection target')
        self._validating_instances[key] = (candidate, raw)
        try:
            self.route(key)
            validate_instance(self, candidate)
            validate_configuration(self, key, config)
        finally:
            del self._validating_instances[key]

    def route(self, key: str) -> list[str]:
        lineage: list[str] = []
        seen: set[str] = set()
        while key is not None:
            if key in seen:
                raise FlowError('ancestry_cycle', f'Ancestry cycle at {key}', route=[*lineage, key])
            seen.add(key)
            lineage.append(key)
            key = self.instance(key)['config'].get('parent')
        return list(reversed(lineage))

    def connection_hops(self, key: str, aliases: str) -> Iterator[tuple[str, str, str]]:
        for alias in aliases.split('>'):
            name(alias, 'connection alias')
            links = mapping(self.instance(key)['config'].get('connections', {}), 'connections')
            if alias not in links:
                raise FlowError('connection_unbound', f'Connection {alias} is not bound in {key}',
                                owner=key, alias=alias)
            target = links[alias]
            try:
                self.instance(target)
            except FlowError as exc:
                if exc.code != 'unknown_instance':
                    raise
                raise FlowError('connection_target_unknown', f'Connection {key}/{alias} targets unregistered {target}',
                                owner=key, alias=alias, target=target) from exc
            yield key, alias, target
            key = target

    def connected(self, key: str, aliases: str) -> str:
        for _, _, key in self.connection_hops(key, aliases):
            pass
        return key

    def package_scope(self, owner: Owner) -> set[str]:
        if owner.kind == 'package':
            roots = [owner.id]
        else:
            config = self.instance(owner.id)['config']
            roots = [exact(config.get('extension')), *dependencies(config.get('dependencies', []))]
        return self.package_closure(roots)

    def package_closure(self, roots: list[str]) -> set[str]:
        pending = list(roots)
        seen = set()
        while pending:
            key = pending.pop()
            if key not in seen:
                seen.add(key)
                pending.extend(dependencies(self.package(key)['manifest'].get('dependencies', [])))
        return seen

    def require_package(self, key: str, owner: Owner | None) -> None:
        if owner is not None and key not in self.package_scope(owner):
            raise FlowError('undeclared_dependency', f'{owner.id} does not declare access to {key}',
                            owner=owner.id, path=owner.path, package=key)
        self.package(key)

    def declared_definition(self, key: str, kind: str, exact_id: str) -> Resource | None:
        from .resolver import Resolver, section

        path = self.package(key)['manifest'].get('ontology')
        if not path:
            return None
        root = Resolver(self).read(Owner('package', key, path), None)
        table = {'type': 'types', 'relation': 'relations'}[kind]
        if exact_id in mapping(root.value, root.address).get(table, {}):
            return section(root, (table, exact_id))
        return None

    def _check_contracts(self, key, definitions):
        from .schema import data_contract

        seen = set()
        for exact_id, kind, _ in definitions:
            if exact_id in seen:
                raise FlowError('definition_conflict', f'Multiple definitions of {exact_id} in {key}')
            seen.add(exact_id)
            row = self.db.execute('SELECT package,kind FROM ontology_definitions WHERE id=?', (exact_id,)).fetchone()
            if row is None:
                continue
            first = row['package']
            if (first.partition('@')[0] != key.partition('@')[0] or row['kind'] != kind
                    or data_contract(self, kind, self.declared_definition(first, kind, exact_id))
                    != data_contract(self, kind, self.declared_definition(key, kind, exact_id))):
                raise FlowError('definition_conflict', f'{exact_id} conflicts between {first} and {key}',
                                definition=exact_id, providers=[first, key])

    def definition(self, kind: str, exact_id: str, *, owner: Owner) -> Resource:
        definition_version(exact_id)
        primary = owner.id if owner.kind == 'package' else self.instance(owner.id)['config']['extension']
        if (own := self.declared_definition(primary, kind, exact_id)) is not None:
            return own
        row = self.db.execute('SELECT package FROM ontology_definitions WHERE id=? AND kind=?',
                              (exact_id, kind)).fetchone()
        if row is None:
            raise FlowError('unknown_definition', f'Unknown {kind} definition {exact_id}', kind=kind, definition=exact_id)
        family = row['package'].partition('@')[0]
        scope = self.package_scope(owner)
        matches = [item for key in sorted(scope - {primary}) if key.partition('@')[0] == family
                   if (item := self.declared_definition(key, kind, exact_id)) is not None]
        if len(matches) > 1:
            raise FlowError('definition_conflict', f'Ambiguous providers for {exact_id}', definition=exact_id,
                            providers=[item.owner.id for item in matches])
        if not matches:
            self.require_package(row['package'], owner)
            raise FlowError('unknown_definition', f'Missing {kind} definition {exact_id}', definition=exact_id)
        return matches[0]
