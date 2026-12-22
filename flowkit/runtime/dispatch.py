"""One transaction and response path for the CLI and the Python facade."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
import shlex
import sqlite3

from . import journal, report
from .contracts import Data, Rendered, Scope
from .database import Database
from .errors import FlowError
from .journal import CallEvent, ExecutionResult, Session
from .operations import OPERATIONS, Request, find_operation, normalize
from .registry import VERSION, Registry, dependencies, exact, mapping, name as registry_name
from .state import Snapshot
from .yamlio import dump


@dataclass
class Output:
    value: Data
    text: str | None = None
    fragments: list[dict[str, Data]] = field(default_factory=list)

    @classmethod
    def rendered(cls, value: Rendered, **details: Data) -> Output:
        return cls({**details, 'text': value.text}, value.text, value.fragments)


@dataclass
class Command:
    request: Request
    database: Database
    snapshot: Snapshot
    active: Session | None
    call_id: str | None

    @property
    def registry(self) -> Registry:
        return self.snapshot.registry

    def scope(self, instance: str | None) -> Scope:
        if instance is not None:
            self.snapshot.touch(instance)
        route = tuple(self.active.route) if self.active is not None and self.active.project == instance else None
        return Scope(project=instance, instance=instance, session=self.active.id if self.active else None,
                     workspace=str(self.database.root), route=route)


def _instance_result(record: dict, root: Path) -> dict:
    key = record['id']
    result = {'id': key, 'package': record['config']['extension'], 'path': record['path'],
              'parent': record['config'].get('parent'), 'config_digest': record['config_digest'],
              'command': shlex.join(['flowkit', '--workspace', str(root), 'session', 'open', key, '--context'])}
    if 'native_skills' in record:
        result['native_skills'] = record['native_skills']
    return result


def _package_result(record: dict) -> dict:
    return {key: record[key] for key in ('id', 'origin', 'snapshot')}


def _has_route(registry: Registry, origin: str, goal: str) -> bool:
    if origin in registry.route(goal):
        return True
    pending = [origin]
    seen = set()
    while pending:
        instance = pending.pop()
        if instance == goal:
            return True
        if instance in seen:
            continue
        seen.add(instance)
        try:
            config = registry.instance(instance)['config']
        except FlowError as exc:
            if exc.code != 'unknown_instance':
                raise
            continue
        if config.get('parent'):
            pending.append(config['parent'])
        pending.extend(config.get('connections', {}).values())
    return False


def _check_scope(command: Command, instance: str) -> None:
    command.registry.instance(instance)
    active = command.active
    if active and not _has_route(command.registry, active.project, instance):
        raise FlowError('session_scope', f'{instance} is outside the routes of session {active.id}',
                        session=active.id, project=active.project, instance=instance)


def operation_catalog(request: Request) -> Data:
    name = request.supplied.get('name')
    if name:
        return find_operation(name).passport()
    return {'operations': [
        {'name': op.name, 'command': 'flowkit ' + ' '.join(op.path), 'mode': 'write' if op.write else 'read',
         'description': op.description}
        for op in OPERATIONS
    ]}


def _instructions(command: Command, args: dict) -> Output:
    from .assembly import assemble, context_view, skill_children, skill_view
    from .occurrence import select_occurrence
    from .resolver import Resolver

    name = command.request.operation.name
    snapshot = command.snapshot
    if name == 'instructions':
        project = command.active.project if command.active else None
        scope = command.scope(project)
        resource = Resolver(command.registry).resolve(
            f"pkg:{args['package']}/{args['address']}", None, scope, snapshot)
        if isinstance(resource.value, str):
            if scope.session:
                command.database.snapshot(resource.raw)
            return Output.rendered(Rendered(resource.value, [{'text': resource.value, 'origin': resource.source()}]))
        if isinstance(resource.value, dict) and any(
            key in resource.value for key in ('assembly', 'file', 'text', 'include', 'render')
        ):
            return Output.rendered(assemble(resource, scope, snapshot))
        # A plain selected data node is returned as data rather than interpreted as instructions.
        if scope.session:
            command.database.snapshot(resource.raw)
        return Output({'address': resource.address, 'value': resource.value},
                      fragments=[{'origin': resource.source(), 'value': resource.value}])
    instance = args['instance']
    scope = command.scope(instance)
    if name == 'processes':
        from .assembly import process_view
        result, fragment = process_view(snapshot, instance, scope, args.get('process'))
        return Output(result, fragment['text'] + '\n', fragments=[fragment])
    if name == 'context':
        # The opening event keeps its historical route; a new context follows the current tree.
        scope = replace(scope, route=tuple(command.registry.route(instance)))
        return Output.rendered(context_view(instance, args.get('view', 'entry'), scope, snapshot),
                               instance=instance, view=args.get('view', 'entry'))
    occurrence = select_occurrence(instance, args['skill'], snapshot)
    if occurrence.instance is not None:
        snapshot.touch(occurrence.instance)
    scope = replace(scope, occurrence=occurrence, instance=occurrence.instance)
    mode = name.split('.')[1]
    if mode == 'children':
        sources = []
        children = skill_children(occurrence, scope, snapshot, evidence=sources)
        fragments = [{'values': children, 'sources': sources}] if sources else []
        return Output({'instance': instance, 'skill': args['skill'], 'children': children},
                      fragments=fragments)
    if mode == 'view':
        mode = args['view']
    elif mode == 'instructions':
        mode = 'full'
    rendered = skill_view(occurrence, mode, scope, snapshot, pointer=args.get('pointer', ''),
                          named=name == 'skill.view')
    return Output.rendered(rendered, instance=instance, skill=args['skill'], view=mode)


def _work(command: Command, args: dict) -> Output:
    from . import work, work_tree
    snapshot = command.snapshot
    name = command.request.operation.name
    if name == 'work.create':
        if 'workflow' in args:
            return Output(work.create_work(snapshot, **args))
        return _tree_work(command, args)
    if name == 'work.list':
        if not {'type', 'status'} & args.keys() and work_tree.enabled(snapshot, args['target']):
            return _tree_work(command, args)
        args.pop('include_closed', None)
        return Output(work.list_works(snapshot, **args))
    if name == 'work.show':
        if 'state_id' not in args and work_tree.enabled(snapshot, args['target']):
            return _tree_work(command, args)
        value, additional = work.saved_work_details(snapshot, **args)
        return Output(value, _work_markdown(command.request, value, additional))
    if name in _WORK_STATUS or name in {'work.update', 'work.overview', 'work.history', 'work.migrate'}:
        return _tree_work(command, args)
    if name == 'work.instructions':
        return _work_instructions(command, args)
    argument = {key: args.pop(key) for key in ('input', 'result') if key in args}
    if 'publish' in args:
        from .materials import PublicationRequest
        publication = PublicationRequest.parse(args.pop('publish'), command.request.file('draft').raw)
    else:
        publication = None
    return Output(work.mutate_work(snapshot, **args, operation=name, argument=argument, publication=publication))


def _work_instructions(command: Command, args: dict) -> Output:
    from . import work, work_tree

    snapshot = command.snapshot
    if 'state_id' not in args:
        details = work_tree.assignment_details(snapshot, args['target'], args['work'])
        if details is not None:
            from .assignment_view import render_assignment
            from .work_assignment import assignment_inputs

            if 'pointer' in args:
                raise FlowError('invalid_arguments', 'A saved tree assignment is delivered in full')
            project = args['target']
            if details.occurrence.instance is not None:
                _check_scope(command, details.occurrence.instance)
            inputs = assignment_inputs(snapshot, details.assignment,
                                       check_scope=lambda instance: _check_scope(command, instance))
            base = (journal.delivered_base(command.database, command.active)
                    if command.active and command.active.project == project else [])
            rendered = render_assignment(snapshot, project, details, inputs, command.scope(project), base)
            return Output.rendered(rendered, instance=project, work=details.work['id'],
                                   revision=details.work['revision'], selection=details.assignment['selection'])
    try:
        document = snapshot.select(args['target'], args['work'], args.get('state_id'))
    except FlowError as exc:
        if (exc.code == 'unknown_work' and 'state_id' not in args
                and work_tree.stored_work(snapshot, args['target'], args['work'], allow_path=True) is not None):
            raise FlowError('work_assignment_missing', 'This work has no saved skill assignment',
                            work=args['work'], instance=args['target']) from exc
        raise
    selection = document.value['work']['skill']
    rendered = work.work_instructions(snapshot, **args, session=command.active.id if command.active else None)
    return Output.rendered(rendered, instance=args['target'], work=args['work'], state=document.id,
                           selection=selection, pointer=args.get('pointer'))


_WORK_STATUS = {
    'work.start': 'in_progress',
    'work.defer': 'deferred',
    'work.close': 'done',
    'work.cancel': 'cancelled',
    'close': 'done',
    'cancel': 'cancelled',
}
_PROJECT_WORK = {'work.create', 'work.list', 'work.show', 'work.update', 'work.overview',
                 'work.history', 'work.migrate', *_WORK_STATUS}


def _resolve_work_project(request: Request, registry: Registry, active: Session | None) -> None:
    args = request.arguments
    if request.operation.name not in _PROJECT_WORK or 'workflow' in args:
        return
    if 'project' in args:
        if 'target' in args:
            raise FlowError('invalid_arguments', 'Select the project by position or by --project')
        args['target'] = args.pop('project')
    if 'target' in args:
        return
    if active is not None:
        args['target'] = active.project
        return
    instances = registry.instances()
    here = request.cwd.resolve()
    local = [record for record in instances if here.is_relative_to(Path(record['root']))]
    if local:
        depth = max(len(Path(record['root']).parts) for record in local)
        candidates = [record for record in local if len(Path(record['root']).parts) == depth]
    else:
        candidates = instances
    if len(candidates) != 1:
        raise FlowError('ambiguous_instance' if candidates else 'unknown_instance',
                        'Select a registered project with --project' if candidates else 'No project is registered',
                        instances=[record['id'] for record in candidates])
    args['target'] = candidates[0]['id']


def _tree_work(command: Command, args: dict) -> Output:
    from . import work_tree

    snapshot = command.snapshot
    name = command.request.operation.name
    if name == 'work.overview':
        value = work_tree.overview(snapshot, **args)
        return Output(value, work_tree.markdown_overview(value))
    if name == 'work.history':
        value = work_tree.work_history(snapshot, **args)
        return Output(value, _tree_history_markdown(value))
    if name in {'work.list', 'work.migrate'}:
        value = (work_tree.list_works if name == 'work.list' else work_tree.migrate_works)(snapshot, **args)
        return Output(value, _tree_list_markdown(value))
    if name == 'work.create':
        value = work_tree.create_work(snapshot, **args, check_scope=lambda instance: _check_scope(command, instance))
    elif name == 'work.show':
        value = work_tree.show_work(snapshot, **args)
    elif name == 'work.update':
        value = work_tree.update_work(snapshot, **args, check_scope=lambda instance: _check_scope(command, instance))
    else:
        if 'revision' not in args:
            args['revision'] = work_tree.show_work(snapshot, args['target'], args['work'])['revision']
        value = work_tree.change_work_status(snapshot, **args, status=_WORK_STATUS[name])
    return Output(value, _tree_item_markdown(value))


def _plans_and_states(command: Command, args: dict) -> Output:
    from . import roadmaps, state
    functions = {
        'state.read': state.get_state, 'state.replace': state.replace_state,
        'roadmap.list': roadmaps.list_plans, 'roadmap.show': roadmaps.get_plan,
        'roadmap.next': roadmaps.next_item, 'roadmap.add': roadmaps.add_item,
        'roadmap.update': roadmaps.update_item, 'roadmap.reorder': roadmaps.reorder_item,
        'roadmap.replace': roadmaps.replace_plan,
    }
    if 'input' in args:
        args['value'] = args.pop('input')
    return Output(functions[command.request.operation.name](command.snapshot, **args))


def _material(command: Command, args: dict) -> Output:
    from . import materials
    name = command.request.operation.name
    snapshot = command.snapshot
    if name == 'material.open':
        from .file_edit import open_file
        return Output(open_file(snapshot, **args))
    if name == 'material.save':
        from .file_edit import save_file
        return Output(save_file(snapshot, **args, session=command.active.id, edit_basis=command.request.edit_basis,
                                candidate=command.request.file('candidate').raw))
    if name in {'material.find', 'material.impact'}:
        from .navigation import navigate
        return Output(navigate(snapshot, **args, session_project=command.active.project if command.active else None))
    if name == 'material.graph':
        from .graph import material_graph
        args['ref'] = args.pop('reference')
        return Output(material_graph(snapshot, **args))
    if name == 'material.place':
        args['raw'] = command.request.file('draft').raw
        return Output(materials.place(snapshot, **args))
    if name == 'material.restore':
        from .material_restore import restore

        return Output(restore(snapshot, **args, files=command.request.files))
    if 'reference' in args:
        exact = args.pop('reference')
        args.update(id=exact['id'], version=exact['version'])
    if name == 'placement.context':
        result = materials.placement_context(snapshot, **args, session=command.active.id if command.active else None)
        fragments = result.pop('fragments', [])
        if result['template'] is not None:
            template = result['template']
            result['template'] = template['text']
            fragments.append({'text': template['text'], 'origin': template['source']})
        return Output(result, fragments=fragments)
    functions = {
        'material.move': materials.move_material, 'material.rename': materials.rename_material,
        'material.lineage': materials.record_lineage,
    }
    if name == 'material.read':
        if args.pop('wiki', False):
            from .navigation import read_wiki
            result = read_wiki(snapshot, **args, session_project=command.active.project if command.active else None)
        else:
            result = materials.read_material(snapshot, **args)
        return Output(result, result['markdown'])
    return Output(functions[name](snapshot, **args))


def _open(command: Command, args: dict) -> Output:
    from .assembly import session_view
    from .occurrence import select_occurrence

    requested = args['instance']
    parent = command.active
    route = command.registry.route(requested)
    project = requested
    executor = requested
    occurrence = None
    if parent is not None:
        opening = journal.opening_result(command.database, parent)
        parent_executor = opening.get('executor', parent.project)
        if ('skill' in args or requested in {parent.project, parent_executor}
                or parent.project not in route):
            project, route = parent.project, parent.route
    if 'skill' in args:
        occurrence = select_occurrence(project, args['skill'], command.snapshot)
        executor = occurrence.instance
        if requested not in {project, executor}:
            raise FlowError('selection_owner_mismatch', f"{args['skill']} selects {executor} from {project}",
                            project=project, requested=requested, executor=executor, skill=args['skill'])
    key = journal.identifier()
    assert command.call_id is not None
    active = Session(key, project, route, args.get('parent'), command.request.parent_call, command.call_id)
    journal.start_session(command.database, active)
    command.active = active
    if executor is not None:
        _check_scope(command, executor)
        command.snapshot.touch(executor)
    details = {'session': key, 'instance': project, 'project': project, 'route': route, 'executor': executor}
    if occurrence is not None:
        details['selection'] = occurrence.selection(project)
    return Output.rendered(session_view(project, command.scope(project), command.snapshot,
                                        context=args.get('context', False), occurrence=occurrence), **details)


def _package_installed(registry: Registry, key: str) -> bool:
    try:
        registry.package(key)
    except FlowError as exc:
        if exc.code != 'unknown_package':
            raise
        return False
    return True


def _install_bundled_prerequisites(registry: Registry, roots: list[str], *, target: str | None = None) -> list[str]:
    from .bundled import capture_release, catalog

    paths = None
    installed = []
    visiting = {target} if target is not None else set()

    def install(key: str) -> None:
        nonlocal paths
        if _package_installed(registry, key):
            return
        if paths is None:
            _, paths = catalog()
        if key not in paths:
            return
        if key in visiting:
            raise FlowError('invalid_dependencies', f'Bundled dependency cycle at {key}', package=key)
        visiting.add(key)
        source, files = capture_release(key, paths)
        manifest = mapping(registry.parse_yaml(files['extension.yaml'], source=str(source / 'extension.yaml')),
                           'extension.yaml')
        for dependency in dependencies(manifest.get('dependencies', [])):
            install(dependency)
        registry.install(source, files=files)
        installed.append(key)
        visiting.remove(key)

    for root in roots:
        install(root)
    return installed


def _install_target(command: Command) -> Output:
    request, registry = command.request, command.registry
    source = request.package_source
    assert source is not None
    prefix = 'package:0:'
    files = {file.role.removeprefix(prefix): file.raw for file in request.files if file.role.startswith(prefix)}
    init = request.operation.name == 'workspace.init'
    prerequisites = []
    if not (init and request.core_directory is not None) and 'extension.yaml' in files:
        manifest = mapping(registry.parse_yaml(files['extension.yaml'], source=str(source / 'extension.yaml')),
                           'extension.yaml')
        identifier, version = manifest.get('id'), manifest.get('version')
        if isinstance(identifier, str) and isinstance(version, str) and VERSION.fullmatch(version):
            key = f'{registry_name(identifier, "package ID")}@{version}'
            if not _package_installed(registry, key):
                prerequisites = _install_bundled_prerequisites(
                    registry, dependencies(manifest.get('dependencies', [])), target=key)
    # Explicit targets still go through the ordinary immutable snapshot check.
    result = _package_result(registry.install(source, files=files))
    if init:
        return Output({'workspace': str(command.database.root), 'core': result['id'],
                       'packages': [*prerequisites, result['id']]})
    return Output(result)


def _registration_packages(registry: Registry, raw: bytes, path: str) -> list[str]:
    from .native_skills import _declared_policies, _policy

    config = mapping(registry.parse_yaml(raw, source=path), 'instance configuration')
    instance = registry_name(config.get('id'), 'instance ID')
    roots = [exact(config.get('extension')), *dependencies(config.get('dependencies', []))]
    for field, declaration in _declared_policies(config):
        for rule in _policy(declaration, f'{instance}/{field}').entries.values():
            if 'package' in rule:
                roots.append(rule['package'])
    return roots


def _invoke(command: Command) -> Output:
    request, db, registry = command.request, command.database, command.registry
    name = request.operation.name
    args = dict(request.arguments)
    for instance in dict.fromkeys(args.get(key) for key in ('instance', 'target', 'project')):
        if instance is not None:
            _check_scope(command, instance)
            command.snapshot.touch(instance)
    if name in {'workspace.init', 'extension.install'}:
        return _install_target(command)
    if name in {'project.templates', 'project.create'}:
        from .project_templates import create, templates

        return Output(templates(registry, **args) if name == 'project.templates' else create(command.snapshot, **args))
    if name == 'instance.register':
        manifest = request.file('manifest')
        _install_bundled_prerequisites(registry, _registration_packages(registry, manifest.raw, manifest.path))
        record = registry.register(**args, raw=manifest.raw)
        _check_scope(command, record['id'])
        command.snapshot.touch(record['id'])
        return Output(_instance_result(record, db.root))
    if name == 'instance.move':
        record = registry.move(args['instance'], parent=args.get('parent'), expected_config=args['expected_config'])
        return Output(_instance_result(record, db.root))
    if name == 'instance.list':
        return Output({'instances': [_instance_result(record, db.root) for record in registry.instances()]})
    if name.startswith('native_skills.'):
        from .native_skills import preview, sync

        return Output((preview if name == 'native_skills.preview' else sync)(command.snapshot, **args))
    if name.startswith('upgrade.'):
        from .upgrade import run

        return Output(run(command, args, _check_scope))
    if name == 'workspace.sync':
        pending = db.pending_paths()
        db.synchronize()
        return Output({'recovered': len(pending), 'paths': pending})
    if name == 'session.open':
        return _open(command, args)
    if name in {'context', 'instructions', 'processes'} or name.startswith('skill.'):
        return _instructions(command, args)
    if name.startswith('work.') or name in _WORK_STATUS:
        return _work(command, args)
    if name.startswith(('state.', 'roadmap.')):
        return _plans_and_states(command, args)
    if name.startswith(('placement.', 'material.')):
        return _material(command, args)
    raise FlowError('unknown_operation', f'Unknown operation: {name}', operation=name)


def _session_for(database: Database, request: Request) -> Session | None:
    open_session = request.operation.name == 'session.open'
    key = request.supplied.get('parent') if open_session else request.session
    active = journal.session(database, key) if key is not None else None
    if request.parent_call is not None:
        if active is None:
            raise FlowError('session_scope', 'A parent call requires an explicit parent session or --session')
        keys = {active.id}
        if not open_session:
            parent = active.parent
            while parent:
                keys.add(parent)
                parent = journal.session(database, parent).parent
        journal.parent_call(database, request.parent_call, keys)
    return active


def _error(exc: Exception) -> dict:
    if isinstance(exc, FlowError):
        return exc.as_dict()
    if isinstance(exc, sqlite3.Error):
        return {'code': 'storage_error', 'message': str(exc)}
    return {'code': 'filesystem_error', 'message': str(exc)}


def _state_evidence(command: Command, include_map: bool,
                    instances: set[str] | None = None) -> dict[str, Data]:
    targets = set(command.snapshot.touched) if instances is None else set(instances)
    if command.active is not None:
        targets.add(command.active.project)
    result = {}
    for instance in sorted(targets):
        try:
            root = Path(command.registry.instance(instance)['root'])
            documents = command.snapshot.history(instance, include_map=include_map)
            result[instance] = {
                name: {**document, 'path': str(root / document['path'])}
                for name, document in documents.items()
            }
        except (OSError, FlowError) as exc:
            result[instance] = {'resources': {'id': instance, 'type': 'catalog', 'error': _error(exc)}}
    return result


def _include_map(request: Request) -> bool:
    return request.operation.name in {'material.place', 'material.move', 'material.rename', 'material.restore', 'material.save'} or (
        request.operation.name == 'work.finish' and 'publish' in request.arguments
    )


def _domain(command: Command, normalization_error: Exception | None) -> CallEvent:
    request, database = command.request, command.database
    initial_session = command.active
    digest = None
    reads = {}
    if command.call_id is not None:
        command.snapshot.definition_reads = reads
    database.db.execute('SAVEPOINT command_effect')
    try:
        if normalization_error is not None:
            raise normalization_error
        _resolve_work_project(request, command.registry, command.active)
        prior = None
        if request.request_id is not None:
            digest = journal.fingerprint(request)
            prior = journal.replay(database, request.request_id, digest)
        if prior is not None:
            replay_of, original_session, event = prior
            if request.operation.name == 'session.open' and original_session is not None:
                command.active = journal.session(database, original_session)
            for key in ('instance', 'target', 'project'):
                if (instance := request.arguments.get(key)) is not None:
                    _check_scope(command, instance)
                    command.snapshot.touch(instance)
            event = replace(event, replay_of=replay_of)
        else:
            projection_write = request.operation.write and request.operation.name not in {'workspace.sync', 'session.open'}
            if projection_write and database.pending_paths():
                try:
                    database.synchronize()
                except FlowError as exc:
                    details = dict(exc.details)
                    details['prior_commit'] = bool(details.pop('committed', False))
                    raise FlowError(exc.code, exc.message, **details) from exc
            output = _invoke(command)
            if projection_write:
                database.verify_intents()
            event = CallEvent(result=output.value, text=output.text, fragments=output.fragments,
                              pending_paths=database.pending_paths() if projection_write else [])
        database.db.execute('RELEASE command_effect')
    except (FlowError, OSError, sqlite3.Error) as exc:
        attempted = command.snapshot.touched
        database.db.execute('ROLLBACK TO command_effect')
        database.db.execute('RELEASE command_effect')
        command.active = initial_session
        command.snapshot = Snapshot(Registry(database))
        command.snapshot.touched.update(attempted)
        event = CallEvent(error=_error(exc))
    if command.call_id is not None:
        command.snapshot.definition_reads = None
        if event.replay_of is None:
            for _, raw in reads.values():
                database.snapshot(raw)
            event = replace(event, definitions=[source for source, _ in reads.values()])
        event = replace(event, post_state=_state_evidence(command, _include_map(request)))
        journal.record_call(database, command.call_id, command.active.id if command.active else None, event)
        if digest and event.error is None and event.replay_of is None:
            journal.remember(database, request.request_id, digest, command.call_id)
    return event


def _value(value: Data) -> str:
    if value is None:
        return '—'
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    return str(value)


def _bullets(value: Data, indent: int = 0) -> list[str]:
    prefix = ' ' * indent
    lines = []
    if isinstance(value, dict):
        for key, item in value.items():
            label = str(key).replace('_', ' ').capitalize()
            if isinstance(item, (dict, list)) and item:
                lines.append(f'{prefix}- **{label}**')
                lines.extend(_bullets(item, indent + 2))
            else:
                description = _value(item) if not isinstance(item, (list, dict)) else '—'
                lines.append(f'{prefix}- **{label}** — {description}')
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, (dict, list)):
                nested = _bullets(item)
                if nested:
                    lines.append(prefix + nested[0])
                    lines.extend(prefix + '  ' + line for line in nested[1:])
            else:
                lines.append(f'{prefix}- {_value(item)}')
    else:
        lines.append(prefix + _value(value))
    return lines


def _next_command(request: Request, *parts: str) -> str:
    argv = ['flowkit', '--workspace', str(request.workspace), *parts]
    if request.session is not None:
        argv.extend(('--session', request.session))
    return f"`{shlex.join(argv)}`"


def _display_value(value: Data) -> str:
    if isinstance(value, (dict, list)):
        return '\n'.join(_bullets(value)) or ('{}' if isinstance(value, dict) else '[]')
    if value is None:
        return 'null'
    return str(value).lower() if isinstance(value, bool) else str(value)


def _work_markdown(request: Request, value: dict, additional: dict | None = None) -> str:
    name = request.operation.name
    if name == 'work.list':
        lines = [
            f"- `{work['work']}` · {work['status']} · state `{work['state']}`, revision {work['revision']}"
            for work in value['works']
        ]
        return '\n'.join([f"## Work in `{value['instance']}`", '', *(lines or ['No matching work.'])]) + '\n'
    work, owner, state = value['work'], value['instance'], value['state']
    lines = [f"**Work `{work}`** · {value['status']} · state `{state}`, revision {value['revision']}"]
    if value.get('plan'):
        revision = f", revision {value['plan_revision']}" if value.get('plan_revision') is not None else ''
        lines.append(f"Plan `{value['plan']}`, item `{value['item']}`{revision}.")
    if name == 'work.show':
        lines.extend(('### Assignment', _display_value(value['input']),
                      '### Result', _display_value(value['result'])))
        if additional:
            lines.extend(('### Additional saved fields', _display_value(additional)))
        if value['transitions']:
            actions = '\n'.join(
                f"- `{action['operation'].replace('.', ' ')}` · {action['id']} → {action['to']}"
                for action in value['transitions']
            )
            lines.extend(('### Available transitions', actions))
    elif value.get('result') is not None:
        lines.extend(('### Result', _display_value(value['result'])))
    if name == 'work.show':
        lines.append('Instructions: ' + _next_command(request, 'work', 'instructions', owner, work, '--state', state))
    return '\n\n'.join(lines) + '\n'


def _tree_line(work: dict) -> str:
    status = work.get('status_label', work['status'])
    return f"`{work['id']}` · {work['title']} · {status} · {work['current_state']}"


def _tree_list_markdown(value: dict) -> str:
    from .work_tree import markdown_tree

    title = f"## Work in `{value['instance']}`"
    tree = markdown_tree(value['works']).rstrip() or 'No matching work.'
    sections = [title]
    if 'imported' in value:
        imported = ', '.join(f'`{item}`' for item in value['imported']) or 'none'
        sections.append(f'Imported work IDs — {imported}')
    return '\n\n'.join([*sections, tree]) + '\n'


def _tree_item_markdown(value: dict) -> str:
    from .work_tree import markdown_tree

    sections = [f"**{_tree_line(value)}** · revision {value['revision']}"]
    if description := value.get('description'):
        sections.append(description)
    if question := value.get('main_question'):
        sections.append(f'**Main question** — {question}')
    if questions := value.get('questions'):
        sections.append('### Questions\n\n' + '\n'.join(f'{index}. {question}' for index, question in enumerate(questions, 1)))
    if materials := value.get('materials'):
        sections.append('### Materials\n\n' + '\n'.join(f"- `{ref['id']}@{ref['version']}`" for ref in materials))
    if outcome := value.get('outcome'):
        sections.append('### Outcome\n\n' + _display_value(outcome))
    if children := value.get('children'):
        sections.append('### Subtasks\n\n' + markdown_tree(children).rstrip())
    return '\n\n'.join(sections) + '\n'


def _tree_history_markdown(value: dict) -> str:
    heading = f"## History of `{value['work']}`"
    lines = []
    previous = {}
    for revision in value['revisions']:
        when = f" · {revision['at']}" if 'at' in revision else ''
        lines.append(f"- Revision {revision['revision']} · {revision['action']}{when} · {_tree_line(revision)}")
        changes = {
            key: revision.get(key)
            for key in ('description', 'main_question', 'questions', 'materials', 'outcome')
            if revision.get(key) != previous.get(key)
        }
        if note := revision.get('note'):
            changes['note'] = note
        lines.extend(_bullets(changes, indent=2))
        previous = revision
    return '\n'.join([heading, '', *lines]) + '\n'


def _state_markdown(request: Request, value: dict) -> str:
    instance = value['instance']
    types = []
    if 'state_types' in value:
        if state_types := value['state_types']:
            choices = []
            for kind, workflows in state_types.items():
                allowed = ', '.join(f'`{workflow}`' for workflow in workflows)
                choices.append(f'- `{kind}` · workflows {allowed}')
            types = ['### New state types (`--new-state`)', '\n'.join(choices)]
        else:
            types = ['No new state types are configured.']
    if 'states' in value:
        lines = []
        for state in value['states']:
            command = _next_command(request, 'state', instance, '--state', state['id'])
            workflows = ', '.join(f'`{workflow}`' for workflow in state.get('workflows', []))
            policy = f' · workflows {workflows}' if workflows else ''
            lines.append(f"- `{state['id']}` · {state['type']} · revision {state['revision']}{policy} · {command}")
        return '\n\n'.join([f"## State in `{instance}`", '\n'.join(lines or ['No declared state.']), *types]) + '\n'
    lines = [f"**State `{value['state']}`** · {value['type']} · revision {value['revision']}"]
    content = value['value']
    if value.get('managed'):
        if workflows := value.get('workflows'):
            allowed = ', '.join(f'`{workflow}`' for workflow in workflows)
            lines.append(f'Allowed workflows — {allowed}.')
        if work := value.get('work_summary'):
            status = f" · {work['status']}" if 'status' in work else ''
            lines.append(f"Work `{work['id']}`{status}.")
            lines.append('Read work: ' + _next_command(request, 'work', 'show', instance, work['id'],
                                                       '--state', value['state']))
        elif 'work' in content and content['work'] is None:
            lines.append('Slot is available.')
    else:
        fields = {key: item for key, item in content.items() if key != 'revision'}
        if fields:
            lines.append(_display_value(fields))
    return '\n\n'.join([*lines, *types]) + '\n'


def _roadmap_markdown(request: Request, value: dict) -> str:
    instance = value['instance']
    if 'plans' in value:
        lines = [
            f"- `{plan['id']}` · revision {plan['revision']} · {plan['active']} active, {plan['done']} done"
            for plan in value['plans']
        ]
        return '\n'.join([f"## Plans in `{instance}`", '', *(lines or ['No declared plans.'])]) + '\n'
    plan = value['plan']
    lines = [f"**Plan `{plan}`** · revision {value['revision']}"]
    if request.operation.name == 'roadmap.next':
        if value.get('item'):
            lines.append(f"Next item: `{value['item']}`.")
        elif value.get('completed'):
            lines.append('Plan complete.')
        else:
            lines.append('No item is ready.')
        if value['active']:
            lines.append('Active: ' + ', '.join(f'`{key}`' for key in value['active']) + '.')
        lines.extend(f"- `{item['id']}` waits for {', '.join(item['depends_on'])}." for item in value['blocked'])
    elif value.get('item'):
        item = value['value']
        lines.append(f"Item `{value['item']}` · {item.get('status', 'planned')}.")
        fields = {key: item[key] for key in ('title', 'work', 'depends_on', 'result') if key in item}
        if fields:
            lines.append(_display_value(fields))
    elif value.get('order'):
        items = value.get('items', {})
        lines.append('\n'.join(f"- `{key}` · {items[key].get('status', 'planned')}" if key in items else f"- `{key}`"
                               for key in value['order']))
    action = 'show' if request.operation.name == 'roadmap.next' else 'next'
    lines.append('Read plan: ' + _next_command(request, 'roadmap', action, instance, plan))
    return '\n\n'.join(lines) + '\n'


def _markdown(request: Request, result: Data, text: str | None, *, publication_pending: bool = False) -> str:
    name = request.operation.name
    if name == 'session.open':
        output = f"Opened session `{result['session']}` for `{result['instance']}`.\n"
        if 'project' in result:
            path = ' → '.join(result['route'])
            output += f"Project route — `{path}`.\n"
        executor = result.get('executor', result['instance'])
        if executor != result['instance']:
            output += f"Executor — `{executor}`.\n"
        if selection := result.get('selection'):
            output += (f"Skill — `{selection['occurrence']}` · package `{selection['package']}`"
                       f" · owner `{selection['owner']}`.\n")
        return output if text is None else output + '\n' + text
    if text is not None:
        return text
    if name in {'material.open', 'material.save'}:
        from .file_edit import markdown
        return markdown(result)
    if name in {'material.find', 'material.impact'}:
        from .navigation import markdown
        return markdown(result)
    if name == 'project.templates':
        lines = [f"## Project templates · `{result['package']}`"]
        for key, spec in result['templates'].items():
            lines.append(f"\n**`{key}`** — {spec['description']}")
            lines.extend(f"- `{path}` ← `{item['source']}` — {item['description']}"
                         for path, item in spec['files'].items())
            language = ()
            if question := spec.get('language_question'):
                lines.append(question)
                language = ('--language', 'LANGUAGE')
            lines.append(_next_command(request, 'project', 'create', result['package'], key, 'ID', 'PATH', *language))
        if not result['templates']:
            lines.append('The package has no project templates.')
        return '\n'.join(lines) + '\n'
    if name == 'project.create':
        lines = [f"`{result['id']}` · `{result['package']}` · `{result['template']}` · `{result['path']}`"]
        if language := result.get('language'):
            lines.append(f'Project language: {language}.')
        lines.extend(f'- `{path}`' for path in result['files'])
        lines.append('The project is not yet registered.')
        if not publication_pending:
            lines.append(_next_command(replace(request, session=None), 'register', result['path']))
        return '\n'.join(lines) + '\n'
    if name == 'placement.context':
        summary = {k: v for k, v in result.items() if k not in {'instructions', 'template'}}
        parts = ['## Placement context', '\n'.join(_bullets(summary)), result['instructions']]
        if result['template'] is not None:
            parts.extend(('### Template', result['template']))
        return '\n\n'.join(part for part in parts if part) + '\n'
    if name == 'diagnostic.report':
        return f"Report saved to `{result['path']}`.\n"
    if name == 'workspace.init':
        return f"Initialized `{result['workspace']}` with `{result['core']}`.\n"
    if name == 'workspace.sync':
        return f"Recovered {result['recovered']} file projection(s).\n"
    if name == 'workspace.inspect':
        lines = [f"**Workspace format** · {result['status']} · FlowKit {result['runtime_version']}"]
        if result['format_version'] is not None:
            lines.append(f"Format version {result['format_version']} · schema `{result['schema_digest']}`.")
        if result.get('pending_paths'):
            lines.append(f"{len(result['pending_paths'])} file projection(s) pending.")
            if result['status'] == 'current':
                lines.append(_next_command(request, 'workspace', 'sync'))
        elif result['status'] == 'legacy':
            lines.append(_next_command(request, 'workspace', 'adopt', '--expected-schema', result['schema_digest']))
        if result.get('reason'):
            lines.append(result['reason'])
        return '\n\n'.join(lines) + '\n'
    if name == 'workspace.adopt':
        status = 'Adopted workspace' if result['adopted'] else 'Workspace already adopted'
        return (f"**{status}** · format {result['format_version']}\n\n"
                f"Backup `{result['backup_path']}` · SHA-256 `{result['backup_digest']}`.\n")
    if name.startswith('upgrade.'):
        return _upgrade_markdown(request, result, publication_pending=publication_pending)
    if name.startswith('work.'):
        return _work_markdown(request, result)
    if name.startswith('state.'):
        return _state_markdown(request, result)
    if name.startswith('roadmap.'):
        return _roadmap_markdown(request, result)
    title = find_operation(name).description
    body = _bullets(result)
    return f'## {title}\n' + ('\n' + '\n'.join(body) + '\n' if body else '')


def _upgrade_blockers(blockers: list[dict]) -> str:
    lines = []
    for blocker in blockers:
        owner = blocker.get('instance')
        work = blocker.get('work')
        label = f"`{owner}` · " if owner else ''
        if work:
            label += f"work `{work}` ({blocker.get('status') or 'unknown stage'}) · "
        elif blocker.get('path'):
            label += f"`{blocker['path']}` · "
        action = f" · `{blocker['command']}`" if blocker.get('command') else ''
        lines.append(f"- {label}{blocker['message']}{action}")
    return '\n'.join(lines)


def _upgrade_markdown(request: Request, result: dict, *, publication_pending: bool) -> str:
    action = 'Committed' if publication_pending else 'Applied' if 'receipt_id' in result else 'Preview'
    lines = [f"**{action} package update** · `{result['from']}` → `{result['to']}`",
             'Selected — ' + ', '.join(f'`{key}`' for key in result['selected']),
             'Affected — ' + ', '.join(f'`{key}`' for key in result['affected'])]
    for instance, manifest in result['manifests'].items():
        pointers = [change['pointer'] or '/' for change in manifest['changes']]
        changes = ', '.join(f'`{pointer}`' for pointer in pointers[:5])
        more = f' and {len(pointers) - 5} more' if len(pointers) > 5 else ''
        pins = ', '.join(f'`{key}`' for key in result['preserved_pins'][instance])
        lines.append(f"`{instance}` · {changes or 'manifest bytes'}{more}." +
                     (f' Preserved — {pins}.' if pins else ''))
    changes = [entry for entry in result['native_skills']['entries'] if entry['action'] != 'keep']
    if changes:
        lines.extend(('### Native skills', '\n'.join(
            f"- {entry['action']} `{entry['instance']}` · `{entry['path']}`" for entry in changes[:5])))
        if len(changes) > 5:
            lines.append(f'{len(changes) - 5} more native file changes.')
    if result['blockers']:
        lines.extend(('### Blockers', _upgrade_blockers(result['blockers'])))
    if 'receipt_id' in result:
        lines.append(f"Receipt `{result['receipt_id']}`.")
        if not publication_pending:
            lines.append(_next_command(request, 'upgrade', 'preview', '--rollback', result['receipt_id']))
    else:
        lines.append(f"Plan `{result['plan_digest']}`.")
        if result['applicable']:
            if result['rollback_of'] is not None:
                options = ['--rollback', result['rollback_of']]
            else:
                options = ['--from', result['from'], '--to', result['to']]
                for instance in result['selected']:
                    options.extend(('--instance', instance))
                for file in request.files:
                    if file.role.startswith('candidate:'):
                        options.extend(('--candidate', f"{file.role.removeprefix('candidate:')}={file.path}"))
            lines.append(_next_command(request, 'upgrade', 'apply', *options, '--expected-plan', result['plan_digest']))
    return '\n\n'.join(lines) + '\n'


def _mutation_receipt(request: Request, event: CallEvent) -> dict[str, Data] | None:
    name = request.operation.name
    if not request.operation.write or not (
        name.startswith(('work.', 'state.', 'roadmap.', 'material.'))
        or name in {'close', 'cancel', 'instance.move', 'native_skills.sync', 'upgrade.apply'}
    ):
        return None
    if event.replay_of is not None:
        return {'status': 'replayed', 'original_call': event.replay_of}
    # The dispatcher clears earlier file intents before running this operation.
    changed = bool(event.pending_paths)
    if name == 'material.restore':
        # A restore can update the index while reusing the existing archive files.
        changed = changed or bool(event.result['restored_versions'] or event.result['restored_placements'])
    return {'status': 'saved' if changed else 'unchanged'}


def _mutation_markdown(request: Request, receipt: dict[str, Data]) -> str:
    if receipt['status'] == 'replayed':
        return 'Request replayed. The original call result was returned.'
    if receipt['status'] == 'unchanged':
        return 'Already in the requested state.'
    project = request.arguments.get('target') or request.arguments.get('instance')
    location = f' in `{project}`' if project else ''
    return f'Changes saved{location}.'


def response(request: Request, event: CallEvent, *, call_id: str | None = None,
             projection_error: dict | None = None) -> ExecutionResult:
    error = projection_error or event.error
    result = event.result
    envelope: dict[str, Data] = {'ok': error is None}
    receipt = _mutation_receipt(request, event) if error is None else None
    if error is None or projection_error is not None:
        envelope['result'] = result
    if error is not None:
        envelope['error'] = error
    if projection_error is not None:
        envelope['committed'] = True
    if receipt is not None:
        envelope['mutation'] = receipt
    if call_id is not None:
        envelope['call_id'] = call_id
    if request.format == 'yaml':
        stdout, stderr = dump(envelope), ''
    elif error is not None:
        fields = {k: v for k, v in error.items() if k not in {'code', 'message'}}
        stderr = f"Error [{error['code']}] — {error['message']}\n"
        if request.operation.name.startswith('upgrade.') and error.get('blockers'):
            stderr += _upgrade_blockers(error['blockers']) + '\n'
        elif fields:
            stderr += '\n'.join(_bullets(fields)) + '\n'
        stdout = '' if projection_error is None else _markdown(request, result, event.text, publication_pending=True)
    else:
        stdout, stderr = _markdown(request, result, event.text), ''
        if receipt is not None:
            stdout = f'{_mutation_markdown(request, receipt)}\n\n{stdout}'
    return ExecutionResult(1 if error else 0, stdout, stderr, envelope,
                           _call_id=call_id, _workspace=request.workspace if call_id else None)


def _materialize(database: Database, event: CallEvent) -> dict | None:
    if event.error or not event.pending_paths:
        return None
    try:
        with database.transaction(write=True, recover=False):
            if set(event.pending_paths) & set(database.pending_paths()):
                database.synchronize()
    except (OSError, FlowError, sqlite3.Error) as exc:
        if not set(event.pending_paths) & set(database.pending_paths()):
            return None
        details = _error(exc)
        details.update(code='publication_pending', paths=database.pending_paths(),
                       command=shlex.join(['flowkit', '--workspace', str(database.root), 'workspace', 'sync']))
        details.pop('committed', None)
        return details
    return None


def dispatch(request: Request, database: Database) -> ExecutionResult:
    """Preflight input, commit the command and journal together, then publish its response."""
    normalization_error = request.parse_error
    if normalization_error is None:
        try:
            normalize(request)
        except (OSError, FlowError) as exc:
            normalization_error = exc
    if request.operation.name == 'diagnostic.report':
        if normalization_error:
            return response(request, CallEvent(error=_error(normalization_error)))
        try:
            output = Path(request.arguments['output'])
            with database.transaction(write=False, recover=False):
                report.check_output(database, output)
                render = report.summary if request.arguments.get('summary') else report.render
                document, counts = render(database, request.arguments['session'])
            report.write(output, document)
            return response(request, CallEvent(result={'path': str(output), **counts}))
        except (OSError, FlowError, sqlite3.Error) as exc:
            return response(request, CallEvent(error=_error(exc)))
    call_id = None
    active = None
    recorded = request.session is not None or request.request_id is not None or request.operation.name == 'session.open'
    restore = request.operation.name == 'material.restore'
    try:
        if request.operation.name == 'workspace.init' or recorded or request.parent_call is not None or restore:
            with database.transaction(write=recorded or not restore, recover=False):
                if request.operation.name == 'workspace.init':
                    Registry.initialize(database)
                    journal.initialize(database)
                active = _session_for(database, request)
                if (restore or request.operation.name == 'material.save') and normalization_error is None:
                    try:
                        snapshot = Snapshot(Registry(database))
                        _check_scope(Command(request, database, snapshot, active, None), request.arguments['instance'])
                        if restore:
                            from .material_restore import collect
                            collect(snapshot, **request.arguments, capture=request.capture)
                        else:
                            from .file_edit import capture_candidate
                            capture_candidate(snapshot, request)
                    except (OSError, FlowError) as exc:
                        normalization_error = exc
                if recorded:
                    if normalization_error is None:
                        try:
                            _resolve_work_project(request, Registry(database), active)
                        except FlowError as exc:
                            normalization_error = exc
                    call_id = journal.identifier()
                    journal.prepare_call(database, call_id, request, active.id if active else None)
    except (OSError, FlowError, sqlite3.Error) as exc:
        return response(request, CallEvent(error=_error(exc)))

    try:
        with database.transaction(write=request.operation.write or recorded, recover=False):
            command = Command(request, database, Snapshot(Registry(database)), active, call_id)
            event = _domain(command, normalization_error)
    except (OSError, FlowError, sqlite3.Error) as exc:
        event = CallEvent(error=_error(exc))
        if call_id is not None:
            with database.transaction(write=True, recover=False):
                command = Command(request, database, Snapshot(Registry(database)), active, call_id)
                event = replace(event, post_state=_state_evidence(command, _include_map(request)))
                journal.record_call(database, call_id, active.id if active else None, event)

    projection_error = _materialize(database, event)
    result = response(request, event, call_id=call_id, projection_error=projection_error)
    if call_id is not None:
        projection = 'pending' if projection_error else 'synchronized' if event.pending_paths else 'none'
        with database.transaction(write=True, recover=False):
            journal.record_response(database, call_id, result, projection)
    return result
