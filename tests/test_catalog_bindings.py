"""Bindings resolve private caller resources only for the selected child."""
import pytest
from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump, load


def setup(tmp_path, *, local=False, remote=False):
    engine = Engine(tmp_path / 'workspace', create=True)
    root = tmp_path / 'package'
    root.mkdir()
    process = {'skills': ['parent', 'child'], 'parent': {'instructions': 'parent.md', 'skills': ['delegate'],
               'delegate': {'use': 'child', 'bind': {'template': {'from_file': 'template.md'},
                   'roadmap': {'from_layout': 'plan'}, 'destination': {'from_layout': 'reports'}, 'constant': 7}}},
               'child': {'instructions': 'child.md', 'inputs': ['template', 'roadmap', 'destination', 'constant'],
                         **{key: {'required': True, 'meaning': 'contract.md', 'format': 'contract.md'}
                            for key in ['template', 'roadmap', 'destination', 'constant']}}}
    if remote:
        worker = tmp_path / 'worker'
        worker.mkdir()
        (worker / 'extension.yaml').write_text(dump({'format_version': 1, 'id': 'worker', 'version': '1.0.0', 'process': 'process.yaml'}))
        (worker / 'process.yaml').write_text(dump({'skills': ['child'], 'child': process['child']}))
        (worker / 'child.md').write_text('WORKER PRIVATE')
        (worker / 'contract.md').write_text('Public contract')
        engine.call('extension.install', {'path': str(worker)})
        process['parent']['delegate']['source'] = {'package': 'worker@1.0.0'}
    for name in ['parent.md', 'child.md', 'template.md', 'placement.md']:
        (root / name).write_text('PRIVATE ' + name)
    (root / 'contract.md').write_text('Public contract')
    (root / 'process.yaml').write_text(dump(process))
    (root / 'layout.yaml').write_text(dump({'roles': {'plan': {'reference': 'plans/current.yaml'},
            'reports': {'directory': 'Reports/', 'instructions': 'placement.md'}}}))
    (root / 'extension.yaml').write_text(dump({'format_version': 1, 'id': 'binding', 'version': '1.0.0',
            'process': 'process.yaml', 'layout': 'layout.yaml'}))
    engine.call('extension.install', {'path': str(root)})
    instance = tmp_path / 'instance'
    instance.mkdir()
    (instance / 'plans').mkdir()
    (instance / 'plans/current.yaml').write_text(dump({'id': 'current', 'items': []}))
    (instance / 'Reports').mkdir()
    (instance / 'Reports/existing').mkdir()
    config = {'format_version': 1, 'id': 'caller', 'extension': 'binding@1.0.0'}
    if local:
        config['process'] = 'process.yaml'
        (instance / 'process.yaml').write_text(dump(process))
        (instance / 'contract.md').write_text('Public contract')
        for name in ['parent.md', 'child.md', 'template.md']:
            (instance / name).write_text('LOCAL PRIVATE ' + name)
    path = instance / 'instance.yaml'
    path.write_text(dump(config))
    engine.call('instance.register', {'path': str(path)})
    return engine, instance


@pytest.mark.parametrize('operation', ['run.call', 'run.start', 'skill.context'])
def test_bound_inputs_are_scoped_and_explicit_inputs_preserved(tmp_path, operation):
    engine, instance = setup(tmp_path)
    try:
        if operation == 'run.call':
            parent = engine.call('run.start', {'instance': 'caller', 'skill': 'parent'})
            args = {'run': parent['id'], 'revision': 1, 'connection': 'delegate'}
        else:
            args = {'instance': 'caller', 'caller_skill': 'parent', 'connection': 'delegate'}
        if operation == 'skill.context':
            args['skill'] = 'child'
        response = engine.call(operation, {**args, 'input': {'context': 'explicit'}})
        if operation == 'skill.context':
            context = response
        else:
            identifier = response['child']['id'] if operation == 'run.call' else response['id']
            context = engine.call('run.context', {'run': identifier})
        supplied = context['input'] if operation == 'skill.context' else context['run']['input']
        assert supplied['context'] == 'explicit'
        assert supplied['template'] == 'PRIVATE template.md'
        assert supplied['constant'] == 7
        assert supplied['roadmap'] == {'instance': 'caller', 'path': 'plans/current.yaml', 'content': {'id': 'current', 'items': []}}
        assert supplied['destination']['subfolders'] == ['existing']
        assert supplied['destination']['instructions']['text'] == 'PRIVATE placement.md'
        if operation in {'run.call', 'run.start'}:
            assert 'PRIVATE' not in dump(response)
    finally:
        engine.close()


def test_local_file_read_at_invocation_then_pinned(tmp_path):
    engine, instance = setup(tmp_path, local=True)
    try:
        parent = engine.call('run.start', {'instance': 'caller', 'skill': 'parent'})
        (instance / 'template.md').write_text('UPDATED PRIVATE')
        response = engine.call('run.call', {'run': parent['id'], 'revision': 1, 'connection': 'delegate'})
        (instance / 'template.md').write_text('LATER')
        assert engine.call('run.context', {'run': response['child']['id']})['run']['input']['template'] == 'UPDATED PRIVATE'
    finally:
        engine.close()


@pytest.mark.parametrize('failure', ['missing', 'escape', 'override'])
def test_binding_failures_precede_child_creation(tmp_path, failure):
    engine, instance = setup(tmp_path, local=True)
    try:
        parent = engine.call('run.start', {'instance': 'caller', 'skill': 'parent'})
        args = {'run': parent['id'], 'revision': 1, 'connection': 'delegate'}
        if failure == 'missing':
            (instance / 'template.md').unlink()
        elif failure == 'escape':
            (instance / 'template.md').unlink()
            outside = tmp_path / 'outside.md'
            outside.write_text('secret')
            (instance / 'template.md').symlink_to(outside)
        else:
            args['input'] = {'destination': {'directory': '/elsewhere'}}
        with pytest.raises(FlowError):
            engine.call('run.call', args)
        assert len(engine.store.list('run')) == 1
        stored = engine.store.get('run', parent['id'])
        assert stored['status'] == 'active' and stored['children'] == []
    finally:
        engine.close()


def test_package_child_reads_caller_layout_and_raw_input(tmp_path):
    engine, instance = setup(tmp_path, remote=True)
    try:
        parent = engine.call('run.start', {'instance': 'caller', 'skill': 'parent'})
        response = engine.call('run.call', {'run': parent['id'], 'revision': 1, 'connection': 'delegate', 'input': 'free form sketch'})
        child = engine.call('run.context', {'run': response['child']['id']})
        assert child['run']['instance'] is None
        assert child['run']['input']['input'] == 'free form sketch'
        assert child['run']['input']['roadmap']['instance'] == 'caller'
        assert child['run']['input']['template'] == 'PRIVATE template.md'
        assert 'PRIVATE' not in dump(response)
    finally:
        engine.close()


def test_local_child_skill_context_applies_edge_bindings(tmp_path):
    engine, instance = setup(tmp_path, local=True)
    try:
        parent = engine.call('run.start', {'instance': 'caller', 'skill': 'parent', 'input': {'roadmap': 'parent roadmap', 'context': 'free form'}})
        context = engine.call('skill.context', {'run': parent['id'], 'skill': 'child'})
        assert context['input']['context'] == 'free form'
        assert context['input']['roadmap']['instance'] == 'caller'
        assert context['input']['template'] == 'LOCAL PRIVATE template.md'
    finally:
        engine.close()


def test_undeclared_bound_input_is_rejected_before_creation(tmp_path):
    engine, instance = setup(tmp_path, local=True)
    try:
        path = instance / 'process.yaml'
        document = load(path.read_text())
        document['parent']['delegate']['bind']['typo'] = 'unrecognized'
        path.write_text(dump(document))
        parent = engine.call('run.start', {'instance': 'caller', 'skill': 'parent'})
        with pytest.raises(FlowError, match='undeclared'):
            engine.call('run.call', {'run': parent['id'], 'revision': 1, 'connection': 'delegate'})
        assert len(engine.store.list('run')) == 1
    finally:
        engine.close()


def test_real_portal_delegates_research_with_caller_resources(tmp_path):
    from pathlib import Path
    import shutil
    examples = Path(__file__).parents[1] / 'examples'
    for name in ['portal', 'research', 'research-code']:
        shutil.copytree(examples / name, tmp_path / name)
    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        for name in ['portal', 'research']:
            engine.call('extension.install', {'path': str(tmp_path / name / 'extension')})
        for name in ['portal', 'research-code']:
            engine.call('instance.register', {'path': str(tmp_path / name / 'instance.yaml')})
        parent = engine.call('run.start', {'instance': 'portal', 'skill': 'flowkit-slate', 'input': 'free form goal'})
        discussion = engine.call('run.call', {'run': parent['id'], 'revision': 1, 'connection': 'slate-discuss', 'input': {'question': 'retry?', 'context': 'current design'}})
        discussion_id = discussion['child']['id']
        scoped = engine.call('run.context', {'run': discussion_id})['run']['input']
        assert scoped['roadmap']['instance'] == 'portal'
        assert scoped['roadmap']['path'] == 'roadmaps/discussions.yaml'
        assert scoped['roadmap']['content']['items']
        research = engine.call('run.call', {'run': discussion_id, 'revision': 1, 'connection': 'research', 'input': {'question': 'investigate retry'}})
        assert 'destination' not in research['child']
        worker = engine.call('run.context', {'run': research['child']['id']})['run']
        assert worker['instance'] == 'research-code'
        assert worker['input']['destination']['instance'] == 'portal'
        assert worker['input']['destination']['directory'] == 'Research/'
        assert worker['input']['destination']['instructions']['text']
        assert worker['input']['report_format'] == (tmp_path / 'portal/templates/research-report.md').read_text()
    finally:
        engine.close()
