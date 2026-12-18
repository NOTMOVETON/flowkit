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
    at_owner, children, effective_view, local_instructions, required_input_sources, select_definition,
    select_occurrence as select_occurrence, skill_source,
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


def join_fragments(fragments: list[dict[str, Data]]) -> Rendered:
    result = []
    position = 0
    previous = ''
    for fragment in fragments:
        fragment.pop('_render_scope', None)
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
        self.ancestor_fragments: list[dict[str, Data]] = []
        self.session_core_delivered = False
        self.session_baseline: str | None = None
        self.session_ancestors_delivered = False
        self.capture_render_scope = False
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
        if (resource.owner.kind == 'instance' and resource.address.partition('#')[2].startswith('/occurrences/')
                and resource.owner == self.resolver.instance_owner(resource.owner.id)):
            scope = replace(scope, instance=resource.owner.id)
        occurrence = None if scope.occurrence is None else (scope.occurrence.path, scope.occurrence.definition.address)
        key = (resource.address, scope.project, scope.instance, occurrence)
        if key in self.active:
            raise FlowError('assembly_cycle', f'Assembly cycle at {resource.address}',
                            chain=[value[0] for value in self.active] + [resource.address])
        if len(self.active) >= 100:
            raise FlowError('assembly_limit', f'Assembly depth exceeds the limit at {resource.address}',
                            address=resource.address)
        if self.session_baseline == resource.address and scope.project is not None:
            return []
        if (self.session_core_delivered and resource.owner.kind == 'package'
                and resource.owner.id.startswith('core@')
                and resource.address.endswith('#/skills/flowkit/views/full')):
            return []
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
            occurrence = scope.occurrence
            if occurrence is not None:
                if address.startswith('parent:') and occurrence.parent is not None:
                    parent = occurrence.parent
                    scope = replace(scope, occurrence=parent, instance=parent.instance)
                elif (address.startswith('skill:') and occurrence.wrapper is not None
                      and occurrence.wrapper.owner.kind == 'instance'):
                    scope = replace(scope, instance=occurrence.instance)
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
        fragment = {
            'text': text, 'template_text': template.value, 'source': self.capture(template, scope),
            'chain': [self.capture(value, scope) for value in (*ancestry, resource)],
            'data': data, 'dependencies': list(self.sources.values()),
        }
        if self.capture_render_scope:
            fragment['_render_scope'] = [scope.project, scope.instance,
                                         scope.occurrence.path if scope.occurrence else None]
        return [fragment]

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
        if self.session_ancestors_delivered:
            return []
        self.ancestors_count += 1
        self.space_depth += 1
        try:
            fragments = []
            for owner, view in self.resolver.ancestors(scope, self.snapshot):
                self.ancestors_seen.append(owner)
                ancestor = replace(scope, instance=owner, occurrence=None)
                fragments.extend(self.expand(view, ancestor, ancestry=ancestry))
            self.ancestor_fragments.extend(fragments)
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
            route = scope.route if scope.route is not None else self.registry.route(scope.project)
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
    return join_fragments(_Assembly(snapshot).expand(resource, scope, parts=parse_pointer(pointer, uri=False)))


def process_view(snapshot: Snapshot, instance: str, scope: Scope, process: str | None = None):
    from .profiles import effective_processes

    resolver = Resolver(snapshot.registry)
    project = resolver.read(resolver.instance_owner(instance), snapshot)
    package = project.value['extension']
    extension = resolver.read(Owner('package', package, 'extension.yaml'), snapshot)
    active = effective_processes(extension.value, project.value)
    if process is not None and process not in active:
        raise FlowError('unknown_process', f'No active process {process} in {instance}',
                        instance=instance, process=process, available=list(active))
    result = {'instance': instance, 'package': package}
    if process is None:
        result['processes'] = {key: value['when'] for key, value in active.items()}
        lines = [f'## Processes · `{instance}` · `{package}`']
        for key, description in result['processes'].items():
            lines.append(f"- **{key}** — {description} · `{_argv(scope, 'processes', instance, key)}`")
        if not active:
            lines.append('No active processes.')
    else:
        result.update(process=process, description=active[process])
        lines = [f'## {process} · `{instance}` · `{package}`']
        for key, value in active[process].items():
            lines.append(f'- **{key}** — {value}')
    for resource in (extension, project):
        snapshot.remember_definition(resource)
        if scope.session is not None:
            snapshot.registry.store.snapshot(resource.raw)
    fragment = {'text': '\n'.join(lines), 'origin': extension.source(), 'dependencies': [project.source()]}
    return result, fragment


def _context_fragments(instance: str, name_: str | None, scope: Scope, engine: _Assembly) -> list[dict[str, Data]]:
    label = name_ if name_ is not None else 'entry'
    name(label, 'context view')
    snapshot = engine.snapshot
    resolver = engine.resolver
    selected = resolver.context(instance, label, snapshot)
    if selected is None:
        instance_root = resolver.read(resolver.instance_owner(instance), snapshot)
        instance_views = mapping(mapping(mapping(instance_root.value, 'instance').get('context', {}), 'context')
                                 .get('views', {}), 'context.views')
        raise FlowError('unknown_view', f'No context view {label} registered for {instance}',
                        instance=instance, view=label, available=list(instance_views))
    scope = replace(scope, project=instance, instance=instance, occurrence=None)
    result = engine.expand(selected, scope)
    route = scope.route if scope.route is not None else engine.registry.route(instance)
    if label == 'entry' and len(route) > 1:
        expected = [owner for owner, _ in resolver.ancestors(scope, snapshot)]
        if engine.ancestors_count != 1 or engine.ancestors_seen != expected:
            raise FlowError('invalid_ancestor_coverage', f'Entry for {instance} must expand space:/ancestors once',
                            instance=instance, actual=engine.ancestors_count, expected=expected,
                            delivered=engine.ancestors_seen)
    if label == 'entry':
        from .work_tree import context_fragment

        config = engine.registry.instance(instance)['config']
        manifest = engine.registry.package(config['extension'])['manifest']
        if 'processes' in manifest or 'settings' in config:
            _, menu = process_view(snapshot, instance, scope)
            result.append(menu)
        if fragment := context_fragment(snapshot, instance, scope):
            result.append(fragment)
    return result


def context_view(instance: str, name_: str | None, scope: Scope, snapshot: Snapshot) -> Rendered:
    return join_fragments(_context_fragments(instance, name_, scope, _Assembly(snapshot)))


def _shared_uses(occurrence: Occurrence) -> list[tuple[Resource, Occurrence]]:
    inherited = []
    current = occurrence
    while current.parent is not None:
        wrapper = current.wrapper
        if wrapper is not None and 'shared' in mapping(wrapper.value, wrapper.address):
            inherited.append((section(wrapper, ('shared',)), current.parent))
        current = current.parent
    return list(reversed(inherited))


def _fragment_identity(fragment: dict[str, Data]) -> tuple:
    source = fragment.get('source', {})
    return (source.get('address'), source.get('digest'), fragment['text'], fragment.get('data'),
            fragment.get('dependencies'), fragment.get('_render_scope'))


def _append_shared_uses(fragments: list[dict[str, Data]], inherited: list[tuple[Resource, Occurrence]],
                        scope: Scope, engine: _Assembly) -> list[tuple]:
    shared = []
    if inherited:
        earlier = [_fragment_identity(fragment) for fragment in fragments]
        for node, author in inherited:
            for fragment in engine.expand(node, replace(scope, occurrence=author, instance=author.instance)):
                identity = _fragment_identity(fragment)
                if identity not in shared:
                    shared.append(identity)
                if identity not in earlier:
                    earlier.append(identity)
                    fragments.append(fragment)
    return shared


def _core_context_fragment(fragment: dict[str, Data]) -> bool:
    return any(source['address'].startswith('pkg:core@') and '/extension.yaml#/context/views/' in source['address']
               for source in fragment.get('chain', []))


def _skill_base_fragment(fragment: dict[str, Data], baseline: Resource | None) -> bool:
    return _core_context_fragment(fragment) or any(
        (source['address'].startswith('pkg:core@')
            and source['address'].partition('#')[2].split('/')[:5] == ['', 'skills', 'flowkit', 'views', 'full'])
        or (baseline is not None
            and (source['address'] == baseline.address or source['address'].startswith(baseline.address + '/')))
        for source in fragment.get('chain', [])
    )


def session_view(project: str, scope: Scope, snapshot: Snapshot, *, context: bool = False,
                 occurrence: Occurrence | None = None) -> Rendered:
    engine = _Assembly(snapshot)
    inherited = [] if occurrence is None else _shared_uses(occurrence)
    engine.capture_render_scope = bool(inherited)
    core = engine.resolver.session_core(project)
    guide = select_definition(engine.registry, core, 'flowkit', None)
    snapshot.remember_config(project, ('extension',))
    snapshot.remember_definition(guide.definition)
    fragments = engine.expand(effective_view(guide, 'full'), replace(scope, occurrence=guide))
    core_end = len(fragments)
    engine.session_core_delivered = True
    fragments.extend(engine._space(scope, ()))
    engine.session_ancestors_delivered = True
    if baseline := engine.resolver.context(project, 'baseline', snapshot):
        fragments.extend(engine.expand(baseline, scope))
        engine.session_baseline = baseline.address
    for fragment in fragments:
        fragment['session_base'] = True
    shared = _append_shared_uses(fragments, inherited, scope, engine)
    if context:
        core_context = []
        for fragment in _context_fragments(project, 'entry', scope, engine):
            if shared and _fragment_identity(fragment) in shared:
                continue
            destination = core_context if _core_context_fragment(fragment) else fragments
            destination.append(fragment)
        fragments[core_end:core_end] = core_context
    if occurrence is not None:
        selected_scope = replace(scope, occurrence=occurrence, instance=occurrence.instance)
        selected = engine.expand(effective_view(occurrence, 'full'), selected_scope)
        fragments.extend(fragment for fragment in selected if not shared or _fragment_identity(fragment) not in shared)
        if instructions := local_instructions(occurrence):
            fragments.extend(engine.expand(instructions, selected_scope))
    return join_fragments(fragments)


def skill_view(occurrence: Occurrence, view: str, scope: Scope, snapshot: Snapshot,
               *, pointer: str = '', named: bool = False) -> Rendered:
    scope = replace(scope, occurrence=occurrence, instance=occurrence.instance)
    engine = _Assembly(snapshot)
    parts = parse_pointer(pointer, uri=False)
    describe = view == 'describe' and not named
    if view == 'brief' or describe:
        if describe and parts:
            raise FlowError('invalid_pointer', 'A partial pointer requires a single skill view', pointer=pointer)
        fragments = engine.expand(effective_view(occurrence, 'header'), scope) if describe else []
        fragments.extend(engine.expand(effective_view(occurrence, 'brief'), scope, parts=parts))
        if not parts and (sources := required_input_sources(occurrence)):
            keys = dict.fromkeys(key for source in sources for key in source.value)
            fragments.append({'text': 'Обязательные входы — ' + ', '.join(f'`{key}`' for key in keys),
                              'source': engine.capture(sources[0], scope),
                              'dependencies': [engine.capture(source, scope) for source in sources[1:]]})
        return join_fragments(fragments)
    inherited = _shared_uses(occurrence) if view == 'full' and not parts else []
    engine.capture_render_scope = bool(inherited)
    selected = engine.expand(effective_view(occurrence, view), scope, parts=parts)
    fragments = selected
    if inherited:
        ancestors = {id(fragment) for fragment in engine.ancestor_fragments}
        baseline = engine.resolver.context(scope.project, 'baseline', snapshot) if scope.project is not None else None
        base_end = max((index for index, fragment in enumerate(selected, 1)
                        if id(fragment) in ancestors or _skill_base_fragment(fragment, baseline)), default=0)
        fragments = selected[:base_end]
        shared = _append_shared_uses(fragments, inherited, scope, engine)
        fragments.extend(fragment for fragment in selected[base_end:] if _fragment_identity(fragment) not in shared)
    if view == 'full' and not parts and (instructions := local_instructions(occurrence)):
        fragments.extend(engine.expand(instructions, scope))
    return join_fragments(fragments)


def skill_children(occurrence: Occurrence, scope: Scope, snapshot: Snapshot,
                   *, evidence: list[dict[str, Data]] | None = None) -> list[dict[str, Data]]:
    engine = _Assembly(snapshot)
    result = [engine.metadata(child, scope) for child in children(engine.registry, occurrence)]
    if evidence is not None:
        evidence.extend(engine.sources.values())
    return result
