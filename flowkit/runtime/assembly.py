"""Assemble explicit instruction views and record only the parts delivered."""
from __future__ import annotations

from dataclasses import replace
import re
import shlex
from typing import TYPE_CHECKING

from .contracts import Data, Occurrence, Owner, Rendered, Resource, Scope
from .definitions import process_resource, shape
from .errors import FlowError
from .occurrence import (
    at_owner, children, effective_view, select_definition, select_occurrence as select_occurrence, skill_source,
)
from .paths import utf8
from .registry import mapping, name
from .resolver import Resolver, markdown, pointer as parse_pointer, section, selector
from .template import render

if TYPE_CHECKING:
    from .state import Snapshot


_ADDRESSES = {'pkg', 'instance', 'project', 'context', 'connection', 'resource', 'skill', 'parent', 'space'}
_LINE_BREAK = r'(?:\r\n|\n|\r)'


def _root(owner: Owner, resolver: Resolver, snapshot: Snapshot) -> Resource:
    if owner.kind == 'instance':
        root = resolver.instance_owner(owner.id)
    else:
        root = Owner('package', owner.id, 'extension.yaml')
    return resolver.read(root, snapshot)


def _argv(scope: Scope, *command: str) -> str:
    workspace = ['--workspace', str(scope.workspace)] if scope.workspace is not None else []
    session = ['--session', scope.session] if scope.session is not None else []
    return shlex.join(['flowkit', *workspace, *command, *session])


def _pkg_command(scope: Scope, resource: Resource) -> str:
    package, _, file = resource.address.partition('/')
    return _argv(scope, 'instructions', package, file)


def _join(fragments: list[dict[str, Data]]) -> Rendered:
    result = []
    position = 0
    previous = ''
    for fragment in fragments:
        text = fragment['text']
        if previous:
            before = re.search(f'{_LINE_BREAK}+$', previous)
            after = re.match(f'{_LINE_BREAK}+', text)
            count = sum(len(re.findall(_LINE_BREAK, match[0])) for match in (before, after) if match)
            gap = '\n' * max(0, 2 - count)
            result.append(gap)
            position += len(gap)
        result.append(text)
        fragment['start'] = position
        position += len(text)
        fragment['end'] = position
        previous = text
    return Rendered(''.join(result), fragments)


class _Assembly:
    def __init__(self, snapshot: Snapshot) -> None:
        self.snapshot = snapshot
        self.registry = snapshot.registry
        self.resolver = Resolver(self.registry)
        self.active: list[tuple] = []
        self.space_depth = 0
        self.ancestors_count = 0
        self.ancestors_seen: list[str] = []
        self.sources: dict[tuple[str, str], dict[str, Data]] = {}

    def capture(self, resource: Resource, scope: Scope) -> dict[str, Data]:
        if scope.session is not None:
            self.registry.store.snapshot(resource.raw)
        return resource.source()

    def _record(self, resource: Resource, scope: Scope) -> None:
        key = resource.address, resource.requested or resource.address
        if key not in self.sources:
            self.sources[key] = self.capture(resource, scope)

    def expand(self, resource: Resource, scope: Scope, parts: tuple[str, ...] = (),
               ancestry: tuple[Resource, ...] = ()) -> list[dict[str, Data]]:
        occurrence = None if scope.occurrence is None else (scope.occurrence.path, scope.occurrence.definition.address)
        key = (resource.address, scope.project, scope.instance, occurrence)
        if key in self.active:
            raise FlowError('assembly_cycle', f'Assembly cycle at {resource.address}',
                            chain=[value[0] for value in self.active] + [resource.address])
        if len(self.active) >= 100:
            raise FlowError('assembly_limit', f'Assembly depth exceeds the limit at {resource.address}',
                            address=resource.address)
        self.active.append(key)
        try:
            return self._expand(resource, scope, parts, ancestry)
        finally:
            self.active.pop()

    def _expand(self, resource: Resource, scope: Scope, parts: tuple[str, ...],
                ancestry: tuple[Resource, ...]) -> list[dict[str, Data]]:
        form, node = shape(resource)
        trail = (*ancestry, resource)
        if form == 'include':
            address = node[form]
            if address == 'space:/ancestors':
                if parts:
                    raise FlowError('invalid_pointer', 'Choose named assembly parts before space:/ancestors',
                                    address=resource.address, pointer=selector(parts))
                return self._space(scope, trail)
            target = self.resolver.resolve(address, resource.owner, scope, self.snapshot)
            if address.startswith('parent:') and scope.occurrence is not None:
                parent = scope.occurrence.parent
                if parent is not None:
                    scope = replace(scope, occurrence=parent, instance=parent.instance)
            if 'select' in node:
                occurrence = at_owner(self.registry, target.owner, node['select']['skill'], scope)
                scope = replace(scope, occurrence=occurrence, instance=occurrence.instance)
            return self.expand(target, scope, parts, trail)
        if parts:
            if form != 'assembly' or parts[0] not in node[form]:
                raise FlowError('invalid_pointer', f'No assembly part {parts[0]!r} at {resource.address}',
                                address=resource.address, pointer=selector(parts), segment=parts[0])
            return self.expand(section(resource, (parts[0],)), scope, parts[1:], trail)
        if form == 'assembly':
            return [fragment for name_ in node[form]
                    for fragment in self.expand(section(resource, (name_,)), scope, ancestry=trail)]
        if form == 'render':
            return self._render(resource, node[form], scope, ancestry)
        if form == 'file':
            source = self.resolver.resolve(node[form], resource.owner, scope, self.snapshot)
        else:
            source = section(resource, ('text',))
        if not isinstance(source.value, str):
            raise FlowError('invalid_assembly', f'Expected text from {source.address}',
                            address=source.address, declaration=resource.address)
        if not source.value:
            return []
        return [{
            'text': source.value, 'source': self.capture(source, scope),
            'chain': [self.capture(item, scope) for item in trail],
        }]

    def _render(self, resource: Resource, rule: dict[str, Data], scope: Scope,
                ancestry: tuple[Resource, ...]) -> list[dict[str, Data]]:
        self.sources.clear()
        data = self._data(rule['data'], resource.owner, scope)
        template = self.resolver.resolve(rule['template'], resource.owner, scope, self.snapshot)
        if not isinstance(template.value, str):
            raise FlowError('invalid_template', f'Expected a text template at {template.address}', template=template.address)
        text = render(template.value, data, template.address)
        if not text:
            return []
        return [{
            'text': text, 'template_text': template.value, 'source': self.capture(template, scope),
            'chain': [self.capture(value, scope) for value in (*ancestry, resource)],
            'data': data, 'dependencies': list(self.sources.values()),
        }]

    def _data(self, value: Data, owner: Owner, scope: Scope) -> Data:
        if isinstance(value, dict):
            return {key: self._data(item, owner, scope) for key, item in value.items()}
        if isinstance(value, list):
            return [self._data(item, owner, scope) for item in value]
        if isinstance(value, str) and value.startswith('$'):
            return self._variable(value, owner, scope)
        if isinstance(value, str) and (value.startswith(('#', './', '../'))
                                      or ':' in value and value.partition(':')[0] in _ADDRESSES):
            selected = self.resolver.resolve(value, owner, scope, self.snapshot)
            self._record(selected, scope)
            return selected.value
        return value

    def _space(self, scope: Scope, ancestry: tuple[Resource, ...]) -> list[dict[str, Data]]:
        if self.space_depth:
            raise FlowError('assembly_cycle', 'A shared view cannot expand space:/ancestors again',
                            address='space:/ancestors')
        self.ancestors_count += 1
        self.space_depth += 1
        try:
            fragments = []
            for owner, view in self.resolver.ancestors(scope, self.snapshot):
                self.ancestors_seen.append(owner)
                ancestor = replace(scope, instance=owner, occurrence=None)
                fragments.extend(self.expand(view, ancestor, ancestry=ancestry))
            return fragments
        finally:
            self.space_depth -= 1

    def _variable(self, variable: str, owner: Owner, scope: Scope) -> Data:
        scope_values = {'$project.id': scope.project, '$instance.id': scope.instance, '$session.id': scope.session}
        if variable in scope_values:
            return scope_values[variable]
        occurrence = scope.occurrence
        if variable in {'$skill.metadata', '$skill.children', '$skill.path'}:
            if occurrence is None:
                raise FlowError('missing_scope', f'{variable} requires an explicitly selected skill', variable=variable)
            if variable == '$skill.path':
                return occurrence.path
            if variable == '$skill.metadata':
                return [self.metadata(occurrence, scope)]
            return [self.metadata(item, scope) for item in children(self.registry, occurrence)]
        if variable == '$process.skills':
            return self._process(owner, scope)
        if variable == '$context.views':
            return self._views(owner, scope)
        if variable in {'$space.route', '$space.skills'}:
            if scope.project is None:
                raise FlowError('missing_scope', f'{variable} requires an original project', variable=variable)
            route = self.registry.route(scope.project)
            if variable == '$space.route':
                for instance in route:
                    self._record(self.resolver.read(self.resolver.instance_owner(instance), self.snapshot), scope)
                return route
            return self._exports(route[:-1], scope)
        raise FlowError('invalid_template_data', f'Unknown template selector {variable}', variable=variable)

    def _process(self, owner: Owner, scope: Scope) -> list[dict[str, Data]]:
        if owner.kind == 'instance':
            instance = owner.id
            package = self.registry.instance(instance)['config']['extension']
        else:
            package, instance = owner.id, scope.instance
            if instance is not None and self.registry.instance(instance)['config']['extension'] != package:
                instance = None
        process = process_resource(self.registry, package)
        if process is None:
            return []
        self._record(process, scope)
        result = []
        for identifier in mapping(process.value, process.address).get('skills', {}):
            occurrence = select_definition(self.registry, package, identifier, instance)
            catalog_scope = replace(scope, project=instance)
            result.append(self.metadata(occurrence, catalog_scope))
        return result

    def _views(self, owner: Owner, scope: Scope) -> list[dict[str, Data]]:
        root = _root(owner, self.resolver, self.snapshot)
        context = mapping(root.value, root.address).get('context', {})
        views = mapping(mapping(context, 'context').get('views', {}), 'context.views')
        result = []
        for key, value in views.items():
            view = section(root, ('context', 'views', key))
            self._record(view, scope)
            command = (_argv(scope, 'context', owner.id, '--view', key) if owner.kind == 'instance'
                       else _pkg_command(scope, view))
            result.append({'name': key, 'description': mapping(value, view.address).get('description', ''),
                           'path': key, 'source': view.address, 'command': command})
        return result

    def _exports(self, ancestors: list[str], scope: Scope) -> list[dict[str, Data]]:
        result = []
        for ancestor in ancestors:
            instance = self.registry.instance(ancestor)
            manifest = self.resolver.read(self.resolver.instance_owner(ancestor), self.snapshot)
            exports = mapping(mapping(instance['config'].get('space', {}), 'space').get('skills', {}), 'space.skills')
            if exports:
                self._record(section(manifest, ('space', 'skills')), scope)
            for alias in exports:
                occurrence = select_occurrence(scope.project, f'{ancestor}::{alias}', self.snapshot)
                result.append(self.metadata(occurrence, scope))
        return result

    def metadata(self, occurrence: Occurrence, scope: Scope) -> dict[str, Data]:
        source = skill_source(occurrence, scope, self.snapshot)
        parsed = replace(source, value=markdown(utf8(source.raw, source.address), source.address))
        fields = {}
        for attribute in ('name', 'description'):
            value = section(parsed, ('frontmatter', attribute))
            self._record(value, scope)
            fields[attribute] = value.value
        self._record(occurrence.definition, scope)
        if occurrence.wrapper is not None:
            self._record(occurrence.wrapper, scope)
        if scope.project is not None and occurrence.instance is not None:
            command = _argv(scope, 'skill', 'instructions', scope.project, occurrence.path)
        else:
            command = _pkg_command(scope, effective_view(occurrence, 'full'))
        return {**fields, 'path': occurrence.path, 'source': source.address, 'command': command}


def assemble(resource: Resource, scope: Scope, snapshot: Snapshot, *, pointer: str = '') -> Rendered:
    if scope.occurrence is None and resource.owner.kind == 'package':
        parts = parse_pointer(resource.address.partition('#')[2])
        process = process_resource(snapshot.registry, resource.owner.id)
        if (len(parts) >= 4 and parts[0] == 'skills' and parts[2] == 'views'
                and process is not None and process.owner == resource.owner):
            occurrence = at_owner(snapshot.registry, resource.owner, parts[1], scope)
            scope = replace(scope, occurrence=occurrence, instance=occurrence.instance)
    return _join(_Assembly(snapshot).expand(resource, scope, parts=parse_pointer(pointer, uri=False)))


def context_view(instance: str, name_: str | None, scope: Scope, snapshot: Snapshot) -> Rendered:
    label = name_ if name_ is not None else 'entry'
    name(label, 'context view')
    engine = _Assembly(snapshot)
    resolver = engine.resolver
    instance_root = resolver.read(resolver.instance_owner(instance), snapshot)
    instance_views = mapping(mapping(mapping(instance_root.value, 'instance').get('context', {}), 'context')
                             .get('views', {}), 'context.views')
    if label not in instance_views:
        raise FlowError('unknown_view', f'No context view {label} registered for {instance}',
                        instance=instance, view=label, available=list(instance_views))
    scope = replace(scope, project=instance, instance=instance, occurrence=None)
    selected = section(instance_root, ('context', 'views', label))
    result = engine.expand(selected, scope)
    route = engine.registry.route(instance)
    if label == 'entry' and len(route) > 1:
        expected = [owner for owner, _ in resolver.ancestors(scope, snapshot)]
        if engine.ancestors_count != 1 or engine.ancestors_seen != expected:
            raise FlowError('invalid_ancestor_coverage', f'Entry for {instance} must expand space:/ancestors once',
                            instance=instance, actual=engine.ancestors_count, expected=expected,
                            delivered=engine.ancestors_seen)
    return _join(result)


def skill_view(occurrence: Occurrence, view: str, scope: Scope, snapshot: Snapshot,
               *, pointer: str = '') -> Rendered:
    scope = replace(scope, occurrence=occurrence, instance=occurrence.instance)
    engine = _Assembly(snapshot)
    parts = parse_pointer(pointer, uri=False)
    if view == 'describe':
        if parts:
            raise FlowError('invalid_pointer', 'A partial pointer requires a single skill view', pointer=pointer)
        return _join([*engine.expand(effective_view(occurrence, 'header'), scope),
                      *engine.expand(effective_view(occurrence, 'brief'), scope)])
    return _join(engine.expand(effective_view(occurrence, view), scope, parts=parts))


def skill_children(occurrence: Occurrence, scope: Scope, snapshot: Snapshot,
                   *, evidence: list[dict[str, Data]] | None = None) -> list[dict[str, Data]]:
    engine = _Assembly(snapshot)
    result = [engine.metadata(child, scope) for child in children(engine.registry, occurrence)]
    if evidence is not None:
        evidence.extend(engine.sources.values())
    return result
