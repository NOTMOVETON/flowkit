"""Static checks shared by installation and instance registration."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .contracts import Data, Owner, Resource, Scope
from .errors import FlowError
from .paths import local_path, read_file
from .profiles import effective_processes
from .registry import definition_version, mapping, name
from .resolver import Resolver, markdown, section
from .schema import check_schema
from .yamlio import load

if TYPE_CHECKING:
    from .registry import InstanceRecord, PackageRecord, Registry


REQUIRED_SKILL_VIEWS = {'header', 'brief', 'full'}
_FORMS = {'text', 'file', 'include', 'render', 'assembly'}
_DYNAMIC = {'instance', 'project', 'connection', 'context', 'resource', 'skill', 'parent', 'space'}


def string(value: Data, field: str, *, empty: bool = False) -> str:
    if not isinstance(value, str) or not empty and not value.strip():
        raise FlowError('invalid_declaration', f'{field} must be a non-empty string', field=field)
    return value


def keys(value: dict[str, Data], allowed: set[str], field: str) -> None:
    extra = sorted(value.keys() - allowed)
    if extra:
        raise FlowError('invalid_declaration', f'Unknown field {extra[0]!r} in {field}', field=field, unknown=extra)


def sequence(value: Data, field: str) -> list:
    if not isinstance(value, list):
        raise FlowError('invalid_declaration', f'{field} must be a list', field=field)
    return value


def unique(value: Data, field: str) -> list[str]:
    items = [string(item, field) for item in sequence(value, field)]
    if len(set(items)) != len(items):
        raise FlowError('invalid_declaration', f'{field} contains repeated values', field=field)
    return items


def shape(resource: Resource) -> tuple[str, dict[str, Data]]:
    node = mapping(resource.value, resource.address)
    chosen = _FORMS & node.keys()
    if len(chosen) != 1:
        raise FlowError('invalid_assembly', f'Expected one assembly form at {resource.address}',
                        address=resource.address, forms=sorted(chosen))
    form = chosen.pop()
    allowed = {form, 'description'}
    if 'description' in node:
        string(node['description'], 'description', empty=True)
    if form == 'assembly':
        children = unique(node[form], 'assembly')
        for child in children:
            if child not in node:
                raise FlowError('invalid_assembly', f'Unknown assembly part {child!r} in {resource.address}',
                                address=resource.address, part=child)
        allowed.update(children)
    elif form == 'render':
        render = mapping(node[form], 'render')
        keys(render, {'data', 'template'}, 'render')
        mapping(render.get('data'), 'render.data')
        string(render.get('template'), 'render.template')
    elif form == 'include' and 'select' in node:
        selection = mapping(node['select'], 'select')
        keys(selection, {'skill'}, 'select')
        name(selection.get('skill'), 'select.skill')
        allowed.add('select')
    if form in {'text', 'include', 'file'}:
        string(node[form], form, empty=form == 'text')
    keys(node, allowed, resource.address)
    return form, node


def _static(address: str) -> bool:
    return address.partition('#')[0].partition(':')[0] not in _DYNAMIC


class _InstanceReads:
    def __init__(self, registry: Registry) -> None:
        self.registry = registry

    def read(self, instance: str, path: str) -> bytes:
        return read_file(self.registry.instance(instance)['root'], path)

    def touch(self, instance: str) -> None:
        # Installation checks declarations outside a recorded command snapshot.
        return None


class _Declarations:
    def __init__(self, registry: Registry, instance: str | None = None) -> None:
        self.registry = registry
        self.resolver = Resolver(registry)
        self.scope = Scope(project=instance, instance=instance)
        self.snapshot = _InstanceReads(registry) if instance is not None else None
        self.checked: set[str] = set()
        self.active: list[str] = []

    def address(self, address: Data, owner: Owner) -> Resource | None:
        value = string(address, 'address')
        if not _static(value):
            if value == 'space:/ancestors':
                return None
            if value in {'skill:/source', 'skill:/header', 'skill:/brief', 'skill:/full',
                         'parent:/source', 'parent:/header', 'parent:/brief', 'parent:/full'}:
                return None
            kind, _, target = value.partition(':')
            raw = target.partition('#')[0]
            if ((kind in {'instance', 'project'} and raw.startswith('/') and len(raw) > 1)
                    or kind == 'context' and raw.startswith('project/') and len(raw) > len('project/')
                    or kind == 'resource' and raw
                    or kind == 'connection' and '/' in raw and all(raw.split('/', 1))
                    or kind in {'skill', 'parent'} and raw in {'/source', '/header', '/brief', '/full'}):
                from .resolver import pointer
                if '#' in target:
                    pointer(target.partition('#')[2])
                return None
            raise FlowError('invalid_address', f'Invalid dynamic address {value}', address=value)
        return self.resolver.resolve(value, owner, self.scope, self.snapshot)

    def assembly(self, resource: Resource) -> None:
        if resource.address in self.active:
            raise FlowError('assembly_cycle', f'Assembly cycle at {resource.address}',
                            chain=[*self.active, resource.address])
        if resource.address in self.checked:
            return
        self.active.append(resource.address)
        try:
            self._assembly(resource)
            self.checked.add(resource.address)
        finally:
            self.active.pop()

    def _assembly(self, resource: Resource) -> None:
        form, node = shape(resource)
        if form == 'assembly':
            for child in node[form]:
                self.assembly(section(resource, (child,)))
        elif form in {'file', 'include'}:
            target = self.address(node[form], resource.owner)
            if form == 'include' and target is not None:
                if 'select' in node:
                    self._selected_skill(target.owner, node['select']['skill'])
                self.assembly(target)
            elif form == 'file' and target is not None and not isinstance(target.value, str):
                raise FlowError('invalid_assembly', f'Expected text at {target.address}', address=target.address)
        elif form == 'render':
            render = node[form]
            target = self.address(render['template'], resource.owner)
            if target is not None and not isinstance(target.value, str):
                raise FlowError('invalid_template', f'Expected text template at {target.address}', address=target.address)

    def _selected_skill(self, owner: Owner, skill: str) -> None:
        package = owner.id if owner.kind == 'package' else self.registry.instance(owner.id)['config']['extension']
        process = process_resource(self.registry, package)
        if process is None or skill not in mapping(process.value, process.address).get('skills', {}):
            raise FlowError('unknown_skill', f'Unknown selection {skill} in {package}', skill=skill, package=package)

    def view_map(self, resource: Resource, key: tuple[str, ...]) -> None:
        value = section(resource, key)
        for label in mapping(value.value, value.address):
            name(label, 'view name')
            self.assembly(section(value, (label,)))

    def context(self, resource: Resource) -> None:
        root = mapping(resource.value, resource.address)
        if 'context' in root:
            context = mapping(root['context'], 'context')
            keys(context, {'views'}, 'context')
            self.view_map(resource, ('context', 'views'))

    def schema(self, address: Data, owner: Owner, field: str) -> None:
        schema = self.address(string(address, field), owner)
        if schema is not None:
            check_schema(schema, self.registry, self.scope, self.snapshot)


def process_resource(registry: Registry, package: str) -> Resource | None:
    manifest = registry.package(package)['manifest']
    if 'process' not in manifest:
        return None
    address = str(local_path(manifest['process']))
    return Resolver(registry).read(Owner('package', package, address), None)


def use_target(value: Data) -> tuple[str | None, str]:
    text = string(value, 'use.target')
    if text.startswith('connection:'):
        target = text.removeprefix('connection:')
        aliases, sep, definition = target.partition('/')
        if not sep or not aliases:
            raise FlowError('invalid_use_target', f'Expected connection:ALIAS/DEFINITION: {text}', target=text)
        for alias in aliases.split('>'):
            name(alias, 'connection alias')
        return aliases, name(definition, 'target definition')
    return None, name(text, 'target definition')


def _views(declarations: _Declarations, resource: Resource, *, required: bool) -> None:
    views = mapping(resource.value, resource.address)
    if required and REQUIRED_SKILL_VIEWS - views.keys():
        raise FlowError('invalid_declaration', f'Missing skill views in {resource.address}',
                        address=resource.address, missing=sorted(REQUIRED_SKILL_VIEWS - views.keys()))
    for label in views:
        name(label, 'view name')
        declarations.assembly(section(resource, (label,)))


def _skill(declarations: _Declarations, resource: Resource, known: set[str]) -> list[str]:
    skill = mapping(resource.value, resource.address)
    keys(skill, {'source', 'views', 'use', 'required_inputs'}, resource.address)
    if 'required_inputs' in skill:
        unique(skill['required_inputs'], f'{resource.address}/required_inputs')
    source = declarations.address(string(skill.get('source'), 'skill.source'), resource.owner)
    if source is None or not source.owner.path.endswith('.md') or '#' in source.address or not isinstance(source.value, str):
        raise FlowError('invalid_skill_source', f'Skill source must address a Markdown file: {resource.address}',
                        address=resource.address)
    header = markdown(source.value, source.address).get('frontmatter')
    if not isinstance(header, dict):
        raise FlowError('invalid_frontmatter', f'Expected skill frontmatter at {source.address}', address=source.address)
    for field in ('name', 'description'):
        string(header.get(field), f'{source.address}/frontmatter/{field}')
    _views(declarations, section(resource, ('views',)), required=True)
    return _validate_uses(declarations, resource, known)


def _validate_uses(declarations: _Declarations, resource: Resource, known: set[str]) -> list[str]:
    locals_ = []
    for alias in mapping(mapping(resource.value, resource.address).get('use', {}), 'use'):
        name(alias, 'use alias')
        wrapper = section(resource, ('use', alias))
        use = mapping(wrapper.value, wrapper.address)
        keys(use, {'target', 'optional', 'views', 'shared', 'required_inputs'}, wrapper.address)
        if 'required_inputs' in use:
            unique(use['required_inputs'], f'{wrapper.address}/required_inputs')
        connection, target = use_target(use.get('target'))
        optional = use.get('optional', False)
        if type(optional) is not bool or optional and connection is None:
            raise FlowError('invalid_declaration', 'use.optional requires a Boolean and a connection target when true',
                            address=wrapper.address, alias=alias)
        if connection is None:
            if target not in known:
                raise FlowError('unknown_skill', f'Unknown local use target {target}', address=wrapper.address, alias=alias)
            locals_.append(target)
        if 'views' in use:
            _views(declarations, section(wrapper, ('views',)), required=False)
        if 'shared' in use:
            declarations.assembly(section(wrapper, ('shared',)))
    return locals_


def _local_use_cycles(edges: dict[str, list[str]]) -> None:
    finished = set()
    active = []

    def visit(current: str) -> None:
        if current in active:
            raise FlowError('occurrence_cycle', f'Local use cycle at {current}', chain=[*active, current])
        if current in finished:
            return
        active.append(current)
        for target in edges[current]:
            visit(target)
        active.pop()
        finished.add(current)

    for name_ in edges:
        visit(name_)


def _workflow(declarations: _Declarations, process: Resource, identifier: str, address: Data) -> None:
    source = declarations.address(string(address, f'workflows.{identifier}'), process.owner)
    if source is None or source.owner.kind != 'package':
        raise FlowError('invalid_declaration', 'Workflow declarations require an installed package resource',
                        workflow=identifier)
    value = mapping(source.value, source.address)
    if value.get('id') != identifier:
        raise FlowError('invalid_declaration', f'Workflow ID must match {identifier}', address=source.address)
    if 'initial' in value:
        string(value['initial'], 'workflow.initial')
    for field in ('input_schema', 'output_schema'):
        if field in value:
            declarations.schema(value[field], source.owner, field)
    transitions = set()
    for action, item in mapping(value.get('transitions'), 'transitions').items():
        name(action, 'transition name')
        rule = mapping(item, f'transitions.{action}')
        operation = rule.get('operation')
        if operation not in ('work.begin', 'work.advance', 'work.finish'):
            raise FlowError('invalid_transition', f'Invalid operation {operation!r} on transition {action}',
                            workflow=identifier, transition=action)
        from_status = string(rule.get('from'), f'{action}.from')
        string(rule.get('to'), f'{action}.to')
        choice = operation, from_status
        if operation != 'work.advance' and choice in transitions:
            raise FlowError('ambiguous_transition', f'{operation} has multiple transitions from {from_status}',
                            workflow=identifier, operation=operation, status=from_status)
        transitions.add(choice)
        if 'argument_schema' in rule:
            schema = section(source, ('transitions', action, 'argument_schema'))
            check_schema(schema, declarations.registry)


def _ontology(declarations: _Declarations, resource: Resource, provider: str) -> list[tuple[str, str, str]]:
    ontology = mapping(resource.value, resource.address)
    keys(ontology, {'schemas', 'types', 'relations'}, resource.address)
    for identifier in mapping(ontology.get('schemas', {}), 'schemas'):
        check_schema(section(resource, ('schemas', identifier)), declarations.registry)
    result = []
    for kind, table in [('type', 'types'), ('relation', 'relations')]:
        for identifier, item in mapping(ontology.get(table, {}), table).items():
            if definition_version(identifier) != provider.partition('@')[2]:
                raise FlowError('invalid_definition_id', f'{identifier} version differs from its provider {provider}',
                                definition=identifier, package=provider)
            definition = mapping(item, identifier)
            string(definition.get('description'), f'{identifier}.description')
            declarations.assembly(section(resource, (table, identifier, 'instructions')))
            if kind == 'type':
                keys(definition, {'description', 'instructions', 'format', 'schema'}, identifier)
                if definition.get('format') != 'markdown-frontmatter':
                    raise FlowError('invalid_declaration', f'Unsupported material format in {identifier}', definition=identifier)
                check_schema(section(resource, (table, identifier, 'schema')), declarations.registry)
            else:
                keys(definition, {'description', 'instructions', 'source_types', 'target_types'}, identifier)
                for field in ('source_types', 'target_types'):
                    if field in definition:
                        for endpoint in unique(definition[field], f'{identifier}.{field}'):
                            declarations.registry.definition('type', endpoint, owner=resource.owner)
            result.append((identifier, kind, resource.owner.path))
    return result


def validate_package(registry: Registry, package: PackageRecord) -> list[tuple[str, str, str]]:
    from .project_templates import validate_templates

    validate_templates(registry, package)
    declarations = _Declarations(registry)
    key, manifest = package['id'], package['manifest']
    effective_processes(manifest, {})
    root = declarations.resolver.read(Owner('package', key, 'extension.yaml'), None)
    if 'description' in manifest:
        string(manifest['description'], 'description')
    declarations.context(root)
    process = process_resource(registry, key)
    if process is not None:
        value = mapping(process.value, process.address)
        if 'entry' in value:
            raise FlowError('invalid_declaration', 'Process entry is chosen explicitly by a view')
        skills = mapping(value.get('skills', {}), 'skills')
        edges = {name(identifier, 'skill ID'): _skill(declarations, section(process, ('skills', identifier)), set(skills))
                 for identifier in skills}
        _local_use_cycles(edges)
        for identifier, address in mapping(value.get('workflows', {}), 'workflows').items():
            _workflow(declarations, process, name(identifier, 'workflow ID'), address)
    if 'ontology' not in manifest:
        return []
    ontology = declarations.resolver.read(Owner('package', key, str(local_path(manifest['ontology']))), None)
    return _ontology(declarations, ontology, key)


def _map(declarations: _Declarations, instance: InstanceRecord, path: str,
         roles: dict[str, Data], owner: Owner) -> None:
    from .ownership import overlaps

    source = declarations.resolver.read(Owner('instance', instance['id'], path), declarations.snapshot)
    value = mapping(source.value, source.address)
    format_version = value.get('format_version')
    if type(format_version) is int and format_version == 2:
        from .materials import _indexed_rows
        from .state import Snapshot

        _indexed_rows(Snapshot(declarations.registry), instance['id'], path, value, check_files=True)
        return
    keys(value, {'format_version', 'revision', 'files'}, source.address)
    revision = value.get('revision')
    if type(format_version) is not int or format_version != 1 or type(revision) is not int or not 1 <= revision < 2**63:
        raise FlowError('invalid_material_map', f'Map requires format_version 1 or 2 and a positive revision: {path}', path=path)
    paths, notes = set(), set()
    for index, row in enumerate(sequence(value.get('files'), 'material_map.files')):
        record = mapping(row, f'files/{index}')
        keys(record, {'path', 'role', 'note'}, f'files/{index}')
        destination = str(local_path(record.get('path')))
        role = record.get('role')
        if destination in paths or 'role' in record and (not isinstance(role, str) or role not in roles):
            raise FlowError('invalid_material_map', f'Duplicate path or unknown role in map: {destination}',
                            path=destination, role=role)
        paths.add(destination)
        if 'note' in record:
            config = instance['config']['resources']
            if (work_tree := config.get('work_tree')) is not None and overlaps(
                local_path(work_tree), local_path(destination)
            ):
                raise FlowError('resource_overlap', f'Material overlaps the project work tree: {destination}',
                                instance=instance['id'], resource='works/tree', path=destination)
            _map_note(declarations, source, index, record['note'], destination, notes, owner)


def _map_note(declarations: _Declarations, source: Resource, index: int, value: Data, destination: str,
              notes: set, owner: Owner) -> None:
    from uuid import UUID

    note = mapping(value, f'files/{index}/note')
    fields = {'id', 'version', 'type'}
    keys(note, fields, f'files/{index}/note')
    identifier, version, kind = (note.get(key) for key in ('id', 'version', 'type'))
    try:
        valid_uuid = isinstance(identifier, str) and str(UUID(identifier)).casefold() == identifier.casefold()
    except ValueError:
        valid_uuid = False
    if not valid_uuid or identifier.casefold() in notes or type(version) is not int or not 1 <= version < 2**63:
        raise FlowError('invalid_material_map', f'Invalid or repeated material identity in {destination}', path=destination)
    notes.add(identifier.casefold())
    declarations.registry.definition('type', string(kind, 'note.type'), owner=owner)
    material = declarations.resolver.read(Owner('instance', owner.id, destination), declarations.snapshot, ('frontmatter',))
    if not isinstance(material.value, dict) or any(material.value.get(key) != note[key] for key in fields):
        raise FlowError('invalid_material_map', f'Map note disagrees with its header: {destination}',
                        path=destination, map=source.address)


def _resources(declarations: _Declarations, instance: InstanceRecord, owner: Owner) -> None:
    from .state import Snapshot

    config = instance['config']
    resources = mapping(config.get('resources', {}), 'resources')
    Snapshot(declarations.registry).resources(instance['id'])
    roles = mapping(resources.get('roles', {}), 'resources.roles')
    for role, item in roles.items():
        name(role, 'resource role')
        value = mapping(item, role)
        types = mapping(value.get('types', {}), f'{role}.types')
        if 'directory' in value or types:
            local_path(value.get('directory'))
        for exact_id, item in types.items():
            declarations.registry.definition('type', exact_id, owner=owner)
            options = mapping(item, f'{role}.{exact_id}')
            keys(options, {'template'}, f'{role}.{exact_id}')
            if 'template' in options:
                template = declarations.address(options['template'], owner)
                if template is not None and not isinstance(template.value, str):
                    raise FlowError('invalid_declaration', f'Template must address Markdown text: {template.address}')
    if 'material_map' in resources:
        path = local_path(resources['material_map']).as_posix()
        _map(declarations, instance, path, roles, owner)
    process = process_resource(declarations.registry, config['extension'])
    workflows = {} if process is None else mapping(process.value, process.address).get('workflows', {})
    states = mapping(resources.get('states', {}), 'states')
    plans = mapping(resources.get('roadmaps', {}), 'roadmaps')
    state_types = mapping(resources.get('state_types', {}), 'state_types')
    if state_types and 'state_index' not in resources:
        raise FlowError('invalid_declaration', 'resources.state_types requires resources.state_index')
    if 'state' in resources:
        raise FlowError('invalid_declaration', 'Declare ordinary and workflow states using resources.states.ID')
    for group, records in [('states', states), ('roadmaps', plans), ('state_types', state_types)]:
        for identifier, desc in records.items():
            name(identifier, f'{group} ID')
            label = f'{group}/{identifier}'
            value = mapping(desc, label)
            if group == 'states':
                name(value.get('type'), 'state type')
                if 'roadmap' in value and name(value['roadmap'], 'roadmap') not in plans:
                    raise FlowError('unknown_resource', f'Unknown roadmap {value["roadmap"]}', resource=label)
            if 'workflows' in value or group == 'state_types':
                allowed = unique(value.get('workflows'), f'{label}.workflows')
                if not allowed or any(workflow not in workflows for workflow in allowed):
                    raise FlowError('invalid_declaration', f'{label} must name allowed workflows', resource=label)
            if 'schema' in value:
                declarations.schema(value['schema'], owner, f'{label}.schema')


def _validate_occurrences(declarations: _Declarations, root: Resource, package: str) -> None:
    from .occurrence import validate_local_occurrence

    table = section(root, ('occurrences',))
    process = process_resource(declarations.registry, package)
    skills = set() if process is None else set(mapping(process.value, process.address).get('skills', {}))
    for path in mapping(table.value, table.address):
        declaration = section(table, (path,))
        options = mapping(declaration.value, declaration.address)
        keys(options, {'instructions', 'use'}, declaration.address)
        if not options:
            raise FlowError('invalid_declaration', 'A local occurrence requires instructions or use',
                            address=declaration.address)
        if 'instructions' in options:
            declarations.assembly(section(declaration, ('instructions',)))
        _validate_uses(declarations, declaration, skills)
        validate_local_occurrence(declarations.registry, root.owner.id, path, declaration)


def validate_instance(registry: Registry, instance: InstanceRecord) -> None:
    config = instance['config']
    for field in {'process', 'skills', 'use', 'workflows', 'ontology'} & config.keys():
        raise FlowError('invalid_declaration', f'Instance may not override package field {field}', field=field)
    effective_processes(registry.package(config['extension'])['manifest'], config)
    declarations = _Declarations(registry, instance['id'])
    root = declarations.resolver.read(declarations.resolver.instance_owner(instance['id']), declarations.snapshot)
    declarations.context(root)
    if 'occurrences' in config:
        _validate_occurrences(declarations, root, config['extension'])
    space = mapping(config.get('space', {}), 'space')
    keys(space, {'shared', 'skills', 'native_skills'}, 'space')
    if 'shared' in space:
        view = name(space['shared'], 'space.shared')
        selected = declarations.resolver.context(instance['id'], view, declarations.snapshot)
        if selected is None:
            selected = section(root, ('context', 'views', view))
        declarations.assembly(selected)
    for alias, target in mapping(space.get('skills', {}), 'space.skills').items():
        name(alias, 'export alias')
        declarations._selected_skill(root.owner, name(target, 'exported skill'))
    _resources(declarations, instance, root.owner)
