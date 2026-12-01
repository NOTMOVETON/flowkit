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
from .registry import Registry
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
        return Scope(project=instance, instance=instance, session=self.active.id if self.active else None,
                     workspace=str(self.database.root))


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
    if name == 'context':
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
    mode = 'full' if mode == 'instructions' else mode
    return Output.rendered(skill_view(occurrence, mode, scope, snapshot, pointer=args.get('pointer', '')),
                           instance=instance, skill=args['skill'], view=mode)


def _work(command: Command, args: dict) -> Output:
    from . import work
    snapshot = command.snapshot
    name = command.request.operation.name
    if name == 'work.create':
        return Output(work.create_work(snapshot, **args))
    if name == 'work.list':
        return Output(work.list_works(snapshot, **args))
    if name == 'work.show':
        value, additional = work.saved_work_details(snapshot, **args)
        return Output(value, _work_markdown(command.request, value, additional))
    if name == 'work.instructions':
        document = snapshot.select(args['target'], args['work'], args.get('state_id'))
        selection = document.value['work']['skill']
        rendered = work.work_instructions(snapshot, **args, session=command.active.id if command.active else None)
        return Output.rendered(rendered, instance=args['target'], work=args['work'], state=document.id,
                               selection=selection, pointer=args.get('pointer'))
    argument = {key: args.pop(key) for key in ('input', 'result') if key in args}
    if 'publish' in args:
        from .materials import PublicationRequest
        publication = PublicationRequest.parse(args.pop('publish'), command.request.file('draft').raw)
    else:
        publication = None
    return Output(work.mutate_work(snapshot, **args, operation=name, argument=argument, publication=publication))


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
        'material.read': materials.read_material,
        'material.move': materials.move_material, 'material.rename': materials.rename_material,
        'material.lineage': materials.record_lineage,
    }
    result = functions[name](snapshot, **args)
    if name == 'material.read':
        for field in ('markdown', 'text', 'content'):
            if isinstance(result.get(field), str):
                return Output(result, result[field])
    return Output(result)


def _open(command: Command, args: dict) -> Output:
    project = args['instance']
    route = command.registry.route(project)
    key = journal.identifier()
    assert command.call_id is not None
    active = Session(key, project, route, args.get('parent'), command.request.parent_call, command.call_id)
    journal.start_session(command.database, active)
    command.active = active
    details = {'session': key, 'instance': project, 'route': route}
    if args.get('context'):
        from .assembly import context_view
        return Output.rendered(
            context_view(project, 'entry', command.scope(project), command.snapshot), **details)
    return Output(details)


def _invoke(command: Command) -> Output:
    request, db, registry = command.request, command.database, command.registry
    name = request.operation.name
    args = dict(request.arguments)
    for instance in dict.fromkeys(args.get(key) for key in ('instance', 'target', 'project')):
        if instance is not None:
            _check_scope(command, instance)
            command.snapshot.touch(instance)
    if name in {'workspace.init', 'extension.install'}:
        installed = []
        for index, source in enumerate(request.package_sources):
            prefix = f'package:{index}:'
            files = {file.role.removeprefix(prefix): file.raw for file in request.files if file.role.startswith(prefix)}
            installed.append(_package_result(registry.install(source, files=files)))
        if name == 'workspace.init':
            return Output({'workspace': str(db.root), 'core': request.default_core or installed[0]['id'],
                           'packages': [package['id'] for package in installed]})
        return Output(installed[0])
    if name == 'instance.register':
        record = registry.register(**args, raw=request.file('manifest').raw)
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
    if name in {'context', 'instructions'} or name.startswith('skill.'):
        return _instructions(command, args)
    if name.startswith('work.'):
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
                if name.startswith(('states/', 'roadmaps/')) or include_map and name == 'material_map'
            }
        except (OSError, FlowError) as exc:
            result[instance] = {'resources': {'id': instance, 'type': 'catalog', 'error': _error(exc)}}
    return result


def _include_map(request: Request) -> bool:
    return request.operation.name in {'material.place', 'material.move', 'material.rename', 'material.restore'} or (
        request.operation.name == 'work.finish' and 'publish' in request.arguments
    )


def _domain(command: Command, normalization_error: Exception | None) -> CallEvent:
    request, database = command.request, command.database
    initial_session = command.active
    digest = None
    database.db.execute('SAVEPOINT command_effect')
    try:
        if normalization_error is not None:
            raise normalization_error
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
    title = 'Saved work' if name == 'work.create' else 'Work'
    lines = [f"**{title} `{work}`** · {value['status']} · state `{state}`, revision {value['revision']}"]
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
    else:
        lines.append('Read work: ' + _next_command(request, 'work', 'show', owner, work, '--state', state))
    return '\n\n'.join(lines) + '\n'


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
    title = 'Saved state' if request.operation.name == 'state.replace' else 'State'
    lines = [f"**{title} `{value['state']}`** · {value['type']} · revision {value['revision']}"]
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


def _markdown(request: Request, result: Data, text: str | None) -> str:
    name = request.operation.name
    if name == 'session.open':
        output = f"Opened session `{result['session']}` for `{result['instance']}`.\n"
        return output if text is None else output + '\n' + text
    if text is not None:
        return text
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
        return _upgrade_markdown(request, result)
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


def _upgrade_markdown(request: Request, result: dict) -> str:
    action = 'Applied' if 'receipt_id' in result else 'Preview'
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


def response(request: Request, event: CallEvent, *, call_id: str | None = None,
             projection_error: dict | None = None) -> ExecutionResult:
    error = projection_error or event.error
    result = event.result
    envelope: dict[str, Data] = {'ok': error is None}
    if error is None or projection_error is not None:
        envelope['result'] = result
    if error is not None:
        envelope['error'] = error
    if projection_error is not None:
        envelope['committed'] = True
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
        stdout = '' if projection_error is None else _markdown(request, result, event.text)
    else:
        stdout, stderr = _markdown(request, result, event.text), ''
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
                document, counts = report.render(database, request.arguments['session'])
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
                if restore and normalization_error is None:
                    from .material_restore import collect

                    try:
                        snapshot = Snapshot(Registry(database))
                        _check_scope(Command(request, database, snapshot, active, None), request.arguments['instance'])
                        collect(snapshot, **request.arguments, capture=request.capture)
                    except (OSError, FlowError) as exc:
                        normalization_error = exc
                if recorded:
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
