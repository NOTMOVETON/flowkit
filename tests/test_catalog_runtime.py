"""Catalogue worker scopes, caller cards and pinned run lifecycle."""
import pytest
from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump


def install(engine, tmp_path, name='catalog', remote=None):
    root = tmp_path / name
    root.mkdir()
    process = {'skills': ['parent', 'child'],
               'parent': {'instructions': 'parent.md', 'skills': ['delegate'],
                          'delegate': {'use': 'child', 'caller': 'caller.md'}},
               'child': {'instructions': 'child.md', 'outputs': ['answer'],
                         'answer': {'required': True, 'meaning': 'meaning.md', 'format': 'format.md'}}}
    if remote:
        process['parent']['delegate']['source'] = remote
    (root / 'extension.yaml').write_text(dump({'format_version': 1, 'id': name, 'version': '1.0.0', 'process': 'process.yaml', 'material_types': {f'{name}.note': {'description': 'A short note'}}}))
    (root / 'process.yaml').write_text(dump(process))
    for file, text in {'parent.md': 'PARENT_PRIVATE', 'child.md': 'CHILD_PRIVATE', 'caller.md': 'CALLER_GUIDANCE', 'meaning.md': 'The answer', 'format.md': 'Text'}.items():
        (root / file).write_text(text)
    engine.call('extension.install', {'path': str(root)})
    return root


def test_scoped_catalog_run_and_contract(tmp_path):
    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        install(engine, tmp_path)
        parent = engine.call('run.start', {'extension': 'catalog@1.0.0', 'skill': 'parent'})
        context = engine.call('run.context', {'run': parent['id']})
        assert 'PARENT_PRIVATE' in dump(context)
        assert 'CHILD_PRIVATE' not in dump(context)
        summary = context['connections']['delegate']
        assert summary['contract']['outputs'] == {'answer': {'required': True}}
        assert 'instructions' not in summary
        explicit = engine.call('connection.describe', {'run': parent['id'], 'connection': 'delegate'})
        assert explicit['instructions'][0]['text'] == 'CALLER_GUIDANCE'
        assert explicit['contract']['outputs']['answer'] == {'required': True, 'meaning': 'The answer', 'format': 'Text'}
        assert context['material_types']['catalog.note'] == 'A short note'
        assert 'CHILD_PRIVATE' in dump(engine.call('skill.context', {'run': parent['id'], 'skill': 'child'}))
        call = engine.call('run.call', {'run': parent['id'], 'revision': 1, 'connection': 'delegate'})
        child = call['child']
        assert 'CHILD_PRIVATE' not in dump(call)
        assert 'call run.context --args' in call['worker_command']
        child_context = engine.call('run.context', {'run': child['id']})
        assert 'CHILD_PRIVATE' in dump(child_context)
        assert child_context['connections'] == {}
        with pytest.raises(FlowError):
            engine.call('run.finish', {'run': child['id'], 'revision': 1, 'result': None})
        engine.call('run.finish', {'run': child['id'], 'revision': 1, 'result': {'answer': 'done'}})
        fresh = engine.call('run.context', {'run': parent['id']})['run']
        assert fresh['status'] == 'active'
        engine.call('run.finish', {'run': parent['id'], 'revision': fresh['revision']})
    finally:
        engine.close()


def test_package_edge_and_local_replacement_are_pinned(tmp_path):
    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        install(engine, tmp_path, 'worker')
        install(engine, tmp_path, 'portal', {'package': 'worker@1.0.0'})
        config = tmp_path / 'instance.yaml'
        replacement = {'skills': ['local'], 'local': {'instructions': 'local.md'}}
        (tmp_path / 'local.md').write_text('LOCAL_PRIVATE')
        (tmp_path / 'process.yaml').write_text(dump(replacement))
        config.write_text(dump({'format_version': 1, 'id': 'local', 'extension': 'portal@1.0.0', 'process': 'process.yaml'}))
        engine.call('instance.register', {'path': str(config)})
        run = engine.call('run.start', {'instance': 'local'})
        (tmp_path / 'local.md').write_text('CHANGED')
        assert 'LOCAL_PRIVATE' in dump(engine.call('run.context', {'run': run['id']}))
        assert set(engine.call('instance.context', {'instance': 'local'})['entries']) == {'local'}
        parent = engine.call('run.start', {'extension': 'portal@1.0.0', 'skill': 'parent'})
        call = engine.call('run.call', {'run': parent['id'], 'revision': 1, 'skill': 'child', 'wait': False})
        assert call['child']['package'] == 'worker@1.0.0'
        assert call['parent']['status'] == 'active'
        with pytest.raises(FlowError):
            engine.call('run.call', {'run': call['child']['id'], 'revision': 1, 'skill': 'parent'})
    finally:
        engine.close()


def test_registered_instance_edge_and_independent_children(tmp_path):
    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        install(engine, tmp_path, 'worker')
        install(engine, tmp_path, 'portal', {'instance': 'worker-instance'})
        for name, extension in [('portal-instance', 'portal'), ('worker-instance', 'worker')]:
            path = tmp_path / f'{name}.yaml'
            path.write_text(dump({'format_version': 1, 'id': name, 'extension': f'{extension}@1.0.0'}))
            engine.call('instance.register', {'path': str(path)})
        card = engine.call('connection.describe', {'instance': 'portal-instance', 'caller_skill': 'parent', 'connection': 'delegate'})
        assert card['instance'] == 'worker-instance' and 'contract' in card
        parent = engine.call('run.start', {'instance': 'portal-instance', 'skill': 'parent'})
        first = engine.call('run.call', {'run': parent['id'], 'revision': 1, 'connection': 'delegate', 'wait': False})
        second = engine.call('run.call', {'run': parent['id'], 'revision': 2, 'connection': 'delegate', 'wait': False})
        assert first['child']['instance'] == 'worker-instance'
        engine.call('run.finish', {'run': first['child']['id'], 'revision': 1, 'result': 'Markdown result'})
        assert engine.call('run.context', {'run': second['child']['id']})['run']['revision'] == 1
        assert engine.call('run.context', {'run': parent['id']})['run']['status'] == 'active'
        instance_context = engine.call('instance.context', {'instance': 'worker-instance'})
        assert len(instance_context['runs']) == 2
        assert instance_context['entries']['parent']['calls'] == {'delegate': {'use': 'child'}}
        assert instance_context['entries']['child']['contract']['outputs'] == {'answer': {'required': True}}
        skill_context = engine.call('skill.context', {'instance': 'worker-instance', 'skill': 'parent'})
        assert skill_context['connections']['delegate']['contract']['outputs'] == {'answer': {'required': True}}
        with pytest.raises(FlowError):
            engine.call('skill.context', {'run': parent['id'], 'skill': 'child'})
        with pytest.raises(FlowError):
            engine.call('run.start', {'instance': 'portal-instance', 'caller_skill': 'parent', 'connection': 'delegate', 'skill': 'parent'})
    finally:
        engine.close()


@pytest.mark.parametrize('operation,args', [
    ('connection.describe', {'connection': 'missing'}),
    ('connection.describe', {'connection': 'missing', 'instance': 'x', 'run': 'y'}),
    ('run.start', {'extension': 'catalog@1.0.0', 'connection': 'delegate'}),
    ('run.start', {'extension': 'catalog@1.0.0', 'caller_skill': 'parent'}),
    ('skill.context', {'extension': 'catalog@1.0.0', 'skill': 'parent', 'caller_skill': 'parent'}),
])
def test_invalid_catalog_selectors_are_flow_errors(tmp_path, operation, args):
    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        install(engine, tmp_path)
        with pytest.raises(FlowError):
            engine.call(operation, args)
    finally:
        engine.close()
