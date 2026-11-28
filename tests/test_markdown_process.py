"""Markdown orchestration and short skill work have distinct contracts."""
import pytest

from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump


def package(tmp_path, process='---\nentry: portal\n---\nPRIVATE_PROCESS_BODY'):
    root = tmp_path / 'provider'
    root.mkdir(exist_ok=True)
    (root / 'extension.yaml').write_text(dump({
        'format_version': 1, 'id': 'prose', 'version': '0.1.0',
        'exports': ['portal', 'synthesize'], 'process': 'process.md',
        'interface': {'output': {'type': 'object', 'required': ['answer']},
                      'result_material_types': ['prose.report']},
        'material_types': {'prose.report': {'description': 'Final report'}},
    }))
    (root / 'process.md').write_text(process)
    for name in ('portal', 'synthesize', 'hidden'):
        folder = root / 'skills' / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'SKILL.md').write_text(f'---\nname: {name}\ndescription: {name} description\n---\nBODY_{name}')
    return root


@pytest.mark.parametrize('text', ['entry: portal\nNo frontmatter', '---\nentry: missing\n---\nBody',
                                  '---\nentry: portal\n---\n  ', '---\nentry: portal\nextra: invalid\n---\nBody'])
def test_malformed_process_rejected(tmp_path, text):
    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        with pytest.raises(FlowError):
            engine.call('extension.install', {'path': str(package(tmp_path, text))})
    finally:
        engine.close()


def test_full_and_partial_contracts_checkpoint_and_restart(tmp_path):
    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        engine.call('extension.install', {'path': str(package(tmp_path))})
        card = engine.call('extension.describe', {'extension': 'prose@0.1.0'})
        assert set(card['entries']) == {'portal', 'synthesize'}
        assert 'PRIVATE_PROCESS_BODY' not in dump(card) and 'BODY_hidden' not in dump(card)
        full = engine.call('run.start', {'extension': 'prose@0.1.0', 'skill': 'portal'})
        context = engine.call('run.context', {'run': full['id']})
        assert 'PRIVATE_PROCESS_BODY' in dump(context['instructions'])
        for result in ('plain text', {'answer': 'missing report'}):
            with pytest.raises(FlowError):
                engine.call('run.finish', {'run': full['id'], 'revision': 1, 'result': result})
        full = engine.call('run.checkpoint', {'run': full['id'], 'revision': 1, 'note': 'Ready to synthesize', 'skill': 'synthesize'})
        short = engine.call('run.start', {'extension': 'prose@0.1.0', 'skill': 'synthesize', 'input': 'Short assignment'})
        context = engine.call('run.context', {'run': short['id']})
        assert 'BODY_synthesize' in dump(context['instructions'])
        assert 'PRIVATE_PROCESS_BODY' not in dump(context['instructions'])
        with pytest.raises(FlowError, match='partial'):
            engine.call('run.checkpoint', {'run': short['id'], 'revision': 1, 'note': 'Escalate', 'skill': 'portal'})
        assert engine.call('run.finish', {'run': short['id'], 'revision': 1, 'result': 'Plain prose'})['status'] == 'completed'
        engine.close()
        engine = Engine(tmp_path / 'workspace')
        restored = engine.call('run.context', {'run': full['id']})
        assert restored['run']['state'] == 'synthesize' and restored['run']['revision'] == 2
        assert 'BODY_synthesize' in dump(restored['instructions'])
        report = tmp_path / 'report.md'
        report.write_text('---\ntype: prose.report\ntitle: Final report\n---\nActual results')
        material = engine.call('material.add', {'run': full['id'], 'path': str(report)})
        refs = [{'id': material['id'], 'revision': material['revision']}]
        finished = engine.call('run.finish', {'run': full['id'], 'revision': 2,
                                             'result': {'answer': 'Complete'}, 'materials': refs})
        assert finished['status'] == 'completed' and finished['result_materials'] == refs
    finally:
        engine.close()


def test_skill_context_is_readonly_and_obeys_scope_and_inputs(tmp_path):
    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        engine.call('extension.install', {'path': str(package(tmp_path))})
        full = engine.call('run.start', {'extension': 'prose@0.1.0', 'skill': 'portal', 'input': 'Pinned input'})
        source = tmp_path / 'source.md'
        source.write_text('---\ntype: prose.report\ntitle: Source\n---\nPinned source')
        material = engine.call('material.add', {'run': full['id'], 'path': str(source)})
        refs = [{'id': material['id'], 'revision': material['revision']}]
        bound = engine.call('run.start', {'extension': 'prose@0.1.0', 'skill': 'portal',
                                         'input': 'Bound input', 'materials': refs})
        bound_context = engine.call('skill.context', {'run': bound['id'], 'skill': 'hidden'})
        assert bound_context['input_materials'][0]['header']['title'] == 'Source'
        before = engine.call('run.get', {'run': full['id']})
        context = engine.call('skill.context', {'run': full['id'], 'skill': 'hidden'})
        assert context['input'] == 'Pinned input' and context['input_materials'] == []
        assert 'BODY_hidden' in dump(context['instructions'])
        assert engine.call('skill.context', {'run': full['id'], 'skill': 'hidden', 'input': 'Override'})['input'] == 'Override'
        assert engine.call('run.get', {'run': full['id']}) == before
        assert len(engine.call('run.list')['runs']) == 2
        assert engine.call('skill.context', {'extension': 'prose@0.1.0', 'skill': 'synthesize', 'input': 'One shot'})['input'] == 'One shot'
        for operation in ('skill.context', 'run.start'):
            with pytest.raises(FlowError):
                engine.call(operation, {'extension': 'prose@0.1.0', 'skill': 'hidden'})
        assert len(engine.call('run.list')['runs']) == 2
    finally:
        engine.close()


def test_direct_connection_work_has_host_origin_without_host_worker_data(tmp_path):
    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        engine.call('extension.install', {'path': str(package(tmp_path))})
        host_worker = tmp_path / 'host.md'
        host_worker.write_text('HOST_WORKER_SECRET')
        config = tmp_path / 'host.yaml'
        config.write_text(dump({'format_version': 1, 'id': 'host', 'extension': 'prose@0.1.0',
                                'instructions': str(host_worker),
                                'connections': {'provider': {'extension': 'prose@0.1.0'}}}))
        engine.call('instance.register', {'path': str(config)})
        run = engine.call('run.start', {'instance': 'host', 'connection': 'provider', 'skill': 'synthesize'})
        assert run['parent'] is None and run['instance'] is None
        assert run['origin'] == {'instance': 'host', 'connection': 'provider'}
        assert engine.call('run.list', {'instance': 'host'})['runs'][0]['id'] == run['id']
        assert engine.call('instance.context', {'instance': 'host'})['runs'][0]['id'] == run['id']
        context = engine.call('run.context', {'run': run['id']})
        assert 'HOST_WORKER_SECRET' not in dump(context)
        context = engine.call('skill.context', {'instance': 'host', 'connection': 'provider', 'skill': 'synthesize'})
        assert 'HOST_WORKER_SECRET' not in dump(context)
    finally:
        engine.close()
