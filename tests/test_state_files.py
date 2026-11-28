"""Digest-checked writes of active state and catalogue-bound roadmaps."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import shutil

import pytest

from flowkit import state_files
from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump, load


@pytest.fixture
def portal(tmp_path):
    root = tmp_path / 'portal'
    shutil.copytree(Path(__file__).parents[1] / 'examples' / 'portal', root)
    engine = Engine(tmp_path / 'workspace', create=True)
    engine.call('extension.install', {'path': str(root / 'extension')})
    engine.call('instance.register', {'path': str(root / 'instance.yaml')})
    yield engine, root
    engine.close()


def read(engine, *roles):
    args = {'instance': 'portal'}
    if roles:
        args['roles'] = list(roles)
    return engine.call('state.read', args)['documents']


def save(engine, *documents, request_id=None):
    return engine.call('state.save', {'instance': 'portal', 'documents': list(documents)},
                       request_id=request_id)


def edit(document, value=None):
    return {'role': document['role'], 'expected': document['digest'],
            'value': document['value'] if value is None else value}


def test_start_link_resume_advance_and_close(portal):
    engine, root = portal
    scope = {'instance': 'portal', 'entry': 'slate-discuss'}
    upcoming = engine.call('roadmap.context', dict(scope, mode='next'))
    assert upcoming['item']['id'] == 'invitations'

    active, plan = read(engine, 'active', upcoming['roadmap']['role'])
    parent = engine.call('run.start', {'instance': 'portal', 'skill': 'flowkit-slate', 'input': 'Invitation'})
    call = engine.call('run.call', {'run': parent['id'], 'revision': 1, 'connection': 'slate-discuss',
                                   'input': {'question': 'Invitation', 'context': 'Access'}})
    work_id = call['child']['id']
    work = {'id': work_id, 'entry': scope['entry'], 'stage': upcoming['skill'],
            'step': upcoming['step']['id'], 'status': 'active'}
    active['value']['work'].append(work)
    item = next(item for item in plan['value']['items'] if item['id'] == upcoming['item']['id'])
    item['work'] = work_id
    saved = save(engine, edit(active), edit(plan), request_id='attach-invitation')
    assert saved['documents'] == read(engine, 'active', 'discussion_plan')
    resumed = engine.call('roadmap.context', dict(scope, work=work_id))
    assert resumed['work'] == work
    assert resumed['step']['id'] == 'scenarios'

    active, plan = saved['documents']
    work.update(stage='extract-concepts', step='concepts')
    active['value']['work'][-1] = work
    saved = save(engine, edit(active))['documents']
    assert engine.call('roadmap.context', dict(scope, work=work_id))['stage'] == 'extract-concepts'

    engine.call('run.finish', {'run': work_id, 'revision': 1, 'result': {'result': 'Reviewed'}})
    active = saved[0]
    active['value']['work'] = [other for other in active['value']['work'] if other['id'] != work_id]
    item = next(item for item in plan['value']['items'] if item.get('work') == work_id)
    item.pop('work')
    item['status'] = 'done'
    save(engine, edit(active), edit(plan))
    with pytest.raises(FlowError, match='Unknown or closed work'):
        engine.call('roadmap.context', dict(scope, work=work_id))
    assert all(work['id'] != work_id for work in load((root / 'state.yaml').read_text())['work'])
    assert engine.call('roadmap.context', dict(scope, mode='next'))['item']['id'] == 'cancellation'


def test_stale_batch_does_not_write_other_documents(portal):
    engine, root = portal
    active, plan = read(engine, 'active', 'discussion_plan')
    active_path, plan_path = root / active['path'], root / plan['path']
    active_before = active_path.read_bytes()
    changed = plan_path.read_bytes() + b'\n# Human edit\n'
    plan_path.write_bytes(changed)
    with pytest.raises(FlowError, match='Stale state document: discussion_plan'):
        save(engine, edit(active, {'work': []}), edit(plan))
    assert active_path.read_bytes() == active_before
    assert plan_path.read_bytes() == changed


def test_pending_batch_recovers_without_overwriting_manual_changes(portal, monkeypatch):
    engine, root = portal
    active, plan = read(engine, 'active', 'discussion_plan')
    active_path, plan_path = root / active['path'], root / plan['path']
    previous_plan = plan_path.read_bytes()
    updates = (edit(active, {'work': []}), edit(plan, {'items': []}))
    write = state_files._write

    def fail_second(directory, name, text, **kwargs):
        if name == 'discussions.yaml':
            raise OSError('simulated write error')
        return write(directory, name, text, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(state_files, '_write', fail_second)
        response = save(engine, *updates, request_id='pending-state')
    assert response['committed'] and 'simulated write error' in response['view_errors'][0]
    assert load(active_path.read_bytes()) == {'work': []}
    assert plan_path.read_bytes() == previous_plan
    with pytest.raises(FlowError, match=r'awaiting synchronization.*workspace\.sync'):
        read(engine, 'active', 'discussion_plan')
    with pytest.raises(FlowError, match=r'awaiting synchronization.*workspace\.sync'):
        engine.call('roadmap.context', {'instance': 'portal', 'entry': 'slate-discuss'})

    human_plan = previous_plan + b'\n# Human edit during recovery\n'
    plan_path.write_bytes(human_plan)
    sync = engine.call('workspace.sync')
    assert 'Changed state document preserved' in sync['view_errors'][0]
    assert plan_path.read_bytes() == human_plan
    assert load(active_path.read_bytes()) == {'work': []}
    plan_path.write_bytes(previous_plan)

    assert save(engine, *updates, request_id='pending-state') == response['result']
    assert read(engine, 'active', 'discussion_plan') == response['result']['documents']
    assert engine.call('workspace.sync') == {'view_errors': []}


def test_missing_state_and_byte_exact_digest(portal):
    engine, root = portal
    path = root / 'state.yaml'
    crlf = b'id: portal\r\nwork: []\r\n'
    path.write_bytes(crlf)
    current = read(engine)[0]
    assert current['digest'] == sha256(crlf).hexdigest()
    assert current['value'] == {'id': 'portal', 'work': []}
    updated = save(engine, edit(current))['documents'][0]
    assert updated['digest'] == sha256(path.read_bytes()).hexdigest()
    path.unlink()
    missing = read(engine)[0]
    assert missing == {'role': 'active', 'path': 'state.yaml', 'digest': None, 'value': None}
    assert save(engine, edit(missing, {'work': []}))['documents'] == read(engine)


@pytest.mark.parametrize('role', ['map', '../state.yaml', 'state.yaml', 'research_reports', 'unbound_plan'])
def test_unknown_or_protected_roles_are_not_writable(portal, role):
    engine, _ = portal
    with pytest.raises(FlowError, match='Unknown or disallowed state role'):
        read(engine, role)
    with pytest.raises(FlowError, match='Unknown or disallowed state role'):
        save(engine, {'role': role, 'expected': None, 'value': {}})


def test_no_symlink_escape_or_duplicate_roles(portal):
    engine, root = portal
    active = read(engine)[0]
    outside = root.parent / 'outside.yaml'
    outside.write_text('secret: keep\n', encoding='utf-8')
    path = root / active['path']
    path.unlink()
    path.symlink_to(outside)
    with pytest.raises(FlowError):
        read(engine)
    with pytest.raises(FlowError):
        save(engine, edit(active, {'work': []}))
    with pytest.raises(FlowError, match='State roles must be unique'):
        read(engine, 'active', 'active')
    assert outside.read_text() == 'secret: keep\n'


@pytest.mark.parametrize(('reference', 'message'), [
    ('state.yaml', 'State paths must be unique'),
    ('state.yaml/plan.yaml', 'State paths must be unique'),
    ('map.yaml', 'allowed instance YAML file'),
    ('../outside.yaml', 'Unsafe binding resource'),
])
def test_bound_paths_cannot_overlap_or_escape(portal, reference, message):
    engine, _ = portal
    package = engine.store.get('package', 'slate@0.5.1')
    definition = package['manifest']['layout']['roles']['discussion_plan']
    definition['reference'] = reference
    engine.store.put('package', package['id'], package)
    with pytest.raises(FlowError, match=message):
        read(engine, 'active', 'discussion_plan')


def test_concurrent_writers_from_same_digest(portal):
    engine, _ = portal
    active = read(engine)[0]

    def attempt(index):
        other = Engine(engine.store.root)
        try:
            try:
                return save(other, edit(active, {'work': [], 'writer': index}))
            except FlowError as exc:
                return str(exc)
        finally:
            other.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(attempt, [1, 2]))
    successful = [result for result in responses if isinstance(result, dict)]
    assert len(successful) == 1
    assert successful[0]['documents'] == read(engine)
