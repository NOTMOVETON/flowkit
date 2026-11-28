"""Roadmap selection reads actual catalogues and project snapshots without mutation."""
from pathlib import Path
import shutil
import pytest
from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import load, dump


@pytest.fixture
def portal(tmp_path):
    root = tmp_path / 'portal'
    shutil.copytree(Path(__file__).parents[1] / 'examples/portal', root)
    engine = Engine(tmp_path / 'workspace', create=True)
    engine.call('extension.install', {'path': str(root / 'extension')})
    engine.call('instance.register', {'path': str(root / 'instance.yaml')})
    yield engine, root
    engine.close()


def read(engine, **args):
    return engine.call('roadmap.context', {'instance': 'portal', 'entry': 'slate-discuss', **args})


def change(root, file, edit):
    path = root / file
    value = load(path.read_text())
    edit(value)
    path.write_text(dump(value))


def test_real_resume_and_ad_hoc(portal):
    engine, root = portal
    before = (root / 'state.yaml').read_bytes()
    result = read(engine)
    assert result['work']['id'] == 'discussion-07'
    assert result['item']['id'] == 'retry'
    assert result['step']['id'] == 'architecture'
    assert result['skill'] == 'review-architecture'
    assert result['waiting_for'] == 'research-07'
    assert result['children'][0]['entry'] == 'research'
    assert result['children'][0]['stage'] == 'synthesize'
    assert result['refs'] == result['work']['refs']
    direct = read(engine, entry='slate-execute')
    assert direct['roadmap'] is None and direct['item'] is None
    assert direct['stage'] == direct['work']['stage'] and direct['skill'] == 'slate-execute'
    assert before == (root / 'state.yaml').read_bytes()


def test_next_pending_and_exhausted(portal):
    engine, root = portal
    result = read(engine, mode='next')
    assert result['item']['id'] == 'invitations'
    assert result['work'] is None and result['skill'] == 'slate-discuss'
    change(root, 'roadmaps/discussions.yaml', lambda d: [i.update(status='skipped') for i in d['items'] if not i.get('work')])
    assert read(engine, mode='next')['item'] is None
    change(root, 'roadmaps/discussions.yaml', lambda d: d.update(items=[]))
    assert read(engine, mode='next')['skill'] is None


def test_step_identity_and_default_skill(portal):
    engine, root = portal
    def edit(d):
        item = d['items'][1]
        item['steps'][0]['skill'] = 'review-architecture'
        item['steps'][1]['skill'] = 'review-architecture'
    change(root, 'roadmaps/discussions.yaml', edit)
    change(root, 'state.yaml', lambda d: d['work'][0].update(step='concepts'))
    result = read(engine)
    assert result['step']['id'] == 'concepts' and result['skill'] == 'review-architecture'
    change(root, 'state.yaml', lambda d: d['work'][0].update(step='contracts', stage='slate-discuss'))
    assert read(engine)['skill'] == 'slate-discuss'


@pytest.mark.parametrize('mutation', ['dangling', 'unknown', 'scope', 'duplicate', 'multiple'])
def test_invalid_selection(portal, mutation):
    engine, root = portal
    if mutation == 'dangling':
        change(root, 'state.yaml', lambda d: d['work'][0].update(step='missing'))
    elif mutation == 'scope':
        change(root, 'roadmaps/discussions.yaml', lambda d: d['items'][1]['steps'][2].update(skill='slate-accept'))
    elif mutation == 'duplicate':
        change(root, 'roadmaps/discussions.yaml', lambda d: d['items'][-1].update(work='discussion-07'))
    elif mutation == 'multiple':
        change(root, 'state.yaml', lambda d: d['work'].append({'id': 'another', 'entry': 'slate-discuss', 'status': 'active'}))
    if mutation == 'multiple':
        result = read(engine)
        assert [w['id'] for w in result['choices']] == ['discussion-07', 'another']
        assert result['work'] is None
        assert read(engine, work='discussion-07')['work']['id'] == 'discussion-07'
    else:
        with pytest.raises(FlowError):
            read(engine, **({'work': 'absent'} if mutation == 'unknown' else {}))


def test_child_bounded_and_safe(portal):
    engine, root = portal
    change(root, 'state/research-07.yaml', lambda d: d.update(status='blocked', children={'ignored': {'state_file': '../secret'}}))
    assert read(engine)['children'][0]['status'] == 'blocked'
    change(root, 'state/research-07.yaml', lambda d: d.update(id='wrong'))
    with pytest.raises(FlowError, match='ID mismatch'):
        read(engine)
    change(root, 'state.yaml', lambda d: d['work'][0]['children']['research-07'].update(state_file='../secret'))
    with pytest.raises(FlowError):
        read(engine)


def test_first_step_next_and_subphase_without_steps(portal):
    engine, root = portal
    change(root, 'roadmaps/discussions.yaml', lambda d: d['items'][1].pop('work'))
    result = read(engine, mode='next')
    assert result['step']['id'] == 'scenarios'
    change(root, 'roadmaps/discussions.yaml', lambda d: (d['items'][1].update(work='discussion-07'), d['items'][1].pop('steps')))
    change(root, 'state.yaml', lambda d: d['work'][0].pop('step'))
    assert read(engine)['stage'] == 'review-architecture'


@pytest.mark.parametrize('field', ['work', 'items', 'steps', 'children'])
def test_malformed_snapshot_is_flow_error(portal, field):
    engine, root = portal
    if field == 'work':
        change(root, 'state.yaml', lambda d: d.update(work=None))
    elif field == 'items':
        change(root, 'roadmaps/discussions.yaml', lambda d: d.update(items={}))
    elif field == 'steps':
        change(root, 'roadmaps/discussions.yaml', lambda d: d['items'][1].update(steps=None))
    else:
        change(root, 'state.yaml', lambda d: d['work'][0].update(children=[]))
    with pytest.raises(FlowError):
        read(engine)


def test_resume_without_open_work_and_inline_child(portal):
    engine, root = portal
    child = load((root / 'state/research-07.yaml').read_text())
    change(root, 'state.yaml', lambda d: d['work'][0]['children'].update({'research-07': child}))
    assert read(engine)['children'][0]['source']['instance'] == 'research-code'
    change(root, 'state.yaml', lambda d: d.update(work=[]))
    change(root, 'roadmaps/discussions.yaml', lambda d: d['items'][1].pop('work'))
    result = read(engine)
    assert result['work'] is None and result['item']['id'] == 'retry'


def test_cli_read_operation(portal):
    import subprocess
    import sys
    engine, root = portal
    result = subprocess.run([sys.executable, '-m', 'flowkit', '--workspace', str(engine.store.root), '--format', 'yaml',
                             'call', 'roadmap.context', '--args', '{instance: portal, entry: slate-discuss}'],
                            text=True, capture_output=True)
    assert result.returncode == 0, result.stdout + result.stderr
    response = load(result.stdout)
    assert response['ok'] and response['result']['step']['id'] == 'architecture'


def test_standalone_without_layout_or_state(tmp_path):
    root = tmp_path / 'standalone'
    root.mkdir()
    (root / 'extension.yaml').write_text(dump({'format_version': 1, 'id': 'plain', 'version': '1.0.0', 'process': 'process.yaml'}))
    (root / 'process.yaml').write_text(dump({'skills': ['plain'], 'plain': {'instructions': 'plain.md'}}))
    (root / 'plain.md').write_text('Plain work')
    (root / 'instance.yaml').write_text(dump({'format_version': 1, 'id': 'plain', 'extension': 'plain@1.0.0'}))
    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        engine.call('extension.install', {'path': str(root)})
        engine.call('instance.register', {'path': str(root / 'instance.yaml')})
        response = engine.call('roadmap.context', {'instance': 'plain', 'entry': 'plain'})
        assert response['work'] is None and response['roadmap'] is None and response['skill'] is None
        assert not (root / 'state.yaml').exists()
    finally:
        engine.close()


@pytest.mark.parametrize('mutation', ['missing', 'closed', 'wrong_entry', 'stage'])
def test_linked_work_consistency(portal, mutation):
    engine, root = portal
    if mutation == 'missing':
        change(root, 'state.yaml', lambda d: d.update(work=[]))
    elif mutation == 'closed':
        change(root, 'state.yaml', lambda d: d['work'][0].update(status='done'))
    elif mutation == 'wrong_entry':
        change(root, 'state.yaml', lambda d: d['work'][0].update(entry='slate-execute'))
    else:
        change(root, 'state.yaml', lambda d: d['work'][0].update(stage='extract-concepts'))
    with pytest.raises(FlowError):
        read(engine)


def test_external_granted_alias_does_not_expose_private_skills(portal):
    engine, root = portal
    def steps(d):
        d['items'][1]['steps'][2]['skill'] = 'research'
    change(root, 'roadmaps/discussions.yaml', steps)
    change(root, 'state.yaml', lambda d: d['work'][0].update(stage='research'))
    result = read(engine)
    assert result['skill'] == 'research'
    assert result['connection'] == 'research'
    assert result['source'] == {'instance': 'research-code'}
    change(root, 'roadmaps/discussions.yaml', lambda d: d['items'][1]['steps'][2].update(skill='synthesize'))
    with pytest.raises(FlowError, match='unavailable'):
        read(engine)


def test_local_alias_and_real_skill_both_resolve(portal):
    engine, root = portal
    def alias(d):
        definition = d['slate-discuss']
        definition['skills'].remove('review-architecture')
        definition.pop('review-architecture')
        definition['skills'].append('architecture-check')
        definition['architecture-check'] = {'use': 'review-architecture'}
    change(root, 'process.yaml', alias)
    change(root, 'roadmaps/discussions.yaml', lambda d: d['items'][1]['steps'][2].update(skill='architecture-check'))
    result = read(engine)
    assert result['skill'] == 'review-architecture' and result['connection'] == 'architecture-check'
    change(root, 'roadmaps/discussions.yaml', lambda d: d['items'][1]['steps'][2].update(skill='review-architecture'))
    assert read(engine)['connection'] == 'architecture-check'


def test_exact_task_text_and_no_unrelated_materials(portal):
    engine, root = portal
    result = read(engine, mode='next')
    task = result['task_material']
    assert task['available'] and task['id'] == result['step']['task']['id']
    assert task['version'] == result['step']['task']['version']
    assert task['text'] == (root / task['path']).read_text()
    assert 'files' not in result and 'map' not in result
    change(root, 'roadmaps/discussions.yaml', lambda d: d['items'][1].pop('work'))
    scenarios = read(engine, mode='next')
    assert scenarios['step']['id'] == 'scenarios'
    assert scenarios['task_material']['available']
    assert 'Scenarios' in scenarios['task_material']['text']


def test_exact_task_unavailable_never_substitutes_latest(portal):
    engine, root = portal
    before = read(engine)['task_material']
    def newer(d):
        for entry in d['files']:
            if entry.get('note', {}).get('id') == before['id']:
                entry['note']['version'] = 2
    change(root, 'map.yaml', newer)
    unavailable = read(engine)['task_material']
    assert unavailable['available'] is False
    assert unavailable['version'] == 1 and 'text' not in unavailable


def test_exact_task_store_fallback_and_bad_header(portal):
    engine, root = portal
    before = read(engine)['task_material']
    from flowkit.storage import encode
    record = {'id': before['id'], 'revision': 1, 'instance': 'portal', 'markdown': before['text'], 'path': 'stored-task.md'}
    engine.store.db.execute('INSERT INTO materials VALUES (?,?,?,?)', (before['id'], 1, 'portal', encode(record)))
    def remove(d):
        d['files'] = [entry for entry in d['files'] if entry.get('note', {}).get('id') != before['id']]
    change(root, 'map.yaml', remove)
    fallback = read(engine)['task_material']
    assert fallback['available'] and fallback['version'] == 1
    assert fallback['text'] == before['text']
    change(root, 'map.yaml', lambda d: d['files'].append({'path': before['path'], 'note': {'id': before['id'], 'version': 1}}))
    path = root / before['path']
    path.write_text(path.read_text().replace(before['id'], 'wrong-id', 1))
    assert read(engine)['task_material']['text'] == before['text']
    assert read(engine)['task_material']['source'] == 'store'
    engine.store.db.execute('DELETE FROM materials WHERE id=?', (before['id'],))
    with pytest.raises(FlowError, match='ID/version'):
        read(engine)


def test_step_without_task_uses_work_then_item_task(portal):
    engine, root = portal
    change(root, 'roadmaps/discussions.yaml', lambda d: d['items'][1]['steps'][2].pop('task'))
    result = read(engine)
    assert result['task_material']['id'] == result['work']['task']['id']
    assert result['task_material']['available']
    change(root, 'state.yaml', lambda d: d['work'][0].pop('task'))
    result = read(engine)
    assert result['task_material']['id'] == result['item']['task']['id']
    assert result['task_material']['available']
