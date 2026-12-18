"""Project-owned work, explicit lifecycle changes, and durable revisions."""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4

from . import work_assignment
from .database import digest
from .errors import FlowError
from .materials import parse_ref, read_record
from .registry import mapping, name
from .state import compare_revision, positive_revision
from .work_assignment import assignment_inputs as assignment_inputs
from .yamlio import dump, load

_ACTIVE = {'open', 'in_progress'}
_STATUS_LABEL = {
    'open': 'Открыто',
    'in_progress': 'В работе',
    'done': 'Выполнено',
    'cancelled': 'Отменено',
}
_FIELDS = {'title', 'description', 'main_question', 'questions', 'current_state', 'materials'}
_LEGACY_OPEN = {'open', 'ready', 'planned', 'new', 'queued', 'pending'}
_LEGACY_DONE = {'done', 'closed', 'finished', 'completed', 'accepted', 'verified', 'reported', 'observed'}
_LEGACY_CANCELLED = {'cancelled', 'canceled', 'abandoned'}


def enabled(snapshot, target):
    return 'work_tree' in snapshot.config(target)


def _path(snapshot, target):
    resources = snapshot.resources(target)
    if 'works/tree' not in resources:
        raise FlowError('work_tree_not_configured', f'No project work tree configured for {target}', instance=target)
    return resources['works/tree']['path']


def _text(value, field, *, multiline=False):
    if not isinstance(value, str) or not value.strip() or not multiline and len(value.strip().splitlines()) != 1:
        kind = 'a nonempty string' if multiline else 'one nonempty line'
        raise FlowError('invalid_work', f'{field} must be {kind}', field=field)
    return value.strip()


def _time():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _references(snapshot, value):
    if not isinstance(value, list):
        raise FlowError('invalid_work', 'materials must be a list of exact material references', field='materials')
    refs = []
    for item in value:
        ref = parse_ref(item)
        if ref['kind'] != 'note':
            raise FlowError('invalid_material_ref', 'Work materials must identify exact note revisions', ref=ref)
        read_record(snapshot, ref['id'], ref['version'])
        refs.append(ref)
    return refs


def _fields(snapshot, target, value, *, creating=False, check_scope=None):
    original = mapping(value, 'work input')
    allowed = _FIELDS | {'assignment'}
    if creating:
        allowed.add('name')
    if extra := sorted(original.keys() - allowed):
        raise FlowError('invalid_work', f'Unknown work fields: {", ".join(extra)}', fields=extra)
    result = {}
    if creating:
        result.update(description=None, main_question=None, questions=[], materials=[])
    for key in ('title', 'current_state'):
        if creating or key in original:
            result[key] = _text(original.get(key), key)
    for key in ('description', 'main_question'):
        if key in original:
            value = original[key]
            result[key] = None if value is None else _text(value, key, multiline=key == 'description')
    if 'questions' in original:
        questions = original['questions']
        if not isinstance(questions, list):
            raise FlowError('invalid_work', 'questions must be an ordered list', field='questions')
        result['questions'] = [_text(question, 'questions') for question in questions]
    if 'materials' in original:
        result['materials'] = _references(snapshot, original['materials'])
    if 'assignment' in original:
        result['assignment'] = work_assignment.bind(snapshot, target, original['assignment'], check_scope=check_scope)
    return result


def _terminal_outcome(snapshot, value):
    if isinstance(value, dict):
        if value.keys() - {'text', 'materials'}:
            raise FlowError('invalid_work', 'outcome accepts text and materials', field='outcome')
        return {'text': _text(value.get('text'), 'outcome.text', multiline=True),
                'materials': _references(snapshot, value.get('materials', []))}
    return _text(value, 'outcome', multiline=True)


def _legacy_status(snapshot, target, subject):
    status = subject.get('status')
    transitions = {}
    key = subject.get('process')
    address = subject.get('process_definition')
    if isinstance(key, str) and isinstance(address, str):
        from .work import _workflow

        try:
            _, workflow = _workflow(snapshot, target, key, address)
        except FlowError:
            pass
        else:
            status = subject.get(workflow.get('binding', {}).get('status', 'status'), status)
            if status == workflow.get('initial'):
                return 'open', status
            transitions = workflow.get('transitions', {})
    if not isinstance(status, str):
        return 'open', status
    if status in _LEGACY_OPEN:
        return 'open', status
    if status in _LEGACY_DONE:
        return 'done', status
    if status in _LEGACY_CANCELLED:
        return 'cancelled', status
    if not any(rule['from'] == status for rule in transitions.values()) and any(
        rule['to'] == status and rule['operation'] == 'work.finish' for rule in transitions.values()
    ):
        return 'done', status
    return 'in_progress', status


def _legacy_field(subject, assignment, *keys):
    for source in (subject, assignment):
        for key in keys:
            value = source.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def _legacy_node(snapshot, target, doc, subject, identifier):
    status, original_status = _legacy_status(snapshot, target, subject)
    assignment = subject.get('input')
    if not isinstance(assignment, dict):
        assignment = {}
    title = _legacy_field(subject, assignment, 'title', 'objective') or subject['id']
    description = _legacy_field(subject, assignment, 'description', 'objective')
    question = _legacy_field(subject, assignment, 'main_question', 'question')
    situation = _legacy_field(subject, assignment, 'current_state', 'situation')
    if not situation:
        situation = f'Исходное состояние — {doc.id}, статус — {original_status or "не указан"}.'
    questions = assignment.get('questions')
    if not isinstance(questions, list) or not all(isinstance(item, str) for item in questions):
        questions = []
    raw = snapshot.read(target, doc.path)
    legacy = {'id': subject['id'], 'instance': target, 'state': doc.id, 'path': doc.path, 'digest': digest(raw),
              'revision': doc.value['revision'], 'status': original_status, 'value': deepcopy(doc.value)}
    return {'id': identifier, 'name': identifier, 'parent': None, 'title': ' '.join(title.splitlines()),
            'description': description, 'main_question': question, 'questions': questions,
            'current_state': ' '.join(situation.splitlines()), 'materials': [],
            'status': status, 'outcome': deepcopy(subject.get('result')) if status not in _ACTIVE else None,
            'revision': 1, 'action': 'migrate', 'legacy': legacy}


def _legacy_entries(snapshot, target, tree):
    from .work import _works

    imported = []
    retained = {(item['legacy']['state'], item['legacy']['id'])
                for item in tree.current.values() if 'legacy' in item}
    for doc, subject in _works(snapshot, target):
        old_id = name(subject.get('id'), 'legacy work ID')
        if (doc.id, old_id) in retained:
            continue
        identifier = old_id
        suffix = 0
        while identifier in tree.current or identifier in tree.paths:
            suffix += 1
            identifier = f'{old_id}-{suffix}'
        node = _legacy_node(snapshot, target, doc, subject, identifier)
        tree.add(node)
        imported.append(identifier)
    return imported


def _revision_record(value, identifier, number=None, *, compact=False):
    item = mapping(value, 'work revision')
    revision = positive_revision(item.get('revision'))
    if (item.get('id') != identifier or number is not None and revision != number
            or not isinstance(item.get('status'), str) or item['status'] not in _STATUS_LABEL
            or not isinstance(item.get('action'), str) or not _FIELDS <= item.keys()
            or 'parent' not in item or 'outcome' not in item):
        raise FlowError('invalid_work_tree', f'Invalid work revision for {identifier}', work=identifier)
    if 'deferred' in item and (type(item['deferred']) is not bool
                               or item['deferred'] and item['status'] != 'in_progress'):
        raise FlowError('invalid_work_tree', f'Invalid deferred flag for {identifier}', work=identifier)
    if compact:
        previous = item.get('previous')
        valid_digest = (isinstance(previous, str) and len(previous) == 64
                        and all(char in '0123456789abcdef' for char in previous))
        if (revision == 1 and previous is not None) or (revision > 1 and not valid_digest):
            raise FlowError('invalid_work_tree', f'Invalid previous revision digest for {identifier}',
                            work=identifier, revision=revision)
    if 'legacy' in item:
        old = mapping(item['legacy'], 'legacy work provenance')
        if not {'id', 'state', 'path', 'digest', 'value'} <= old.keys():
            raise FlowError('invalid_work_tree', f'Incomplete legacy provenance for {identifier}', work=identifier)
    return item


class _Tree:
    def __init__(self, value):
        self.current = {}
        self.children = defaultdict(list)
        self.paths = {}
        self.own_paths = {}
        value = mapping(value, 'work tree')
        if value.keys() != {'format', 'works'} or type(value['format']) is not int or value['format'] not in (1, 2):
            raise FlowError('invalid_work_tree', 'Expected work tree format 1 or 2')
        self.format = value['format']
        self.works = mapping(value['works'], 'work records')
        for identifier, records in self.works.items():
            name(identifier, 'work ID')
            if self.format == 2:
                self.current[identifier] = _revision_record(records, identifier, compact=True)
                continue
            if not isinstance(records, list) or not records:
                raise FlowError('invalid_work_tree', 'Expected a nonempty work revision list', work=identifier)
            for number, item in enumerate(records, 1):
                _revision_record(item, identifier, number)
            self.current[identifier] = records[-1]
        for identifier, node in self.current.items():
            parent = node['parent']
            if parent is not None and (not isinstance(parent, str) or parent not in self.current):
                raise FlowError('invalid_work_tree', f'Unknown parent for {identifier}', work=identifier, parent=parent)
            self.children[parent].append(identifier)
        queue = list(self.children[None])
        for identifier in queue:
            node = self.current[identifier]
            self._register_path(identifier, node)
            queue.extend(self.children[identifier])
        if len(queue) != len(self.current):
            raise FlowError('invalid_work_tree', 'Work tree contains a parent cycle')

    def _register_path(self, identifier, node):
        local = name(node.get('name'), 'work name')
        parent = node['parent']
        path = local if parent is None else f'{self.own_paths[parent]}/{local}'
        if path in self.paths or path in self.current and path != identifier:
            raise FlowError('work_exists', f'Work name already exists: {path}', work=identifier, path=path)
        self.paths[path] = identifier
        self.own_paths[identifier] = path

    def add(self, node):
        identifier = node['id']
        if identifier in self.current or identifier in self.paths:
            raise FlowError('work_exists', f'Work ID already exists: {identifier}', work=identifier)
        self._register_path(identifier, node)
        self.children[node['parent']].append(identifier)
        self.current[identifier] = node
        self.works[identifier] = node if self.format == 2 else [node]

    def resolve(self, reference):
        if not isinstance(reference, str) or not reference:
            raise FlowError('invalid_work', 'Select a work ID or path', work=reference)
        identifier = self.paths.get(reference, reference)
        if identifier not in self.current:
            raise FlowError('unknown_work', f'Unknown work {reference}', work=reference)
        return self.current[identifier]

    def record(self, identifier, *, include_children=True):
        record = self.current[identifier]
        result = {key: deepcopy(value) for key, value in record.items() if key not in {'action', 'note', 'at'}} | {
            'path': self.own_paths[identifier],
            'status_label': 'Отложено' if record.get('deferred') else _STATUS_LABEL[record['status']],
        }
        if include_children:
            result['children'] = [self.record(child) for child in self.children[identifier]]
        return result

    def replace(self, node, action, changes):
        identifier = node['id']
        updated = {key: value for key, value in node.items() if key != 'note'}
        updated.update(changes, revision=node['revision'] + 1, action=action, at=_time())
        if not updated.get('deferred'):
            updated.pop('deferred', None)
        self.current[identifier] = updated
        if self.format == 1:
            self.works[identifier].append(updated)
            return None
        previous = dump(node).encode('utf-8')
        updated['previous'] = digest(previous)
        self.works[identifier] = updated
        return previous

    def save(self, snapshot, target, path, *, omit=(), previous=None):
        omitted = set(omit)
        works = {identifier: records for identifier, records in self.works.items() if identifier not in omitted}
        snapshot.save_bytes(target, path, dump({'format': self.format, 'works': works}).encode('utf-8'))
        if previous is not None:
            snapshot.registry.store.snapshot(previous)

    def history(self, store, identifier):
        if self.format == 1:
            return deepcopy(self.works[identifier])
        item = self.current[identifier]
        revisions = [item]
        for number in range(item['revision'] - 1, 0, -1):
            previous = item['previous']
            item = _revision_record(load(store.captured(previous), source=f'snapshot:{previous}'),
                                    identifier, number, compact=True)
            revisions.append(item)
        return deepcopy(list(reversed(revisions)))


def _read(snapshot, target):
    path, tree = _stored(snapshot, target)
    imported = _legacy_entries(snapshot, target, tree) if tree.format == 1 else []
    return path, tree, imported


def _stored(snapshot, target):
    path = _path(snapshot, target)
    raw = snapshot.read_optional(target, path)
    return path, _Tree(load(raw, source=path) if raw is not None else {'format': 1, 'works': {}})


def _show(target, tree, identifier):
    return {'instance': target, **tree.record(identifier)}


def _list(target, tree, include_closed):
    return {'instance': target, 'works': [
        tree.record(identifier) for identifier in tree.children[None]
        if include_closed or tree.current[identifier]['status'] in _ACTIVE
    ]}


def _require_import(target, identifier, imported):
    if identifier in imported:
        raise FlowError('work_migration_required', f'Import {identifier} before changing its work tree',
                        work=identifier, command=f'flowkit work migrate {target}')


def create_work(snapshot, target, *, input, parent=None, work_id=None, check_scope=None):
    path, tree, imported = _read(snapshot, target)
    fields = _fields(snapshot, target, input, creating=True, check_scope=check_scope)
    identifier = name(work_id, 'work ID') if work_id is not None else uuid4().hex[:8]
    if work_id is None:
        while identifier in tree.current or identifier in tree.paths:
            identifier = uuid4().hex[:8]
    local = name(input.get('name', identifier), 'work name')
    parent_id = None
    if parent is not None:
        parent_record = tree.resolve(parent)
        parent_id = parent_record['id']
        _require_import(target, parent_id, imported)
        if parent_record['status'] not in _ACTIVE:
            raise FlowError('work_closed', f'Parent work is closed: {parent_id}', work=parent_id)
    tree.add({'id': identifier, 'name': local, 'parent': parent_id, **fields,
              'status': 'open', 'outcome': None, 'revision': 1, 'action': 'create', 'at': _time()})
    tree.save(snapshot, target, path, omit=imported)
    return _show(target, tree, identifier)


def show_work(snapshot, target, work):
    _, tree, _ = _read(snapshot, target)
    return _show(target, tree, tree.resolve(work)['id'])


def assignment_details(snapshot, target, work):
    if not enabled(snapshot, target):
        return None
    _, tree = _stored(snapshot, target)
    try:
        node = tree.resolve(work)
    except FlowError as exc:
        if exc.code != 'unknown_work':
            raise
        return None
    if 'assignment' not in node:
        return None
    return work_assignment.restore(snapshot, target, tree.record(node['id'], include_children=False))


def list_works(snapshot, target, *, include_closed=False):
    if not enabled(snapshot, target):
        return {'instance': target, 'works': []}
    _, tree, _ = _read(snapshot, target)
    return _list(target, tree, include_closed)


def work_history(snapshot, target, work):
    _, tree, _ = _read(snapshot, target)
    identifier = tree.resolve(work)['id']
    return {'instance': target, 'work': identifier, 'revisions': tree.history(snapshot.registry.store, identifier)}


def _at_revision(tree, work, revision):
    node = tree.resolve(work)
    compare_revision(node['revision'], revision, f"work {node['id']}")
    return node


def update_work(snapshot, target, work, *, revision, input, check_scope=None):
    path, tree, imported = _read(snapshot, target)
    node = _at_revision(tree, work, revision)
    _require_import(target, node['id'], imported)
    if not (changes := _fields(snapshot, target, input, check_scope=check_scope)):
        raise FlowError('invalid_work', 'Supply at least one work field to update', work=node['id'])
    previous = tree.replace(node, 'update', changes)
    tree.save(snapshot, target, path, omit=imported, previous=previous)
    return _show(target, tree, node['id'])


def change_work_status(snapshot, target, work, *, revision, status, outcome=None, note=None):
    path, tree, imported = _read(snapshot, target)
    node = _at_revision(tree, work, revision)
    identifier = node['id']
    _require_import(target, identifier, imported)
    if node['status'] not in _ACTIVE:
        raise FlowError('work_closed', f'Work is closed: {identifier}', work=identifier)
    deferring = status == 'deferred' and node['status'] == 'in_progress' and not node.get('deferred')
    resuming = status == 'in_progress' and node.get('deferred')
    if not (deferring or resuming or isinstance(status, str) and status in _STATUS_LABEL and status != node['status']):
        raise FlowError('invalid_work_status', f'Invalid status change for {identifier}: {status}', work=identifier)
    if deferring:
        status = node['status']
    if status not in _ACTIVE:
        active = [child for child in tree.children[identifier] if tree.current[child]['status'] in _ACTIVE]
        if active:
            raise FlowError('active_work_children', f'Work {identifier} has active children', work=identifier,
                            children=active)
        outcome = _terminal_outcome(snapshot, outcome)
    elif outcome is not None:
        raise FlowError('invalid_work', 'Outcome is recorded when closing or cancelling work', work=identifier)
    changes = {'status': status, 'outcome': outcome, 'deferred': deferring}
    if note is not None or deferring:
        changes['note'] = _text(note, 'note', multiline=True)
        if status in _ACTIVE:
            changes['current_state'] = ' '.join(changes['note'].splitlines())
    previous = tree.replace(node, 'status', changes)
    tree.save(snapshot, target, path, omit=imported, previous=previous)
    return _show(target, tree, identifier)


def migrate_works(snapshot, target):
    path, tree = _stored(snapshot, target)
    imported = _legacy_entries(snapshot, target, tree)
    if imported:
        at = _time()
        for identifier in imported:
            tree.current[identifier]['at'] = at
        tree.save(snapshot, target, path)
    return {**_list(target, tree, True), 'imported': imported}


def stored_works(snapshot, target):
    return _stored(snapshot, target)[1].current if enabled(snapshot, target) else {}


def stored_work(snapshot, target, identifier, *, allow_path=False):
    if not enabled(snapshot, target):
        return None
    _, tree = _stored(snapshot, target)
    key = tree.paths.get(identifier, identifier) if allow_path else identifier
    return tree.current.get(key)


def migrated_work(snapshot, target, identifier, state_id, state_path):
    if not enabled(snapshot, target):
        return None
    _, tree = _stored(snapshot, target)
    for item in tree.current.values():
        legacy = item.get('legacy')
        if legacy and (legacy.get('instance', target), legacy['id'], legacy['state'], legacy['path']) == (
            target, identifier, state_id, state_path
        ):
            return item
    return None


def validate_tree(snapshot, target):
    _stored(snapshot, target)


def markdown_tree(works):
    lines = []
    pending = [(work, 0) for work in reversed(works)]
    while pending:
        work, level = pending.pop()
        indent = '  ' * level
        lines.append(f"{indent}- **{work['title']}** — {work['status_label']} · `{work['id']}`")
        lines.append(f"{indent}  {work['current_state']}")
        outcome = work['outcome']
        if isinstance(outcome, dict) and isinstance(outcome.get('text'), str):
            outcome = outcome['text']
        if isinstance(outcome, str):
            lines.append(f"{indent}  Итог — {' '.join(outcome.splitlines())}")
        elif outcome is not None:
            lines.append(f'{indent}  Итог сохранён в исходной записи.')
        pending.extend((child, level + 1) for child in reversed(work['children']))
    return '\n'.join(lines)


def _overview(snapshot, target, works):
    from .roadmaps import overview_plans

    result = {'instance': target, 'current': [], 'open': [], 'deferred': [],
              'plans': overview_plans(snapshot, target, works)}
    for node in works.values():
        if node['status'] in _ACTIVE:
            bucket = 'deferred' if node.get('deferred') else 'current' if node['status'] == 'in_progress' else 'open'
            result[bucket].append({key: node[key] for key in ('id', 'title', 'revision', 'current_state', 'parent')})
    return result


def overview(snapshot, target):
    works = _read(snapshot, target)[1].current if enabled(snapshot, target) else {}
    return _overview(snapshot, target, works)


def markdown_overview(value):
    sections = ['## Работы']
    for bucket, title in (('current', 'В работе'), ('open', 'Открытые'), ('deferred', 'Отложенные')):
        if value[bucket]:
            lines = [f'### {title}', '']
            for work in value[bucket]:
                parent = f" · родитель `{work['parent']}`" if work['parent'] is not None else ''
                lines.append(f"- `{work['id']}` · **{work['title']}** · ревизия {work['revision']}{parent}"
                             f" — {work['current_state']}")
            sections.append('\n'.join(lines))
    if len(sections) == 1:
        sections.append('Открытых работ нет.')
    if value['plans']:
        lines = ['### Планы', '']
        for plan in value['plans']:
            next_item = f"`{plan['next']}`" if plan['next'] is not None else 'нет'
            lines.append(f"- `{plan['id']}` · ревизия {plan['revision']} · следующий: {next_item}")
            for item in plan['items']:
                title = f" · {item['title']}" if 'title' in item else ''
                work = f" · работа `{item['work']}`" if item.get('work') else ''
                lines.append(f"  - `{item['id']}`{title} · {item['status']}{work}")
        sections.append('\n'.join(lines))
    return '\n\n'.join(sections)


def context_fragment(snapshot, target, scope):
    if not enabled(snapshot, target):
        return None
    from .resolver import Resolver
    from .contracts import Owner

    path, tree, _ = _read(snapshot, target)
    if tree.format == 2:
        value = _overview(snapshot, target, tree.current)
        fragment = {'text': markdown_overview(value), 'overview': value}
    else:
        works = _list(target, tree, False)['works']
        fragment = {'text': '## Работы\n\n' + (markdown_tree(works) or 'Открытых работ нет.'), 'works': works}
    if snapshot.read_optional(target, path) is not None:
        resource = Resolver(snapshot.registry).read(Owner('instance', target, path), snapshot)
        if scope.session is not None:
            snapshot.registry.store.snapshot(resource.raw)
        fragment['origin'] = resource.source()
    return fragment
