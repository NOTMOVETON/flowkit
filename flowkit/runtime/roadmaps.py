"""Named roadmaps with explicit order, dependencies, and protected work links."""
from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

from .errors import FlowError
from .materials import check_refs, parse_ref
from .registry import mapping, name
from .state import compare_revision, positive_revision
from .work_tree import stored_work


_PROTECTED = ('work', 'process', 'status', 'result', 'refs')


def _item(items, item):
    if item not in items:
        raise FlowError('unknown_plan_item', f'Unknown roadmap item: {item}', item=item)
    return items[item]


def _dependencies(items, item):
    return item.get('depends_on', [])


def unsatisfied(items, item):
    return [dep for dep in _dependencies(items, item)
            if _item(items, dep).get('status') != 'done']


def order_of(plan):
    return list(plan.get('order', plan['items']))


def _acyclic(dependencies):
    visiting = set()
    visited = set()
    for first in dependencies:
        stack = [(first, False)]
        while stack:
            item, completed = stack.pop()
            if completed:
                visiting.remove(item)
                visited.add(item)
            elif item not in visited:
                if item in visiting:
                    raise FlowError('roadmap_cycle', f'Roadmap dependencies cycle through {item}', item=item)
                visiting.add(item)
                stack.append((item, True))
                stack.extend((dep, False) for dep in reversed(dependencies[item]))


def validate_plan(snapshot, instance, plan_id, value, *, verify_links=False, provisional=()):
    items = mapping(value.get('items'), f'roadmap {plan_id} items')
    order = value.get('order', list(items))
    if not isinstance(order, list) or not all(isinstance(id, str) for id in order) or (
            len(order) != len(items) or set(order) != set(items)):
        raise FlowError('invalid_roadmap', 'Roadmap order must name every item once', plan=plan_id)
    if 'revision' in value:
        positive_revision(value['revision'], f'{plan_id}.revision')
    for cursor in ('current', 'next'):
        target = value.get(cursor)
        if target is not None and (not isinstance(target, str) or target not in items):
            raise FlowError('unknown_plan_item', f'Roadmap {cursor} names a missing item: {target}', item=target)
    dependencies = {}
    bound = set()
    for id, item in items.items():
        name(id, 'roadmap item ID')
        item = mapping(item, f'roadmap item {id}')
        if 'id' in item and item['id'] != id:
            raise FlowError('invalid_roadmap', 'Roadmap item cannot change its ID', item=id)
        for field in ('kind', 'status', 'process'):
            if field in item:
                name(item[field], f'roadmap item {id}.{field}')
        if 'title' in item and not isinstance(item['title'], str):
            raise FlowError('invalid_roadmap', 'Roadmap item title must be a string', item=id)
        deps = item.get('depends_on', [])
        if not isinstance(deps, list) or not all(isinstance(dep, str) for dep in deps):
            raise FlowError('invalid_roadmap', 'Roadmap dependencies must be a list of IDs', item=id)
        if id in deps or len(set(deps)) != len(deps):
            raise FlowError('invalid_roadmap', 'Roadmap dependencies must be unique and exclude the item', item=id)
        if absent := sorted(set(deps) - set(items)):
            raise FlowError('unknown_plan_item', f'Unknown dependencies for {id}', item=id, dependencies=absent)
        dependencies[id] = deps
        if 'refs' in item:
            if not isinstance(item['refs'], list):
                raise FlowError('invalid_roadmap', 'Roadmap refs must be a list', item=id)
            for ref in item['refs']:
                if not isinstance(ref, dict) or parse_ref(ref)['kind'] != 'note':
                    raise FlowError('invalid_material_ref', 'Roadmap refs must identify exact note revisions', item=id)
        check_refs(snapshot, instance, {k: item[k] for k in ('refs', 'result', 'task') if k in item},
                   provisional=provisional)
        if item.get('work') is not None:
            work = name(item['work'], 'work ID')
            if work in bound:
                raise FlowError('invalid_roadmap', f'Work {work} is bound to more than one plan item', work=work)
            bound.add(work)
            if verify_links:
                _verify_link(snapshot, instance, plan_id, id, item, work)
    _acyclic(dependencies)


def _verify_link(snapshot, instance, plan_id, item_id, item, work):
    stored = stored_work(snapshot, instance, work)
    if stored is not None and 'legacy' not in stored:
        return
    try:
        linked = snapshot.select(instance, work).value['work']
    except FlowError as exc:
        if exc.code != 'unknown_work' or stored is None:
            raise
        linked = stored['legacy']['value']['work']
    link = linked.get('plan_item')
    if (linked['process'] != item.get('process') or
            link is not None and link != {'plan': plan_id, 'item': item_id}):
        raise FlowError('roadmap_binding', f'Work {work} does not belong to item {item_id}', work=work, item=item_id)


def _get(snapshot, instance, plan):
    doc = snapshot.document(instance, f'roadmaps/{plan}')
    validate_plan(snapshot, instance, plan, doc.value)
    return doc


def _record(instance, doc, item=None):
    value = doc.value
    result = {'instance': instance, 'plan': doc.id, 'path': doc.path, 'revision': value['revision'],
              'order': order_of(value)}
    if item is None:
        result.update(deepcopy(value))
    else:
        result.update({'item': item, 'value': deepcopy(_item(value['items'], item))})
    return result


def list_plans(snapshot, instance):
    plans = []
    for resource in snapshot.resources(instance):
        if not resource.startswith('roadmaps/'):
            continue
        plan = resource.split('/', 1)[1]
        doc = _get(snapshot, instance, plan)
        items = doc.value['items'].values()
        plans.append({'id': plan, 'path': doc.path, 'revision': doc.value['revision'],
                      'items': len(items), 'active': sum(item.get('status') == 'active' for item in items),
                      'done': sum(item.get('status') == 'done' for item in items),
                      'command': f'flowkit roadmap show {instance} {plan}'})
    return {'instance': instance, 'plans': plans}


def get_plan(snapshot, instance, plan, item=None):
    result = _record(instance, _get(snapshot, instance, plan), item)
    result['next_action'] = f'flowkit roadmap next {instance} {plan}'
    return result


def next_item(snapshot, instance, plan):
    doc = _get(snapshot, instance, plan)
    value = doc.value
    items = value['items']
    current = value.get('current')
    terminal = current is not None and items[current].get('kind') == 'terminal'
    cursor = value.get('next')
    order = order_of(value)
    if cursor in order:
        order.remove(cursor)
        order.insert(0, cursor)
    result = {'instance': instance, 'plan': plan, 'revision': value['revision'],
              'active': [id for id in order if items[id].get('status') == 'active'],
              'item': None, 'blocked': [], 'completed': terminal or all(item.get('status') == 'done' for item in items.values())}
    if terminal:
        return result
    for id in order:
        item = items[id]
        if item.get('status', 'planned') != 'planned' or item.get('work'):
            continue
        blocked = unsatisfied(items, item)
        if blocked:
            result['blocked'].append({'id': id, 'depends_on': blocked})
        elif result['item'] is None:
            result.update({'item': id, 'value': deepcopy(item), 'depends_on': list(item.get('depends_on', [])),
                           'next_action': f'flowkit roadmap show {instance} {plan} --item {id}'})
    return result


def _editable(snapshot, instance, plan, revision):
    doc = _get(snapshot, instance, plan)
    compare_revision(doc.value['revision'], revision, doc.resource)
    return doc, deepcopy(doc.value)


def _save(snapshot, instance, doc, value, item=None):
    value['revision'] = doc.value['revision'] + 1
    validate_plan(snapshot, instance, doc.id, value, verify_links=True)
    snapshot.save(instance, doc, value)
    return _record(instance, doc, item)


def _protect(snapshot, instance, previous, replacement, item_id):
    if previous.get('work') is None:
        return
    if (stored := stored_work(snapshot, instance, previous['work'])) is not None:
        legacy = stored.get('legacy')
        if legacy is None or f"states/{legacy['state']}" not in snapshot.resources(instance):
            return
    if replacement is None or any(previous.get(k) != replacement.get(k) for k in _PROTECTED):
        raise FlowError('managed_plan_item', f'Use the linked work to change item {item_id}',
                        item=item_id, work=previous['work'])


def add_item(snapshot, instance, plan, *, revision, value, before=None):
    doc, updated = _editable(snapshot, instance, plan, revision)
    created = deepcopy(mapping(value, 'new roadmap item'))
    id = name(created.pop('id', uuid4().hex), 'roadmap item ID')
    if 'revision' in created:
        raise FlowError('invalid_roadmap', 'Item revision is managed by the roadmap', item=id)
    items = updated['items']
    if id in items:
        raise FlowError('plan_item_exists', f'Roadmap item already exists: {id}', item=id)
    order = order_of(updated)
    if before is None:
        order.append(id)
    else:
        _item(items, before)
        order.insert(order.index(before), id)
    items[id] = created
    updated['order'] = order
    return _save(snapshot, instance, doc, updated, id)


def update_item(snapshot, instance, plan, item, *, revision, value):
    doc, updated = _editable(snapshot, instance, plan, revision)
    old = _item(updated['items'], item)
    changes = deepcopy(mapping(value, 'roadmap item changes'))
    if {'id', 'revision'} & changes.keys():
        raise FlowError('invalid_roadmap', 'Item ID and revision are managed by the roadmap', item=item)
    replacement = {**old, **changes}
    _protect(snapshot, instance, old, replacement, item)
    updated['items'][item] = replacement
    return _save(snapshot, instance, doc, updated, item)


def reorder_item(snapshot, instance, plan, item, *, revision, before=None, after=None, first=False, last=False):
    doc, updated = _editable(snapshot, instance, plan, revision)
    _item(updated['items'], item)
    positions = [before is not None, after is not None, first, last]
    if positions.count(True) != 1 or item in (before, after):
        raise FlowError('invalid_arguments', 'Select one valid reorder destination', item=item)
    order = order_of(updated)
    order.remove(item)
    if before is not None:
        _item(updated['items'], before)
        position = order.index(before)
    elif after is not None:
        _item(updated['items'], after)
        position = order.index(after) + 1
    else:
        position = 0 if first else len(order)
    order.insert(position, item)
    updated['order'] = order
    return _save(snapshot, instance, doc, updated, item)


def replace_plan(snapshot, instance, plan, *, revision, value):
    doc, old = _editable(snapshot, instance, plan, revision)
    replacement = deepcopy(mapping(value, 'replacement roadmap'))
    new_items = mapping(replacement.get('items'), 'replacement roadmap items')
    for id, item in old['items'].items():
        _protect(snapshot, instance, item, new_items.get(id), id)
    return _save(snapshot, instance, doc, replacement)


def prepare_binding(snapshot, instance, plan, item_id, expected_revision, workflow, work_id):
    doc, updated = _editable(snapshot, instance, plan, expected_revision)
    item = _item(updated['items'], item_id)
    if item.get('status', 'planned') != 'planned' or item.get('work') or item.get('kind') == 'terminal':
        raise FlowError('plan_item_unavailable', f'Roadmap item is not open: {item_id}', item=item_id)
    if item.get('process') not in (None, workflow):
        raise FlowError('roadmap_binding', f'Roadmap item {item_id} requires workflow {item["process"]}', item=item_id)
    if blocked := unsatisfied(updated['items'], item):
        raise FlowError('plan_item_blocked', f'Roadmap item {item_id} has unfinished dependencies', depends_on=blocked)
    updated['revision'] += 1
    item.update({'work': work_id, 'process': workflow, 'status': 'active'})
    return doc, updated
