"""Plan and project explicitly selected skills into a local agent's catalog."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
from typing import TYPE_CHECKING

from .assembly import assemble, select_occurrence
from .contracts import Data, Scope
from .errors import FlowError
from .occurrence import effective_view, select_definition, skill_source
from .paths import local_path, read_file, utf8
from .protected import overlaps, protected_paths
from .registry import exact, mapping, name
from .resolver import Resolver, markdown
from .yamlio import dump

if TYPE_CHECKING:
    from .database import Database
    from .registry import Registry
    from .state import Snapshot


_DEFAULT_DIRECTORY = '.agents/skills'
_NATIVE_NAME = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*\Z')


def initialize(store: Database) -> None:
    store.db.execute('''CREATE TABLE IF NOT EXISTS native_skill_files (
        instance TEXT NOT NULL REFERENCES instances(id),
        path TEXT NOT NULL,
        location TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        digest TEXT NOT NULL,
        PRIMARY KEY(instance,path)
    )''')


def _digest(raw: bytes | None) -> str | None:
    return sha256(raw).hexdigest() if raw is not None else None


@dataclass(frozen=True)
class Policy:
    directory: str | None
    entries: dict[str, dict[str, Data]]


def _policy(raw: Data, source: str) -> Policy:
    value = mapping(raw, source)
    extras = sorted(value.keys() - {'directory', 'entries'})
    if extras:
        raise FlowError('invalid_native_skill_policy', f'Unknown field {extras[0]} in {source}', source=source)
    directory = local_path(value['directory']).as_posix() if 'directory' in value else None
    entries = mapping(value.get('entries', {}), f'{source}.entries')
    for alias, item in entries.items():
        if len(alias) > 64 or _NATIVE_NAME.fullmatch(alias) is None:
            raise FlowError('invalid_native_skill_policy', f'Invalid native skill name: {alias}', name=alias, source=source)
        rule = mapping(item, f'{source}.entries.{alias}')
        if set(rule) == {'enabled'} and rule['enabled'] is False:
            continue
        if set(rule) not in ({'skill'}, {'package', 'skill'}):
            raise FlowError('invalid_native_skill_policy', f'Expected a skill, package plus skill, or enabled: false for {alias}',
                            name=alias, source=source)
        selection = rule['skill']
        if not isinstance(selection, str) or not selection.strip():
            raise FlowError('invalid_native_skill_policy', f'Missing skill selection for {alias}', name=alias, source=source)
        if 'package' in rule:
            exact(rule['package'])
            name(selection, 'package skill definition')
    return Policy(directory, entries)


def _declared_policies(config: dict[str, Data]):
    if 'native_skills' in config:
        yield 'native_skills', config['native_skills']
    space = mapping(config.get('space', {}), 'space')
    if 'native_skills' in space:
        yield 'space.native_skills', space['native_skills']


def validate_configuration(registry: Registry, instance: str, config: dict[str, Data]) -> None:
    resolver = Resolver(registry)
    for field, raw in _declared_policies(config):
        source = f'{instance}/{field}'
        policy = _policy(raw, source)
        for rule in policy.entries.values():
            if 'package' in rule:
                registry.require_package(rule['package'], resolver.instance_owner(instance))


@dataclass(frozen=True)
class Choice:
    rule: dict[str, Data]
    owner: str
    field: str

    def evidence(self, registry: Registry, alias: str) -> dict[str, Data]:
        return {
            'instance': self.owner,
            'path': registry.instance(self.owner)['path'],
            'field': f'{self.field}.entries.{alias}',
            'rule': self.rule,
        }


def _effective(registry: Registry, instance: str) -> tuple[str, dict[str, Choice], list[dict[str, Data]]]:
    route = registry.route(instance)
    definitions = []
    entries: dict[str, Choice] = {}
    directory = _DEFAULT_DIRECTORY
    for ancestor in route:
        config = registry.instance(ancestor)['config']
        if ancestor == instance:
            field, container = 'native_skills', config
        else:
            field, container = 'space.native_skills', mapping(config.get('space', {}), 'space')
        if 'native_skills' not in container:
            continue
        policy = _policy(container['native_skills'], f'{ancestor}/{field}')
        definitions.append({'instance': ancestor, 'field': field, 'policy': container['native_skills']})
        if policy.directory is not None:
            directory = policy.directory
        for alias, rule in policy.entries.items():
            if 'enabled' in rule:
                entries.pop(alias, None)
            else:
                entries[alias] = Choice(rule, ancestor, field)
    return directory, entries, definitions


def _wrapper(snapshot: Snapshot, instance: str, alias: str, choice: Choice) -> tuple[bytes, dict[str, Data]]:
    registry = snapshot.registry
    resolver = Resolver(registry)
    source = choice.evidence(registry, alias)
    selection = choice.rule['skill']
    arguments = ['flowkit', '--workspace', str(registry.store.root)]
    try:
        if 'package' in choice.rule:
            package = choice.rule['package']
            for owner in dict.fromkeys((choice.owner, instance)):
                registry.require_package(package, resolver.instance_owner(owner))
            occurrence = select_definition(registry, package, selection, None)
            full = effective_view(occurrence, 'full')
            scope = Scope(occurrence=occurrence)
            assemble(full, scope, snapshot)
            package_arg, _, file_arg = full.address.partition('/')
            arguments.extend(('instructions', package_arg, file_arg))
            source['selection'] = {'package': package, 'definition': selection, 'address': full.address}
            session = ''
        else:
            occurrence = select_occurrence(instance, selection, snapshot)
            scope = Scope(project=instance, instance=occurrence.instance, occurrence=occurrence)
            arguments.extend(('skill', 'instructions', instance, occurrence.path))
            source['selection'] = occurrence.selection(instance)
            session = (
                f"\nTo record this reading, open a project session with "
                f"`{shlex.join([*arguments[:3], 'session', 'open', instance])}`, "
                "then add `--session KEY` using the returned key.\n"
            )
        resource = skill_source(occurrence, scope, snapshot)
        header = mapping(markdown(utf8(resource.raw, resource.address), resource.address).get('frontmatter'),
                         f'{resource.address} frontmatter')
        metadata = {'name': alias, 'description': header['description']}
    except FlowError as exc:
        details = {**exc.details, 'native_name': alias, 'instance': instance, 'policy_source': source}
        raise FlowError(exc.code, f'Cannot select native skill {alias} for {instance}: {exc.message}', **details) from exc
    source['metadata'] = resource.source()
    text = (
        f"---\n{dump(metadata)}---\n\n"
        "Read the full FlowKit instruction before carrying out the assignment.\n\n"
        f"```bash\n{shlex.join(arguments)}\n```\n"
        f"{session}"
    )
    return text.encode('utf-8'), source


def _has_sibling_files(root: str, relative: str) -> bool:
    """Check whether an existing confined skill directory has user contents."""
    parts = local_path(relative).parts[:-1]
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(root, flags)
    try:
        for component in parts:
            child = os.open(component, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return bool(os.listdir(descriptor))
    except FileNotFoundError:
        return False
    finally:
        os.close(descriptor)


@dataclass
class Entry:
    instance: str
    root: str
    alias: str
    path: str
    desired: bytes | None
    source: dict[str, Data] | None
    expected_digest: str | None
    current: bytes | None = None
    conflict: str | None = None
    shared_with: str | None = None

    @property
    def location(self) -> str:
        return str(Path(self.root) / self.path)

    def action(self) -> str:
        if self.desired is None:
            return 'remove'
        if self.expected_digest is None:
            return 'create'
        return 'keep' if _digest(self.desired) == self.expected_digest else 'update'

    def inspect(self, protected: set[Path], owned_locations: dict[str, str]) -> None:
        location = Path(self.location)
        if any(overlaps(location, resource) for resource in protected):
            self.conflict = 'native path overlaps a protected project resource'
            return
        other = owned_locations.get(self.location)
        if other is not None and other != self.instance:
            self.conflict = 'native path belongs to a different registered instance'
            self.shared_with = other
            return
        try:
            if Path(self.root).resolve(strict=True) != Path(self.root):
                self.conflict = 'registered root no longer resolves to its original directory'
                return
            try:
                self.current = read_file(self.root, self.path)
            except FileNotFoundError:
                self.current = None
            if self.expected_digest is None:
                if self.current is not None or _has_sibling_files(self.root, self.path):
                    self.conflict = 'native skill path or directory has user-owned files'
            elif _digest(self.current) != self.expected_digest:
                self.conflict = 'managed native skill bytes changed or disappeared'
        except (OSError, FlowError) as exc:
            self.conflict = f'cannot inspect native skill within the owner root: {exc}'

    def describe(self) -> dict[str, Data]:
        details = {
            'instance': self.instance, 'name': self.alias, 'path': self.path, 'action': self.action(),
            'source': self.source, 'expected_digest': self.expected_digest,
            'actual_digest': _digest(self.current), 'desired_digest': _digest(self.desired),
        }
        if self.conflict is not None:
            details['conflict'] = self.conflict
            details['location'] = self.location
        if self.shared_with is not None:
            details['shared_with'] = self.shared_with
        return details


@dataclass(frozen=True)
class Plan:
    root: str | None
    recursive: bool
    instances: list[str]
    entries: list[Entry]
    policies: dict[str, Data]

    def response(self) -> dict[str, Data]:
        entries = [entry.describe() for entry in self.entries]
        public = {'instance': self.root, 'recursive': self.recursive, 'instances': self.instances,
                  'applicable': not any(entry.conflict for entry in self.entries), 'entries': entries}
        canonical = json.dumps({**public, 'policies': self.policies}, sort_keys=True, ensure_ascii=False,
                               separators=(',', ':'), allow_nan=False).encode('utf-8')
        return {**public, 'plan_digest': _digest(canonical)}

    def apply(self, store: Database) -> None:
        conflicts = [entry.describe() for entry in self.entries if entry.conflict is not None]
        if conflicts:
            raise FlowError('native_skill_conflict', 'Local skill projection conflicts with the selected plan',
                            conflicts=conflicts, paths=[row['location'] for row in conflicts])
        for entry in self.entries:
            action = entry.action()
            if action == 'keep':
                continue
            store.stage(entry.root, entry.path, entry.current, entry.desired)
            if action == 'remove':
                store.db.execute('DELETE FROM native_skill_files WHERE instance=? AND path=?',
                                 (entry.instance, entry.path))
            else:
                store.db.execute('''INSERT INTO native_skill_files(instance,path,location,name,digest)
                                    VALUES (?,?,?,?,?) ON CONFLICT(instance,path)
                                    DO UPDATE SET name=excluded.name,digest=excluded.digest''',
                                 (entry.instance, entry.path, entry.location, entry.alias, _digest(entry.desired)))


def _owned(store: Database) -> list:
    present = store.db.execute("SELECT 1 FROM sqlite_schema WHERE name='native_skill_files'").fetchone()
    if present is None:
        return []
    return list(store.db.execute('SELECT instance,path,location,name,digest FROM native_skill_files'))


def _entry_key(directory: str, alias: str) -> str:
    return str(PurePosixPath(directory, alias, 'SKILL.md'))


def plan(snapshot: Snapshot, instance: str, *, recursive: bool = False) -> Plan:
    registry = snapshot.registry
    registry.instance(instance)
    selected = [instance]
    if recursive:
        selected = sorted(row['id'] for row in registry.instances() if instance in registry.route(row['id']))
    return _plan_instances(snapshot, selected, root=instance, recursive=recursive)


def plan_instances(snapshot: Snapshot, instances: list[str]) -> Plan:
    return _plan_instances(snapshot, instances)


def _plan_instances(snapshot: Snapshot, selected: list[str], *, root: str | None = None,
                    recursive: bool = False) -> Plan:
    registry = snapshot.registry
    owned = _owned(registry.store)
    claimed = {row['location']: row['instance'] for row in owned}
    entries = []
    policies = {}
    locations: dict[str, Entry] = {}
    for key in selected:
        record = registry.instance(key)
        directory_root = record['root']
        directory, choices, policies[key] = _effective(registry, key)
        current = {row['path']: row for row in owned if row['instance'] == key}
        desired = {_entry_key(directory, alias): (alias, choice) for alias, choice in choices.items()}
        if not current and not desired:
            continue
        snapshot.touch(key)
        paths = sorted(current.keys() | desired.keys())
        protected = protected_paths(snapshot, [Path(directory_root) / path for path in paths], include_native=False)
        for path in paths:
            old = current.get(path)
            alias, raw, source = (old['name'], None, None) if path not in desired else _desired(snapshot, key, desired[path])
            entry = Entry(key, directory_root, alias, path, raw, source, old['digest'] if old is not None else None)
            entry.inspect(protected, claimed)
            if entry.location in locations:
                entry.conflict = 'several selected instances claim the same physical native path'
                prior = locations[entry.location]
                entry.shared_with = prior.instance
                prior.conflict, prior.shared_with = entry.conflict, key
            locations[entry.location] = entry
            entries.append(entry)
    return Plan(root, recursive, selected, entries, policies)


def _desired(snapshot: Snapshot, instance: str, declaration: tuple[str, Choice]) -> tuple:
    alias, choice = declaration
    raw, source = _wrapper(snapshot, instance, alias, choice)
    return alias, raw, source


def preview(snapshot: Snapshot, instance: str, *, recursive: bool = False) -> dict[str, Data]:
    return plan(snapshot, instance, recursive=recursive).response()


def reconcile_registration(snapshot: Snapshot, instance: str) -> dict[str, Data] | None:
    prepared = plan(snapshot, instance)
    if not prepared.entries:
        return None
    initialize(snapshot.registry.store)
    prepared.apply(snapshot.registry.store)
    return prepared.response()


def sync(snapshot: Snapshot, instance: str, *, expected_plan: str, recursive: bool = False) -> dict[str, Data]:
    prepared = plan(snapshot, instance, recursive=recursive)
    details = prepared.response()
    if details['plan_digest'] != expected_plan:
        raise FlowError('stale_native_skill_plan', 'The native skill plan has changed. Preview it again.',
                        instance=instance, recursive=recursive, expected_plan=expected_plan,
                        plan_digest=details['plan_digest'])
    if prepared.entries:
        initialize(snapshot.registry.store)
        prepared.apply(snapshot.registry.store)
    return details
