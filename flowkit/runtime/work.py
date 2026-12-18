"""Saved task selection and guarded, schema-checked workflow transitions."""
from __future__ import annotations

from copy import deepcopy
import re
from uuid import uuid4

from .assembly import select_occurrence, skill_view
from .occurrence import restore_occurrence
from .contracts import Owner, Scope
from .errors import FlowError
from .materials import PublicationRequest, apply_placement, check_refs, prepare_placement
from .registry import mapping, name
from .resolver import Resolver, section
from .roadmaps import prepare_binding, unfinished_dependencies, validate_plan
from .schema import validate, validate_schema
from .state import compare_revision
from .yamlio import load


_OPERATIONS = {'work.begin', 'work.advance', 'work.finish'}
_PATH = re.compile(r'(?:argument|state)(?:\.[\w-]+)+')
_GUARD = re.compile(r'((?:argument|state)(?:\.[\w-]+)+)\s*(==|!=)\s*(.+)', re.S)
_IMMUTABLE = {'id', 'process', 'process_definition', 'skill', 'plan_item'}


def _scoped_workflow(snapshot, instance, address):
    if not isinstance(address, str) or not address.startswith('pkg:') or '/' not in address:
        raise FlowError('workflow_definition_missing', 'Work has no exact package workflow address', address=address)
    key, _, path = address[4:].partition('/')
    owner = Owner('package', key, path.split('#', 1)[0])
    return Resolver(snapshot.registry).resolve(address, owner, Scope(instance, instance), snapshot)


def _status(value, field):
    if not isinstance(value, str) or not value.strip():
        raise FlowError('invalid_workflow', f'{field} must be a nonempty status', field=field)
    return value


def _workflow(snapshot, instance, workflow, saved=None):
    workflow = name(workflow, 'workflow')
    if saved is not None:
        resource = _scoped_workflow(snapshot, instance, saved)
    else:
        registry = snapshot.registry
        package_key = registry.instance(instance)['config']['extension']
        package = registry.package(package_key)
        path = package['manifest'].get('process')
        if not path:
            raise FlowError('unknown_workflow', f'{package_key} declares no workflows', workflow=workflow)
        process = mapping(load(registry.package_file(package_key, path), source=path), 'package process')
        target = mapping(process.get('workflows', {}), 'workflows').get(workflow)
        if not isinstance(target, str):
            raise FlowError('unknown_workflow', f'Unknown workflow {workflow} in {package_key}', workflow=workflow)
        resource = Resolver(registry).resolve(target, Owner('package', package_key, path),
                                              Scope(instance, instance), snapshot)
        if resource.owner.kind != 'package':
            raise FlowError('invalid_workflow', 'Workflow needs an installed package declaration', workflow=workflow)
    definition = mapping(resource.value, 'workflow definition')
    if definition.get('id') != workflow:
        raise FlowError('invalid_workflow', f'Workflow ID mismatch at {resource.address}', workflow=workflow)
    binding = mapping(definition.get('binding', {}), 'workflow binding')
    name(binding.get('status', 'status'), 'workflow status field')
    seen = set()
    for id, transition in mapping(definition.get('transitions', {}), 'workflow transitions').items():
        name(id, 'transition name')
        rule = mapping(transition, f'transition {id}')
        operation = rule.get('operation')
        before = _status(rule.get('from'), 'transition source status')
        _status(rule.get('to'), 'transition target status')
        if operation not in _OPERATIONS or operation != 'work.advance' and (operation, before) in seen:
            raise FlowError('invalid_workflow', f'Invalid or ambiguous operation for transition {id}',
                            transition=id, operation=operation, status=before)
        seen.add((operation, before))
    return resource, definition


def _binding(snapshot, instance, doc, workflow_resource, definition):
    binding = definition.get('binding', {})
    address = binding.get('work')
    if address is not None:
        found = Resolver(snapshot.registry).resolve(address, workflow_resource.owner, Scope(instance, instance), snapshot)
        if (found.owner.kind != 'instance' or found.owner.id != instance or found.owner.path != doc.path or
                not found.address.endswith('#/work')):
            raise FlowError('workflow_binding', 'Workflow binding does not select the chosen state work object',
                            address=address, state=doc.id)
    return binding.get('status', 'status')


def _policy(snapshot, target, doc, workflow):
    config = snapshot.resources(target)[doc.resource]
    allowed = config.get('workflows', [])
    if workflow not in allowed:
        raise FlowError('workflow_not_allowed', f'Workflow {workflow} is not allowed in state {doc.id}',
                        workflow=workflow, state=doc.id, workflows=allowed)
    return config


def _works(snapshot, target):
    for key, desc in snapshot.resources(target).items():
        if key.startswith('states/') and 'workflows' in desc:
            doc = snapshot.document(target, key)
            if isinstance(doc.value.get('work'), dict):
                yield doc, doc.value['work']


def _found_actions(definition, stage):
    return [{'id': key, 'operation': rule['operation'], 'to': rule['to']} for key, rule in
            definition.get('transitions', {}).items() if rule['from'] == stage]


def _info(target, doc, subject, status_key):
    instance = {'instance': target, 'work': subject['id'], 'state': doc.id, 'type': doc.type,
                'status': subject[status_key], 'revision': doc.value['revision'], 'workflow': subject['process'],
                'process_definition': subject['process_definition']}
    if link := subject.get('plan_item'):
        instance.update(link)
    return instance


def create_work(snapshot, target, *, workflow, skill, input, project=None, work_id=None,
                state_id=None, revision=None, new_state=None, plan=None, item=None, plan_revision=None):
    if ((state_id is None) == (new_state is None) or (state_id is None) != (revision is None) or
            (plan is None) != (item is None) or (plan is None) != (plan_revision is None)):
        raise FlowError('invalid_arguments', 'Select a saved state and revision or a dynamic type, and supply all plan selectors together')
    resource, definition = _workflow(snapshot, target, workflow)
    stage = _status(definition.get('initial'), 'workflow initial status')
    stages = {rule[key] for rule in definition.get('transitions', {}).values() for key in ('from', 'to')}
    if stages and stage not in stages:
        raise FlowError('invalid_workflow', f'Initial status is not declared by workflow {workflow}', status=stage)
    source = target if project is None else project
    snapshot.touch(source)
    occurrence = select_occurrence(source, skill, snapshot)
    if occurrence.instance != target:
        raise FlowError('selection_owner_mismatch', f'Selected skill belongs to {occurrence.instance}, expected {target}',
                        expected_owner=target, actual_owner=occurrence.instance, occurrence=skill)
    selection = occurrence.selection(source)
    if allowed := definition.get('skills'):
        if not isinstance(allowed, list) or not all(isinstance(s, str) for s in allowed):
            raise FlowError('invalid_workflow', 'Workflow skills must be a list of allowed definitions', workflow=workflow)
        if selection['definition'] not in allowed and selection['occurrence'] not in allowed:
            raise FlowError('skill_not_allowed', f'Workflow {workflow} does not allow {skill}', skills=allowed)
    if schema := definition.get('input_schema'):
        validate(input, schema, resource.owner, Scope(source, target, occurrence=occurrence), snapshot)
    check_refs(snapshot, target, input)
    id = uuid4().hex if work_id is None else name(work_id, 'work ID')
    if any(w['id'] == id for _, w in _works(snapshot, target)):
        raise FlowError('work_exists', f'Work ID already exists: {id}', work=id)
    state_declaration = None
    if new_state is not None:
        doc, state_declaration = snapshot.dynamic(target, new_state, workflow)
        status_key = definition.get('binding', {}).get('status', 'status')
        if definition.get('binding', {}).get('work') is not None:
            raise FlowError('workflow_binding', 'A fixed work address cannot bind a newly allocated state', workflow=workflow)
    else:
        doc = snapshot.document(target, f'states/{state_id}')
        state_declaration = _policy(snapshot, target, doc, workflow)
        compare_revision(doc.value['revision'], revision, doc.resource)
        if 'work' not in doc.value or doc.value['work'] is not None:
            raise FlowError('state_occupied', f'Work slot {state_id} is not empty', state=state_id)
        status_key = _binding(snapshot, target, doc, resource, definition)
    subject = {'id': id, 'process': workflow, 'process_definition': resource.address,
               status_key: stage, 'input': deepcopy(input), 'skill': selection, 'result': None}
    plan_doc = None
    if plan is not None:
        if state_declaration.get('roadmap') not in (None, plan):
            raise FlowError('roadmap_binding', f'State {doc.id} is bound to another roadmap', state=doc.id, plan=plan)
        plan_doc, updated_plan = prepare_binding(snapshot, target, plan, item, plan_revision, workflow, id)
        subject['plan_item'] = {'plan': plan, 'item': item}
    updated = {**deepcopy(doc.value), 'revision': doc.value.get('revision', 0) + 1, 'work': subject}
    snapshot.validate(target, state_declaration, updated)
    if new_state is not None:
        snapshot.install_dynamic(target, doc, state_declaration)
    snapshot.save(target, doc, updated)
    if plan_doc is not None:
        snapshot.save(target, plan_doc, updated_plan)
    output = _info(target, doc, subject, status_key)
    output.update({'skill': selection, 'command': f'flowkit work show {target} {id} --state {doc.id}'})
    if plan_doc is not None:
        output['plan_revision'] = plan_doc.value['revision']
    return output


def _saved(snapshot, target, work, state_id):
    doc = snapshot.select(target, work, state_id)
    subject = mapping(doc.value['work'], 'saved work')
    workflow = subject.get('process')
    _policy(snapshot, target, doc, workflow)
    if 'process_definition' not in subject:
        raise FlowError('workflow_definition_missing', f'Work {work} lacks a pinned workflow definition', work=work)
    resource, definition = _workflow(snapshot, target, workflow, subject['process_definition'])
    status_key = _binding(snapshot, target, doc, resource, definition)
    _status(subject.get(status_key), 'saved work status')
    return doc, subject, resource, definition, status_key


def list_works(snapshot, target, *, type=None, status=None):
    matches = []
    for doc, subject in _works(snapshot, target):
        if type is not None and doc.type != type:
            continue
        _, _, _, _, field = _saved(snapshot, target, subject['id'], doc.id)
        if status is not None and subject[field] != status:
            continue
        matches.append(_info(target, doc, subject, field))
    return {'instance': target, 'works': matches}


def saved_work_details(snapshot, target, work, state_id=None):
    doc, subject, _, definition, field = _saved(snapshot, target, work, state_id)
    value = deepcopy(subject)
    additional = {key: saved for key, saved in value.items()
                  if key not in _IMMUTABLE | {field, 'input', 'result'}}
    output = {**_info(target, doc, subject, field), 'value': value, 'input': deepcopy(subject['input']),
              'skill': deepcopy(subject['skill']), 'result': deepcopy(subject.get('result')),
              'transitions': _found_actions(definition, subject[field]),
              'instructions': f'flowkit work instructions {target} {work} --state {doc.id}'}
    return output, additional


def show_work(snapshot, target, work, state_id=None):
    return saved_work_details(snapshot, target, work, state_id)[0]


def work_instructions(snapshot, target, work, *, state_id=None, pointer='', session=None):
    doc = snapshot.select(target, work, state_id)
    selection = mapping(doc.value['work'].get('skill'), 'saved skill selection')
    occurrence = restore_occurrence(snapshot, selection, target)
    scope = Scope(selection['project'], target, session, occurrence, workspace=str(snapshot.registry.store.root))
    return skill_view(occurrence, 'full', scope, snapshot, pointer=pointer)


def _lookup(root, path):
    value = root
    for part in path.split('.'):
        if not isinstance(value, dict) or part not in value:
            raise FlowError('workflow_field_missing', f'Missing value for workflow field: {path}', field=path)
        value = value[part]
    return value


def _equal(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_equal(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_equal(l, r) for l, r in zip(left, right))
    return left == right


def _guards(conditions, environment):
    if conditions is None:
        return
    expressions = conditions if isinstance(conditions, list) else [conditions]
    for expression in expressions:
        matched = _GUARD.fullmatch(expression) if isinstance(expression, str) else None
        if matched is None:
            raise FlowError('invalid_workflow', f'Invalid workflow condition: {expression!r}')
        left, operator, rhs = matched.groups()
        right = _lookup(environment, rhs) if _PATH.fullmatch(rhs) else load(rhs, source='workflow guard literal')
        if _equal(_lookup(environment, left), right) != (operator == '=='):
            raise FlowError('guard_failed', f'Workflow condition failed: {expression}', condition=expression)


def _linked_plan(snapshot, target, doc, before, subject):
    external = snapshot.resources(target)[doc.resource].get('roadmap')
    link = subject.get('plan_item')
    plan_doc = None
    item_id = None
    if link is not None:
        link = mapping(link, 'work.plan_item')
        if set(link) != {'plan', 'item'} or external not in (None, link['plan']):
            raise FlowError('roadmap_binding', f'Invalid plan link on work {subject["id"]}')
        item_id = name(link['item'], 'roadmap item')
        external = name(link['plan'], 'roadmap ID')
    if external is not None:
        plan_doc = snapshot.document(target, f'roadmaps/{external}')
        plan = deepcopy(plan_doc.value)
        plan_id = plan_doc.id
    else:
        inline = before.get('roadmap')
        if inline is None:
            return None, None, None, None
        plan = mapping(deepcopy(inline), 'inline roadmap')
        plan_id = doc.id
    validate_plan(snapshot, target, plan_id, plan)
    items = plan['items']
    if item_id is None:
        found = [id for id, item in items.items() if item.get('work') == subject['id']
                 and item.get('process') == subject['process']]
        if len(found) > 1:
            raise FlowError('roadmap_binding', 'Work links to multiple roadmap items', items=found)
        item_id = found[0] if found else None
    if item_id is not None:
        item = items.get(item_id)
        if not item or (item.get('work'), item.get('process')) != (subject['id'], subject['process']):
            raise FlowError('roadmap_binding', f'Roadmap item {item_id} belongs to another work', item=item_id)
        if blocked := unfinished_dependencies(snapshot, target, items, item):
            raise FlowError('plan_item_blocked', f'Roadmap item {item_id} has unfinished dependencies', depends_on=blocked)
    return plan_doc, plan_id, plan, item_id


def _effect(key, value, environment, state, plan, item, *, action, status_key):
    group, separator, field = key.partition('.')
    if key == 'revision' and value == 'increment':
        return
    if not separator or '.' in field:
        raise FlowError('invalid_workflow', f'Invalid workflow effect: {key}', action=action)
    if group == 'work' and field not in _IMMUTABLE | {status_key, 'revision'}:
        target = state['work']
    elif group == 'plan_item' and field in {'status', 'result', 'refs'} and item is not None:
        target = item
    elif group == 'roadmap' and field in {'current', 'next'} and item is not None:
        target = plan
    else:
        raise FlowError('invalid_workflow', f'Unsupported or unavailable workflow effect: {key}', action=action)
    target[field] = deepcopy(_lookup(environment, value) if isinstance(value, str) and _PATH.fullmatch(value) else value)


def mutate_work(snapshot, target, work, *, operation, revision, state_id=None, plan_revision=None,
                action=None, argument, publication: PublicationRequest | None = None):
    from .work_tree import migrated_work

    if operation not in _OPERATIONS or (operation == 'work.advance') != (action is not None):
        raise FlowError('invalid_arguments', 'Specify a transition name for work.advance only')
    if 'work_tree' in snapshot.config(target):
        original = snapshot.select(target, work, state_id)
        if migrated := migrated_work(snapshot, target, work, original.id, original.path):
            identifier = migrated['id']
            raise FlowError('work_migrated', f'Work {work} is managed by the project work tree',
                            work=identifier, state=original.id, command=f'flowkit work show {target} {identifier}')
    doc, subject, resource, definition, field = _saved(snapshot, target, work, state_id)
    compare_revision(doc.value['revision'], revision, doc.resource)
    stage = subject[field]
    allowed = _found_actions(definition, stage)
    matched = next((candidate['id'] for candidate in allowed if candidate['operation'] == operation
                    and action in (None, candidate['id'])), None)
    if matched is None:
        raise FlowError('transition_unavailable', f'{operation} is unavailable from {stage}',
                        status=stage, action=action, transitions=allowed)
    rule = definition['transitions'][matched]
    effects = mapping(rule.get('effects', {}), 'workflow effects')
    plan_doc, plan_id, plan, item_id = _linked_plan(snapshot, target, doc, doc.value, subject)
    changes_plan = any(k.startswith(('roadmap.', 'plan_item.')) for k in effects)
    if changes_plan and item_id is None:
        raise FlowError('roadmap_binding', 'Transition requires a linked roadmap item', transition=matched)
    if any(k.startswith('roadmap.') for k in effects) and plan.get('current') != item_id:
        raise FlowError('roadmap_cursor', 'Only the current plan item can move the workflow cursor', item=item_id)
    if plan_doc is not None and (changes_plan or plan_revision is not None):
        compare_revision(plan_doc.value['revision'], plan_revision, plan_doc.resource)
    elif plan_doc is None and plan_revision is not None:
        compare_revision(doc.value['revision'], plan_revision, doc.resource)
    original_plan = deepcopy(plan)
    actual = deepcopy(mapping(argument, 'workflow argument'))
    if set(actual) - {'input', 'result'} or operation == 'work.finish' and 'result' not in actual:
        raise FlowError('invalid_arguments', 'A work transition accepts input and result, and finish requires result')
    prepared = None
    if publication is not None:
        if operation != 'work.finish' or not isinstance(actual.get('result'), dict):
            raise FlowError('invalid_publication', 'A publication requires a mapping result in work.finish')
        if publication.result_field in actual['result']:
            raise FlowError('invalid_publication', 'Publication result field is reserved', field=publication.result_field)
        prepared = prepare_placement(snapshot, target, raw=publication.raw, to=publication.to,
                                     role=publication.role, type=publication.type,
                                     expected_map_revision=publication.expected_map_revision, draft=publication.draft)
        actual['result'][publication.result_field] = prepared.reference
    scope = Scope(subject['skill'].get('project'), target)
    if 'argument_schema' in rule:
        validate_schema(actual, section(resource, ('transitions', matched, 'argument_schema')), scope, snapshot)
    if operation == 'work.finish' and (schema := definition.get('output_schema')):
        validate(actual['result'], schema, resource.owner, scope, snapshot)
    provisional = (prepared.reference,) if prepared else ()
    check_refs(snapshot, target, actual, provisional=provisional)
    environment = {'argument': actual, 'state': {**deepcopy(doc.value), 'roadmap': original_plan}}
    if item_id is not None:
        environment['state']['plan_item'] = original_plan['items'][item_id]
    _guards(rule.get('requires'), environment)
    updated = deepcopy(doc.value)
    updated['work'][field] = rule['to']
    item = plan['items'][item_id] if item_id is not None else None
    for key, value in effects.items():
        _effect(key, value, environment, updated, plan, item, action=matched, status_key=field)
    updated['revision'] += 1
    if changes_plan:
        if plan_doc is None:
            if 'revision' in plan:
                plan['revision'] = updated['revision']
            updated['roadmap'] = plan
        else:
            plan['revision'] += 1
        validate_plan(snapshot, target, plan_id, plan, provisional=provisional)
    snapshot.validate(target, snapshot.resources(target)[doc.resource], updated)
    placement = apply_placement(snapshot, prepared) if prepared else None
    snapshot.save(target, doc, updated)
    if changes_plan and plan_doc is not None:
        snapshot.save(target, plan_doc, plan)
    output = _info(target, doc, updated['work'], field)
    output.update({'transition': matched, 'result': deepcopy(updated['work'].get('result'))})
    if plan_doc is not None:
        output['plan_revision'] = plan_doc.value['revision']
    if placement is not None:
        output['publication'] = placement
    return output
