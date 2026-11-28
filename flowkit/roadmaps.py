"""Read-only selection of planned or ad hoc work from an instance snapshot."""
from . import catalog_runtime as catalog
from .storage_error import FlowError
from .yamlio import load


CLOSED = {'done', 'skipped'}
WORK_CLOSED = CLOSED | {'finished', 'cancelled', 'accepted'}


def _read(base, name):
    path = catalog.safe_target(base, name)
    try:
        value = load(path.read_text(encoding='utf-8'))
    except OSError as exc:
        raise FlowError(f'Cannot read roadmap context resource: {name}') from exc
    if not isinstance(value, dict):
        raise FlowError(f'Expected mapping in roadmap context resource: {name}')
    return value


def _unique(items, label):
    if not isinstance(items, list):
        raise FlowError(f'{label} must be a list')
    found = {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get('id'), str) or not item['id'].strip():
            raise FlowError(f'{label} requires named mappings')
        if item['id'] in found:
            raise FlowError(f'Duplicate {label}: {item["id"]}')
        found[item['id']] = item
    return found


def _children(base, selected):
    children = []
    if selected:
        links = selected.get('children', {})
        if not isinstance(links, dict):
            raise FlowError('Work children must be a mapping')
        for child_id, link in links.items():
            if not isinstance(child_id, str) or not child_id.strip() or not isinstance(link, dict):
                raise FlowError('Children require named mappings')
            child = _read(base, link['state_file']) if 'state_file' in link else link
            if not isinstance(child, dict):
                raise FlowError('Child state must be a mapping')
            if child.get('id') != child_id:
                raise FlowError(f'Child state ID mismatch: {child_id}')
            summary = {k: child[k] for k in ('id', 'entry', 'source', 'stage', 'status', 'task', 'refs', 'waiting_for') if k in child}
            if 'entry' not in summary and isinstance(child.get('source'), dict):
                summary['entry'] = child['source'].get('entry')
            children.append(summary)
    return children


def _select(items, works, linked, entry, work, mode):
    selected = None
    choices = []
    item = None
    if mode == 'next':
        item = next((i for i in items if i.get('status') not in CLOSED and not i.get('work')), None)
    else:
        candidates = [w for w in works.values() if w.get('entry') == entry and w.get('status') not in WORK_CLOSED]
        if work is not None:
            selected = works.get(work)
            if selected not in candidates:
                raise FlowError(f'Unknown or closed work for entry {entry}: {work}')
        elif len(candidates) > 1:
            choices = [{'id': w['id'], 'title': linked.get(w['id'], {}).get('title', w.get('title', w['id']))} for w in candidates]
        elif candidates:
            selected = candidates[0]
        if selected:
            item = linked.get(selected['id'])
        elif not candidates:
            item = next((i for i in items if i.get('status') not in CLOSED and not i.get('work')), None)
    step = None
    if item and item.get('steps'):
        if selected:
            step = next((s for s in item['steps'] if s['id'] == selected.get('step')), None)
            if step is None:
                raise FlowError(f'Invalid or missing step for work: {selected["id"]}')
        else:
            step = item['steps'][0]
    elif selected and 'step' in selected:
        raise FlowError(f'Work has a dangling roadmap step: {selected["id"]}')
    return selected, choices, item, step


def _task_material(engine, instance, base, layout, package, task):
    if task is None:
        return None
    if (not isinstance(task, dict) or not isinstance(task.get('id'), str)
            or type(task.get('version')) is not int or task['version'] < 1):
        raise FlowError('Task requires an exact id and version')
    result = {'id': task['id'], 'version': task['version'], 'available': False}
    try:
        stored = engine.store.material(task['id'], task['version'])
    except FlowError:
        stored = None
    if stored and stored.get('instance') != instance:
        raise FlowError('Task material belongs to another instance')
    role = layout.get('map', {})
    reference = role.get('reference') if isinstance(role, dict) else None
    matches = []
    if reference and not stored:
        document = _read(base, reference)
        files = document.get('files', [])
        if not isinstance(files, list):
            raise FlowError('Map files must be a list')
        for entry in files:
            if not isinstance(entry, dict):
                raise FlowError('Map files require mappings')
            note = entry.get('note')
            if isinstance(note, dict) and all(note.get(k) == task[k] for k in ('id', 'version')):
                matches.append(entry)
    if len(matches) > 1:
        raise FlowError('Duplicate exact task material in map')
    text = None
    if stored:
        text = stored['markdown']
        result.update(path=stored['path'], source='store')
    elif matches:
        path = matches[0].get('path')
        target = catalog.safe_target(base, path)
        try:
            text = target.read_text(encoding='utf-8')
        except OSError as exc:
            raise FlowError(f'Cannot read task material: {path}') from exc
        result.update(path=path, source='map')
    if text is None:
        result['error'] = 'Exact task material unavailable'
        return result
    lines = text.splitlines(keepends=True)
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == '---'), None)
    if not lines or lines[0].strip() != '---' or end is None:
        raise FlowError('Task material requires closed YAML frontmatter')
    header = load(''.join(lines[1:end]))
    if not isinstance(header, dict) or any(header.get(k) != task[k] for k in ('id', 'version')):
        raise FlowError('Task material ID/version mismatch')
    kind = header.get('type')
    types = set(package['manifest']['material_types'])
    types |= {name + '@' + package['manifest']['version'] for name in types}
    from .packages import bundled_core
    types.add('core.note@' + bundled_core()['id'].split('@', 1)[1])
    if isinstance(kind, str) and '@' in kind and kind not in types:
        name, _, version = kind.partition('@')
        for installed in engine.store.list('package'):
            manifest = installed['manifest']
            if version == manifest['version'] and name in manifest['material_types']:
                types.add(kind)
                break
    if not isinstance(kind, str) or kind not in types:
        raise FlowError('Task material has unknown type')
    result.update(available=True, type=kind, text=text)
    return result


def context(engine, instance, entry, work=None, mode='resume'):
    for name, value in [('instance', instance), ('entry', entry), ('mode', mode)]:
        if not isinstance(value, str) or not value.strip():
            raise FlowError(f'{name} must be nonempty text')
    if work is not None and (not isinstance(work, str) or not work.strip()):
        raise FlowError('work must be nonempty text')
    if mode not in {'resume', 'next'}:
        raise FlowError('Roadmap mode must be resume or next')
    if mode == 'next' and work is not None:
        raise FlowError('Next mode does not accept work')
    settings = engine._instance_settings(instance)
    process = catalog.process(engine, settings)
    if not catalog.is_catalog(process) or entry not in process['skills']:
        raise FlowError(f'Unknown or unavailable entry: {entry}')
    definition = process['definitions'][entry]
    grants = {entry: {'skill': entry, 'connection': None, 'source': None}}
    for alias, call in definition.get('calls', {}).items():
        grant = {'skill': call['use'], 'connection': alias, 'source': call.get('source')}
        grants[alias] = grant
        if not call.get('source'):
            grants.setdefault(call['use'], grant)
    package = engine.store.get('package', settings['package'])
    config, base, _ = engine._config(instance)
    layout = catalog.instance_layout(package, config, base).get('roles', {})
    roles = []
    for caller in process['definitions'].values():
        for call in caller.get('calls', {}).values():
            if call['use'] == entry and not call.get('source'):
                binding = call.get('bind', {}).get('roadmap', {})
                if isinstance(binding, dict) and 'from_layout' in binding:
                    roles.append(binding['from_layout'])
    if len(set(roles)) > 1:
        raise FlowError(f'Conflicting roadmap associations for entry: {entry}')
    roadmap = None
    items = []
    if roles:
        role = layout.get(roles[0], {})
        if not isinstance(role, dict) or 'reference' not in role:
            raise FlowError(f'Missing roadmap reference for role: {roles[0]}')
        roadmap = {'role': roles[0], 'reference': role['reference']}
        items = _read(base, role['reference']).get('items', [])
    _unique(items, 'roadmap item')
    linked = {}
    for item in items:
        if item.get('work'):
            if not isinstance(item['work'], str):
                raise FlowError('Roadmap work association must be text')
            if item['work'] in linked:
                raise FlowError(f'Conflicting roadmap work association: {item["work"]}')
            linked[item['work']] = item
        steps = _unique(item.get('steps', []), 'roadmap step')
        for step in steps.values():
            if not isinstance(step.get('skill', entry), str) or step.get('skill', entry) not in grants:
                raise FlowError(f'Step skill is unavailable from entry {entry}: {step.get("skill")}')
    active_role = layout.get('active', {})
    if not isinstance(active_role, dict):
        raise FlowError('Active layout role must be a mapping')
    state_name = active_role.get('reference', 'state.yaml')
    state_path = catalog.safe_target(base, state_name)
    state = _read(base, state_name) if state_path.exists() else {}
    works = _unique(state.get('work', []), 'work')
    for work_id, linked_item in linked.items():
        linked_work = works.get(work_id)
        if not linked_work or linked_work.get('entry') != entry or linked_work.get('status') in WORK_CLOSED or linked_item.get('status') in CLOSED:
            raise FlowError(f'Invalid linked work association: {work_id}')
    for candidate in works.values():
        if 'refs' in candidate and not isinstance(candidate['refs'], list):
            raise FlowError('Work refs must be a list')
    selected, choices, item, step = _select(items, works, linked, entry, work, mode)
    children = _children(base, selected)
    requested = step.get('skill', entry) if step else entry
    if selected and not step and isinstance(selected.get('stage'), str) and selected['stage'] in grants:
        requested = selected['stage']
    grant = grants[requested]
    skill = grant['skill']
    if selected and step:
        stage = selected.get('stage')
        known = set(process['definitions']) | set(grants)
        if isinstance(stage, str) and stage in known and stage not in {requested, skill}:
            raise FlowError(f'Work stage disagrees with roadmap step: {selected["id"]}')
    task = next((owner['task'] for owner in (step, selected, item)
                 if owner and owner.get('task') is not None), None)
    task_material = _task_material(engine, instance, base, layout, package, task)
    return {'task_material': task_material, 'instance': instance, 'entry': entry, 'mode': mode, 'roadmap': roadmap,
            'connection': grant['connection'] if selected or item else None,
            'source': grant['source'] if selected or item else None,
            'choices': choices, 'work': selected, 'item': item, 'step': step, 'skill': skill if selected or item else None,
            'stage': selected.get('stage') if selected else None,
            'refs': selected.get('refs', []) if selected else [],
            'waiting_for': selected.get('waiting_for') if selected else None, 'children': children}
