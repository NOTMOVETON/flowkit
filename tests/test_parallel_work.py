"""Independent local work shares a pinned package, not execution state."""
import pytest

from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump


@pytest.fixture
def work(tmp_path):
    package = tmp_path / 'package'
    package.mkdir()
    (package / 'extension.yaml').write_text(dump({
        'format_version': 1, 'id': 'parallel', 'version': '0.1.0',
        'exports': ['portal'], 'process': 'process.md',
    }))
    (package / 'process.md').write_text('---\nentry: portal\n---\nCoordinate independent slices.')
    for skill in ('portal', 'slice', 'other'):
        folder = package / 'skills' / skill
        folder.mkdir(parents=True)
        (folder / 'SKILL.md').write_text(
            f'---\nname: {skill}\ndescription: {skill} work.\n---\nPRIVATE_BODY_{skill}')
    engine = Engine(tmp_path / 'workspace', create=True)
    engine.call('extension.install', {'path': str(package)})
    parent = engine.call('run.start', {'extension': 'parallel@0.1.0'})
    try:
        yield engine, parent
    finally:
        engine.close()


def call(engine, run, skill='slice', **args):
    return engine.call('run.call', {'run': run['id'], 'revision': run['revision'], 'skill': skill, **args})


def finish(engine, run, result='done'):
    return engine.call('run.finish', {'run': run['id'], 'revision': run['revision'], 'result': result})


def current(engine, run):
    return engine.call('run.context', {'run': run['id']})['run']


def test_parallel_local_children_and_checkpoints(work):
    engine, parent = work
    one = call(engine, parent, wait=False)
    assert one['parent']['status'] == 'active'
    assert 'PRIVATE_BODY' not in dump(one)
    assert 'caller' not in one and one['worker_context']['args']['run'] == one['child']['id']
    parent = engine.call('run.checkpoint', {'run': parent['id'], 'revision': 2, 'note': 'first slice opened', 'skill': 'other'})
    two = call(engine, parent, skill='other', wait=False)
    assert two['parent']['revision'] == 4
    before = current(engine, two['child'])
    finish(engine, one['child'])
    parent = current(engine, parent)
    assert parent['status'] == 'active' and parent['revision'] == 5
    assert parent['checkpoint'] == 'first slice opened'
    assert parent['state'] == 'other'
    assert current(engine, two['child']) == before
    assert len(parent['children']) == 2
    with pytest.raises(FlowError, match='[Ss]tale'):
        call(engine, two['parent'], wait=False)
    finish(engine, two['child'])
    assert finish(engine, current(engine, parent))['status'] == 'completed'


def test_background_completion_preserves_wait_for_other_child(work):
    engine, parent = work
    background = call(engine, parent, wait=False)['child']
    waiting = call(engine, current(engine, parent))['child']
    finish(engine, background)
    parent = current(engine, parent)
    assert parent['status'] == 'waiting' and parent['waiting_for'] == waiting['id']
    assert current(engine, waiting)['status'] == 'active'
    with pytest.raises(FlowError, match='not waiting for an answer'):
        engine.call('run.resume', {'run': parent['id'], 'revision': parent['revision'], 'answer': 'Continue'})
    engine.call('run.cancel', {'run': waiting['id'], 'revision': 1, 'reason': 'superseded'})
    parent = current(engine, parent)
    assert parent['status'] == 'active' and parent['waiting_for'] is None


def test_parent_pause_and_completion_are_isolated(work):
    engine, parent = work
    child = call(engine, parent, wait=False)['child']
    parent = current(engine, parent)
    for operation, args in [('run.finish', {'result': 'too soon'}), ('run.cancel', {'reason': 'too soon'})]:
        with pytest.raises(FlowError):
            engine.call(operation, {'run': parent['id'], 'revision': parent['revision'], **args})
    independent = engine.call('run.start', {'extension': 'parallel@0.1.0'})
    assert finish(engine, independent)['status'] == 'completed'
    parent = engine.call('run.pause', {'run': parent['id'], 'revision': parent['revision'], 'question': 'Wait for review'})
    finish(engine, child)
    parent = current(engine, parent)
    assert parent['status'] == 'waiting' and parent['question'] == 'Wait for review'
    assert parent['waiting_for'] is None
    parent = engine.call('run.resume', {'run': parent['id'], 'revision': parent['revision'], 'answer': 'Continue'})
    assert finish(engine, parent)['status'] == 'completed'


def test_old_question_wait_is_readable_resumable_and_replayable(work):
    engine, run = work
    args = {'run': run['id'], 'revision': run['revision'], 'question': 'Proceed?'}
    paused = engine.call('run.pause', args, request_id='old-pause')
    stored = engine.call('run.get', {'run': run['id']})
    engine.store.put('run', run['id'], {**stored, 'status': 'needs_input'})
    engine.store.db.execute('UPDATE requests SET result=? WHERE id=?',
                            (dump({**paused, 'status': 'needs_input'}), 'old-pause'))
    assert current(engine, run)['status'] == 'waiting'
    assert engine.call('run.pause', args, request_id='old-pause') == paused
    resumed = engine.call('run.resume', {'run': run['id'], 'revision': paused['revision'], 'answer': 'Yes'})
    assert resumed['status'] == 'active'
    assert resumed['answer'] == 'Yes'


def test_wait_is_boolean_and_local_calls_require_skill(work):
    engine, parent = work
    for value in ('false', 0, None):
        with pytest.raises(FlowError, match='boolean'):
            call(engine, parent, wait=value)
    with pytest.raises(FlowError, match='skill'):
        engine.call('run.call', {'run': parent['id'], 'revision': 1})
    assert current(engine, parent)['revision'] == 1


def test_partial_local_child_cannot_start_unrelated_or_full_process(work):
    engine, parent = work
    child = call(engine, parent, wait=False)['child']
    for skill in ('portal', 'other'):
        with pytest.raises(FlowError, match='partial'):
            call(engine, child, skill=skill, wait=False)
    assert current(engine, child)['revision'] == 1
    assert current(engine, parent)['status'] == 'active'


def test_local_fork_keeps_pinned_settings_after_configuration_changes(work, tmp_path):
    engine, _ = work
    instance = tmp_path / 'instance.yaml'
    instructions = tmp_path / 'worker.md'
    instructions.write_text('ORIGINAL_SETTINGS')
    config = {'format_version': 1, 'id': 'pinned', 'extension': 'parallel@0.1.0',
              'instructions': str(instructions)}
    instance.write_text(dump(config))
    engine.call('instance.register', {'path': str(instance)})
    parent = engine.call('run.start', {'instance': 'pinned'})
    instructions.write_text('REPLACED_SETTINGS')
    child = call(engine, parent, wait=False)['child']
    context = engine.call('run.context', {'run': child['id']})
    assert 'ORIGINAL_SETTINGS' in dump(context['instructions'])
    assert 'REPLACED_SETTINGS' not in dump(context['instructions'])
    assert engine.call('run.get', {'run': child['id']})['settings'] == engine.call('run.get', {'run': parent['id']})['settings']
