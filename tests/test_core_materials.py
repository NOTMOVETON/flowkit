"""Shared notes and version-pinned links work inside domain instances."""
from pathlib import Path

import pytest

from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump


ROOT = Path(__file__).resolve().parents[1]


def test_core_notes_domain_and_exact_bidirectional_graph(tmp_path):
    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        engine.call('extension.install', {'path': str(ROOT / 'tests/fixtures/extensions/discussion')})
        config = tmp_path / 'instance.yaml'
        config.write_text(dump({'format_version': 1, 'id': 'project', 'extension': 'discussion@0.1.0'}))
        engine.call('instance.register', {'path': str(config)})
        package = engine.store.get('package', 'discussion@0.1.0')
        assert 'core.note' not in package['manifest']['material_types']

        def add(filename, **header):
            draft = tmp_path / filename
            draft.write_text('---\n' + dump(header) + '---\n\nOrdinary useful text.\n')
            return engine.call('material.add', {'instance': 'project', 'path': str(draft)})

        first = add('source-note.md', id='source', version=1, type='core.note')
        assert first['title'] == 'source-note'
        published = engine.call('material.get', {'id': 'source', 'revision': 1})['header']
        assert published == {'id': 'source', 'version': 1, 'type': 'core.note@0.1.1', 'relations': []}
        link = {'relation': 'core.based_on@0.1.1', 'target': {'kind': 'note', 'id': 'source', 'version': 1}}
        second = add('second.md', id='second', type='core.note@0.1.1', relations=[link])
        add('source-note.md', id='source', type='core.note@0.1.1', based_on=1)
        assert engine.call('material.get', {'id': 'second', 'revision': 1})['header']['relations'] == [link]
        request = {'id': 'source', 'revision': 1, 'direction': 'incoming', 'relation': 'core.based_on'}
        result = engine.call('graph', request)
        assert result == engine.call('graph', request)
        assert result['edges'] == [{'source': {'id': 'second', 'revision': 1}, 'relation': link['relation'],
                                    'target': {'id': 'source', 'revision': 1}}]
        assert len(engine.call('graph', {'id': second['id'], 'revision': 1})['nodes']) == 2
        assert engine.call('graph', {**request, 'revision': 2})['edges'] == []
        description = engine.call('material.describe', {'instance': 'project', 'type': 'core.based_on@0.1.1'})
        assert description['instructions'].strip()
        assert engine.call('material.describe', {'instance': 'project', 'type': 'core.note', 'relations': True})['relation_types']
        assert engine.call('graph', {**request, 'relation': 'core.based_on@9.0.0'})['edges'] == []
        with pytest.raises(FlowError):
            add('duplicate.md', type='core.note', relations=[link, {**link, 'relation': 'core.based_on'}])
        with pytest.raises(FlowError):
            add('bad.md', type='core.note', relations=[{**link, 'target': {**link['target'], 'version': 99}}])
    finally:
        engine.close()


def test_installed_core_versions_keep_their_own_definitions(tmp_path):
    import shutil
    from flowkit.yamlio import load

    older = tmp_path / 'old-core'
    shutil.copytree(ROOT / 'flowkit/bundled/core', older)
    manifest = load((older / 'extension.yaml').read_text())
    manifest['version'] = '0.1.0'
    (older / 'extension.yaml').write_text(dump(manifest))
    (older / 'relations/based_on.md').write_text('The original relation definition.')

    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        engine.call('extension.install', {'path': str(older)})
        engine.call('extension.install', {'path': str(ROOT / 'tests/fixtures/extensions/discussion')})
        config = tmp_path / 'instance.yaml'
        config.write_text(dump({'format_version': 1, 'id': 'project', 'extension': 'discussion@0.1.0'}))
        engine.call('instance.register', {'path': str(config)})
        draft = tmp_path / 'Source.md'
        draft.write_text('---\ntype: core.note@0.1.0\nid: source\n---\nOriginal.')
        engine.call('material.add', {'instance': 'project', 'path': str(draft)})
        link = {'relation': 'core.based_on@0.1.0', 'target': {'kind': 'note', 'id': 'source', 'version': 1}}
        draft.write_text('---\n' + dump({'type': 'core.note', 'relations': [link]}) + '---\nNew note.')
        note = engine.call('material.add', {'instance': 'project', 'path': str(draft)})
        record = engine.call('material.get', {'id': note['id'], 'revision': 1})
        assert record['header']['type'] == 'core.note@0.1.1'
        assert record['header']['relations'] == [link]
        get_type = {'instance': 'project', 'type': 'core.note@0.1.0'}
        assert engine.call('material.describe', get_type)['header_schema']['properties']['type']['const'] == get_type['type']
        older_link = engine.call('material.describe', {**get_type, 'type': link['relation']})
        assert older_link['instructions'] == 'The original relation definition.'
    finally:
        engine.close()
