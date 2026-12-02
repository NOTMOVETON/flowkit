"""Effective skill instances and the bindings that selected them."""
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .contracts import Data, Occurrence, Owner, Resource, Scope
from .definitions import VIEWS, process_resource, use_target
from .errors import FlowError
from .registry import Registry, mapping, name
from .resolver import Resolver, section

if TYPE_CHECKING:
    from .state import Snapshot


def select_definition(registry: Registry, package: str, definition: str,
                      instance: str | None, *, path: str | None = None,
                      parent: Occurrence | None = None, bindings: tuple[dict[str, Data], ...] = (),
                      wrapper: Resource | None = None) -> Occurrence:
    process = process_resource(registry, package)
    if process is None or definition not in mapping(process.value, process.address).get('skills', {}):
        raise FlowError('unknown_skill', f'Unknown skill {definition} in {package}',
                        package=package, skill=definition, instance=instance)
    resource = section(process, ('skills', definition))
    head = parent
    while head is not None:
        if head.instance == instance and head.definition.address == resource.address:
            raise FlowError('occurrence_cycle', f'Skill use cycle at {path}', occurrence=path, skill=definition)
        head = head.parent
    return Occurrence(path or definition, instance, resource, parent, bindings, wrapper)


def at_owner(registry: Registry, owner: Owner, definition: str, scope: Scope) -> Occurrence:
    if owner.kind == 'instance':
        instance = owner.id
        package = registry.instance(instance)['config']['extension']
    else:
        instance = scope.instance
        package = owner.id
    return select_definition(registry, package, definition, instance)


def _root(registry: Registry, project: str, segment: str) -> Occurrence:
    qualifier, sep, alias = segment.partition('::')
    if not sep:
        definition = name(qualifier, 'skill name')
        package = registry.instance(project)['config']['extension']
        return select_definition(registry, package, definition, project)
    name(qualifier, 'export owner')
    name(alias, 'export alias')
    if qualifier not in registry.route(project)[:-1]:
        raise FlowError('unknown_skill_export', f'{qualifier} is not an ancestor of {project}',
                        project=project, owner=qualifier, alias=alias)
    config = registry.instance(qualifier)['config']
    exports = mapping(mapping(config.get('space', {}), 'space').get('skills', {}), 'space.skills')
    if alias not in exports:
        raise FlowError('unknown_skill_export', f'{qualifier} does not export {alias}',
                        project=project, owner=qualifier, alias=alias)
    package, definition = config['extension'], exports[alias]
    binding = {'kind': 'export', 'owner': qualifier, 'alias': alias, 'package': package, 'definition': definition}
    return select_definition(registry, package, definition, qualifier, path=segment, bindings=(binding,))


def select_occurrence(project: str, path: str, snapshot: Snapshot) -> Occurrence:
    if not isinstance(path, str) or not path:
        raise FlowError('invalid_occurrence', 'An occurrence path is required', occurrence=path)
    root, *children = path.split('.')
    snapshot.touch(project)
    snapshot.remember_config(project, ('extension',))
    occurrence = _root(snapshot.registry, project, root)
    if occurrence.instance != project:
        snapshot.remember_config(occurrence.instance, ('space', 'skills', root.split('::')[1]))
    snapshot.remember_definition(occurrence.definition)
    for alias in children:
        previous = occurrence
        occurrence = child_occurrence(snapshot.registry, previous, name(alias, 'use alias'))
        snapshot.remember_definition(occurrence.wrapper)
        for binding in occurrence.bindings[len(previous.bindings):]:
            if binding['kind'] == 'connection':
                snapshot.remember_config(binding['owner'], ('connections', binding['alias']))
                snapshot.remember_config(binding['target'], ('extension',))
        snapshot.remember_definition(occurrence.definition)
    if occurrence.instance is not None:
        snapshot.touch(occurrence.instance)
    for binding in occurrence.bindings:
        if binding['kind'] == 'connection':
            snapshot.touch(binding['owner'])
            snapshot.touch(binding['target'])
    return occurrence


def restore_occurrence(snapshot: Snapshot, selection: dict, owner: str) -> Occurrence:
    project = selection.get('project')
    try:
        occurrence = select_occurrence(project, selection.get('occurrence'), snapshot)
    except FlowError as exc:
        raise FlowError('selection_changed', 'The saved skill path is no longer available', previous=selection,
                        cause={'code': exc.code, 'message': exc.message, **exc.details}) from exc
    fresh = occurrence.selection(project)
    if occurrence.instance != owner or fresh != selection:
        raise FlowError('selection_changed', 'The effective skill differs from the saved selection',
                        previous=selection, observed=fresh)
    return occurrence


def child_occurrence(registry: Registry, parent: Occurrence, alias: str) -> Occurrence:
    declaration = parent.definition
    uses = mapping(mapping(declaration.value, declaration.address).get('use', {}), 'use')
    path = f'{parent.path}.{alias}'
    if alias not in uses:
        raise FlowError('unknown_skill_occurrence', f'Unknown use path {path}', occurrence=path, alias=alias)
    wrapper = section(declaration, ('use', alias))
    use = mapping(wrapper.value, wrapper.address)
    connection, target = use_target(use.get('target'))
    instance = parent.instance
    declaring_package = declaration.owner.id
    package = declaring_package
    bindings = list(parent.bindings)
    if connection is not None:
        if instance is None:
            raise FlowError('missing_scope', f'{path} requires a selected instance for {connection}',
                            occurrence=path, alias=connection)
        for owner, link, instance in registry.connection_hops(instance, connection):
            bindings.append({'kind': 'connection', 'owner': owner, 'alias': link, 'target': instance})
        package = registry.instance(instance)['config']['extension']
    bindings.append({'kind': 'use', 'owner': parent.instance, 'alias': alias, 'declaration': wrapper.address,
                     'target_owner': instance, 'target_package': package, 'target_definition': target})
    return select_definition(registry, package, target, instance, path=path, parent=parent,
                             bindings=tuple(bindings), wrapper=wrapper)


def children(registry: Registry, occurrence: Occurrence) -> list[Occurrence]:
    result = []
    uses = mapping(mapping(occurrence.definition.value, occurrence.definition.address).get('use', {}), 'use')
    for alias, item in uses.items():
        try:
            result.append(child_occurrence(registry, occurrence, alias))
        except FlowError as exc:
            connection, _ = use_target(item['target'])
            if not (exc.code == 'connection_unbound' and item.get('optional') is True and connection
                    and exc.details.get('owner') == occurrence.instance
                    and exc.details.get('alias') == connection.partition('>')[0]):
                raise
    return result


def effective_view(occurrence: Occurrence, view: str) -> Resource:
    if view not in VIEWS:
        raise FlowError('unknown_view', f'Unknown skill view {view}', view=view)
    wrapper = occurrence.wrapper
    if wrapper is not None and view in mapping(wrapper.value, wrapper.address).get('views', {}):
        return section(wrapper, ('views', view))
    return section(occurrence.definition, ('views', view))


def required_input_sources(occurrence: Occurrence) -> list[Resource]:
    return [section(resource, ('required_inputs',)) for resource in (occurrence.definition, occurrence.wrapper)
            if resource is not None and resource.value.get('required_inputs')]


def skill_source(occurrence: Occurrence, scope: Scope, snapshot: Snapshot) -> Resource:
    definition = occurrence.definition
    address = mapping(definition.value, definition.address)['source']
    return Resolver(snapshot.registry).resolve(address, definition.owner,
                                              replace(scope, occurrence=occurrence, instance=occurrence.instance),
                                              snapshot)
