"""Resolve a resource within the roots named by an instruction declaration."""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
from pathlib import Path, PurePosixPath
import re
from typing import TYPE_CHECKING
from urllib.parse import quote, unquote

from .contracts import Data, Owner, Resource, Scope
from .errors import FlowError
from .paths import local_path, utf8
from .registry import Registry, exact, mapping
from .yamlio import load

if TYPE_CHECKING:
    from .state import Snapshot


_INVALID_PERCENT = re.compile(r'%(?![0-9a-fA-F]{2})')
_INVALID_ESCAPE = re.compile(r'~(?![01])')
_ARRAY_INDEX = re.compile(r'0|[1-9][0-9]*')


def decode(value: str, label: str) -> str:
    if _INVALID_PERCENT.search(value):
        raise FlowError('invalid_address', f'Invalid percent escape in {label}: {value!r}', value=value)
    try:
        return unquote(value, errors='strict')
    except UnicodeError as exc:
        raise FlowError('invalid_address', f'Invalid UTF-8 escape in {label}: {value!r}', value=value) from exc


def pointer(fragment: str, *, uri: bool = True) -> tuple[str, ...]:
    decoded = decode(fragment, 'selector') if uri else fragment
    if not decoded:
        return ()
    if not decoded.startswith('/') or _INVALID_ESCAPE.search(decoded):
        raise FlowError('invalid_pointer', f'Invalid JSON Pointer: {fragment}', pointer=fragment)
    return tuple(part.replace('~1', '/').replace('~0', '~') for part in decoded[1:].split('/'))


def selector(parts: tuple[str, ...]) -> str:
    return ''.join('/' + quote(part.replace('~', '~0').replace('/', '~1'), safe='~') for part in parts)


def select(value: Data, parts: tuple[str, ...], address: str) -> Data:
    for key in parts:
        if isinstance(value, dict):
            if key not in value:
                raise FlowError('invalid_pointer', f'Missing key {key!r} in {address}', address=address, segment=key)
            value = value[key]
        elif isinstance(value, list):
            if not _ARRAY_INDEX.fullmatch(key):
                raise FlowError('invalid_pointer', f'Expected an array index in {address}', address=address, segment=key)
            if len(key) > len(str(len(value))) or int(key) >= len(value):
                raise FlowError('invalid_pointer', f'Array index is out of range in {address}', address=address, segment=key)
            value = value[int(key)]
        else:
            raise FlowError('invalid_pointer', f'Cannot select {key!r} in a scalar at {address}', address=address, segment=key)
    return value


def relative_path(declaration: str, target: str) -> str:
    if (not isinstance(target, str) or not target or target.startswith('/') or '\\' in target
            or '\x00' in target):
        raise FlowError('invalid_path', f'Invalid relative source path: {target!r}', path=target)
    parts = list(PurePosixPath(declaration).parent.parts)
    for part in PurePosixPath(target).parts:
        if part == '..':
            if not parts:
                raise FlowError('invalid_path', f'Path must stay within its owner: {target!r}', path=target)
            parts.pop()
        else:
            parts.append(part)
    return str(local_path('/'.join(parts)))


def markdown(text: str, address: str) -> dict[str, Data]:
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip('\r\n') != '---':
        return {'body': text}
    for index, line in enumerate(lines[1:], 1):
        if line.rstrip('\r\n') == '---':
            head = mapping(load(''.join(lines[1:index]), source=address), f'Frontmatter of {address}')
            return {'frontmatter': head, 'body': ''.join(lines[index+1:])}
    raise FlowError('invalid_frontmatter', f'Unclosed Markdown frontmatter in {address}', address=address)


def source_record(resource: Resource) -> dict[str, Data]:
    return resource.source()


def section(resource: Resource, parts: tuple[str, ...]) -> Resource:
    address, separator, previous = resource.address.partition('#')
    canonical = address + '#' + selector((*pointer(previous), *parts) if separator else parts)
    return replace(resource, value=select(resource.value, parts, canonical), address=canonical)


class Resolver:
    def __init__(self, registry: Registry) -> None:
        self.registry = registry

    def instance_owner(self, instance: str | None, path: str | None = None) -> Owner:
        if instance is None:
            raise FlowError('missing_scope', 'This address requires a selected instance')
        if path is None:
            path = Path(self.registry.instance(instance)['path']).name
        return Owner('instance', instance, str(local_path(path)))

    def context(self, instance: str | None, view: str, snapshot: Snapshot | None) -> Resource | None:
        owner = self.instance_owner(instance)
        manifest = self.read(owner, snapshot)
        extension = self.registry.instance(owner.id)['config']['extension']
        path = ('context', 'views', view)
        for root in (owner, Owner('package', extension, 'extension.yaml')):
            resource = manifest if root == owner else self.read(root, snapshot)
            contexts = mapping(mapping(resource.value, root.path).get('context', {}), 'context')
            if view in mapping(contexts.get('views', {}), 'context.views'):
                return section(resource, path)
        return None

    def session_core(self, project: str) -> str:
        def has_process(key: str) -> bool:
            return key.startswith('core@') and 'process' in self.registry.package(key)['manifest']

        owner = self.instance_owner(project)
        extension = self.registry.instance(project)['config']['extension']
        if has_process(extension):
            return extension
        candidates = [key for key in self.registry.package_scope(owner) if has_process(key)]
        if not candidates:
            candidates = [row[0] for row in self.registry.db.execute(
                "SELECT id FROM packages WHERE id LIKE 'core@%'") if has_process(row[0])]
        if not candidates:
            raise FlowError('unknown_package', 'No core package with instructions is available for the session base',
                            project=project)
        return max(candidates, key=lambda key: tuple(map(int, key.partition('@')[2].split('.'))))

    def resolve(self, address: str, owner: Owner | None, scope: Scope, snapshot: Snapshot | None) -> Resource:
        if not isinstance(address, str) or not address or address.count('#') > 1:
            raise FlowError('invalid_address', f'Invalid resource address: {address!r}', address=address)
        target, separator, fragment = address.partition('#')
        parts = pointer(fragment) if separator else None
        prefix, colon, path = target.partition(':')
        if not colon:
            if owner is None:
                raise FlowError('missing_scope', f'Relative address requires an author: {address}', address=address)
            location = relative_path(owner.path, decode(target, 'source path')) if target else owner.path
            result = self.read(replace(owner, path=location), snapshot, parts)
        elif prefix == 'pkg':
            key, slash, path = path.partition('/')
            if not slash:
                raise FlowError('invalid_address', f'Package address requires a file: {address}', address=address)
            self.registry.require_package(exact(key), owner)
            result = self.read(Owner('package', key, str(local_path(decode(path, 'package path')))), snapshot, parts)
        elif prefix in {'instance', 'project'}:
            if not path.startswith('/'):
                raise FlowError('invalid_address', f'{prefix}: requires a root-relative path', address=address)
            instance = scope.instance if prefix == 'instance' else scope.project
            result = self.read(self.instance_owner(instance, decode(path[1:], 'source path')), snapshot, parts)
        elif prefix == 'context':
            context, slash, view = path.partition('/')
            if not slash or context != 'project' or not view:
                raise FlowError('invalid_address', f'Expected context:project/VIEW in {address}', address=address)
            view = decode(view, 'view name')
            result = self.context(scope.project, view, snapshot)
            if result is None:
                context_file = self.read(self.instance_owner(scope.project), snapshot)
                result = section(context_file, ('context', 'views', view))
            if parts:
                result = section(result, parts)
        elif prefix == 'connection':
            instance = owner.id if owner and owner.kind == 'instance' else scope.instance
            aliases, slash, path = path.partition('/')
            if instance is None or not slash or not aliases:
                raise FlowError('invalid_address', f'Connection address requires an instance and a file: {address}', address=address)
            connected = self.registry.connected(instance, aliases)
            result = self.read(self.instance_owner(connected, decode(path, 'source path')), snapshot, parts)
        elif prefix == 'resource':
            result = self._named_resource(path, scope, snapshot, parts)
        elif prefix in {'skill', 'parent'}:
            result = self._from_skill(prefix, path, scope, snapshot, parts)
        elif prefix == 'space' and path == '/ancestors':
            config = self.read(self.instance_owner(scope.project), snapshot)
            declarations = [resource.value for _, resource in self.ancestors(scope, snapshot)]
            result = replace(config, value=declarations, address=target)
            if parts:
                result = section(result, parts)
        else:
            raise FlowError('invalid_address', f'Unknown source address: {address}', address=address)
        if scope.session is not None:
            self.registry.store.snapshot(result.raw)
        return replace(result, requested=address)

    def ancestors(self, scope: Scope, snapshot: Snapshot | None) -> list[tuple[str, Resource]]:
        if scope.project is None:
            raise FlowError('missing_scope', 'space:/ancestors requires an original project')
        result = []
        route = scope.route if scope.route is not None else self.registry.route(scope.project)
        for ancestor in route[:-1]:
            config = self.registry.instance(ancestor)['config']
            shared = mapping(config.get('space', {}), 'space').get('shared')
            view = self.context(ancestor, 'shared' if shared is None else shared, snapshot)
            if view is not None:
                result.append((ancestor, view))
            elif shared is not None:
                root = self.read(self.instance_owner(ancestor), snapshot)
                result.append((ancestor, section(root, ('context', 'views', shared))))
        return result

    def _from_skill(self, prefix: str, path: str, scope: Scope, snapshot: Snapshot | None,
                    parts: tuple[str, ...] | None) -> Resource:
        from .occurrence import effective_view

        occurrence = scope.occurrence
        if occurrence is not None and prefix == 'parent':
            occurrence = occurrence.parent
        if occurrence is None:
            raise FlowError('missing_scope', f'{prefix}: requires a selected {prefix} occurrence')
        if path == '/source':
            declaration = occurrence.definition
            source = mapping(declaration.value, declaration.address).get('source')
            resource = self.resolve(source, declaration.owner,
                                    replace(scope, occurrence=occurrence, instance=occurrence.instance), snapshot)
            if parts:
                if not resource.owner.path.endswith('.md'):
                    raise FlowError('invalid_frontmatter', f'Skill source is not Markdown: {resource.address}')
                parsed = replace(resource, value=markdown(utf8(resource.raw, resource.address), resource.address))
                return section(parsed, parts)
            return resource
        if path not in {'/header', '/brief', '/full'}:
            raise FlowError('invalid_address', f'Unknown skill source address: {prefix}:{path}')
        resource = effective_view(occurrence, path[1:])
        return section(resource, parts) if parts else resource

    def _named_resource(self, path: str, scope: Scope, snapshot: Snapshot | None,
                        parts: tuple[str, ...] | None) -> Resource:
        key = decode(path, 'resource name')
        if scope.instance is None or snapshot is None:
            raise FlowError('missing_scope', f'Resource {key} requires a selected instance', resource=key)
        if key in snapshot.resources(scope.instance):
            document = snapshot.document(scope.instance, key)
            if isinstance(document, dict):
                path, value = document['path'], document['value']
            else:
                path, value = document.path, document.value
            result = self.read(self.instance_owner(scope.instance, path), snapshot, value=value)
        else:
            config = self.registry.instance(scope.instance)['config']
            resources = mapping(config.get('resources', {}), 'resources')
            source = resources.get(key)
            if source is None or isinstance(source, dict) and 'path' not in source:
                raise FlowError('unknown_resource', f'Unknown resource {key!r} for {scope.instance}',
                                instance=scope.instance, resource=key)
            path = source['path'] if isinstance(source, dict) else source
            result = self.read(self.instance_owner(scope.instance, path), snapshot)
        result = replace(result, resource=key)
        return section(result, parts) if parts else result

    def read(self, owner: Owner, snapshot: Snapshot | None, parts: tuple[str, ...] | None = None,
             *, value: Data = None) -> Resource:
        prefix = 'pkg' if owner.kind == 'package' else 'instance'
        address = f'{prefix}:{owner.id}/{quote(owner.path, safe="/")}'
        registered_config = False
        if owner.kind == 'package':
            package = self.registry.package(owner.id)
            raw = self.registry.package_file(owner.id, owner.path)
            origin = str(Path(package['origin']) / owner.path)
            installed = str(Path(package['snapshot']) / owner.path)
        else:
            instance = self.registry.instance(owner.id)
            origin = str(Path(instance['root']) / owner.path)
            if snapshot is not None:
                snapshot.touch(owner.id)
            if origin == instance['path']:
                registered_config = True
                raw = self.registry.instance_bytes(owner.id)
            elif snapshot is None:
                raise FlowError('missing_scope', f'Instance resource requires a command snapshot: {address}', address=address)
            else:
                try:
                    raw = snapshot.read(owner.id, owner.path)
                except OSError as exc:
                    raise FlowError('source_unavailable', f'Cannot read {address}: {exc}', address=address) from exc
        text = utf8(raw, address)
        suffix = PurePosixPath(owner.path).suffix
        if value is None:
            if suffix in {'.yaml', '.yml'} or registered_config:
                if owner.kind == 'package' or registered_config:
                    value = self.registry.parse_yaml(raw, source=address)
                else:
                    value = load(text, source=address)
            elif parts and suffix == '.md':
                value = markdown(text, address)
            else:
                value = text
        digest = sha256(raw).hexdigest()
        if owner.kind == 'instance':
            installed = str(self.registry.store.snapshot_path(digest))
        resource = Resource(value, owner, address, origin, installed, digest, raw)
        return section(resource, parts) if parts is not None else resource
