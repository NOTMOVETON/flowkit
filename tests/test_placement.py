"""Publication uses the recipient layout, current map, and exact material store."""
from pathlib import Path
import shutil
from uuid import UUID

import pytest

from flowkit import placement
from flowkit.engine import Engine
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump, load


@pytest.fixture
def portal(tmp_path):
    examples = Path(__file__).parents[1] / 'examples'
    for name in ('portal', 'research', 'research-code'):
        shutil.copytree(examples / name, tmp_path / name)
    engine = Engine(tmp_path / 'workspace', create=True)
    for name in ('portal', 'research'):
        engine.call('extension.install', {'path': str(tmp_path / name / 'extension')})
    for name in ('portal', 'research-code'):
        engine.call('instance.register', {'path': str(tmp_path / name / 'instance.yaml')})
    yield engine, tmp_path / 'portal'
    engine.close()


def publish(portal, body, to='Research/Request creation/Гарантии безопасного повтора.md',
            *, request_id=None, **args):
    engine, root = portal
    draft = root.parent / 'draft.md'
    draft.write_text(body, encoding='utf-8')
    return engine.call('material.place', {'instance': 'portal', 'path': str(draft), 'to': to, **args},
                       request_id=request_id)


def test_foreign_report_has_recipient_map_and_immutable_revision(portal):
    engine, root = portal
    scope = engine.call('placement.context', {'instance': 'portal', 'role': 'research_reports',
                                             'type': 'research.report@0.4.1'})
    assert scope['directory'] == 'Research/'
    assert scope['subfolders'] == ['Request creation']
    assert 'Name the file' in scope['instructions']['text']
    assert scope['next'] == {'command': 'flowkit place portal SOURCE --to DEST --role research_reports',
                             'missing': ['SOURCE', 'DEST']}
    assert scope['type_info']['type'] == 'research.report@0.4.1'
    assert scope['type_info']['instructions']
    general = engine.call('placement.context', {'instance': 'portal'})
    assert list(general['roles']) == ['research_reports']
    assert general['next']['command'] == 'flowkit place portal SOURCE --to DEST'
    assert 'type_info' not in general

    index = root / 'map.yaml'
    before = load(index.read_text(encoding='utf-8'))
    cited = next(entry['note'] for entry in before['files']
                 if entry['path'].endswith('/Record created before timeout.md'))
    header = {'type': 'research.report', 'attributes': {'evidence_origin': 'illustrative'},
              'relations': [{'relation': 'cites', 'target': cited['id'], 'revision': cited['version']}]}
    text = f'---\n{dump(header)}---\n\n# Гарантии\n\nУчебный вывод.\n'
    result = publish(portal, text, request_id='report-1')
    assert UUID(result['id']).version == 4
    assert result['ref'] == f"{result['id']}@1"
    assert result['type'] == 'research.report@0.4.1'
    assert result['title'] == 'Гарантии безопасного повтора'
    assert not (root.parent / 'research-code' / result['path']).exists()
    assert load(index.read_text(encoding='utf-8'))['files'] == before['files'] + [
        {'path': result['path'], 'note': {key: result[key] for key in ('id', 'version', 'type')}}
    ]
    cached = engine.call('material.get', {'id': result['id'], 'revision': 1})
    assert cached['markdown'] == (root / result['path']).read_text(encoding='utf-8')
    assert cached['header']['attributes'] == header['attributes']
    assert cached['header']['relations'] == header['relations']
    assert engine.call('graph', {'id': result['id'], 'revision': 1})['edges'][0]['target']['id'] == cited['id']
    assert publish(portal, text, request_id='report-1') == result
    assert publish(portal, text) == result
    with pytest.raises(FlowError, match='already reserved'):
        publish(portal, 'Different draft')
    (root / result['path']).write_text('A human edit', encoding='utf-8')
    assert engine.call('workspace.sync') == {'view_errors': []}
    assert (root / result['path']).read_text(encoding='utf-8') == 'A human edit'
    assert engine.call('material.get', {'id': result['id'], 'revision': 1}) == cached


def test_research_worker_returns_placed_report_to_portal(portal):
    engine, root = portal
    parent = engine.call('run.start', {'instance': 'portal', 'skill': 'flowkit-slate', 'input': 'Retry'})
    discussion = engine.call('run.call', {'run': parent['id'], 'revision': 1,
                                         'connection': 'slate-discuss',
                                         'input': {'question': 'How can a creation be retried?', 'context': 'Portal'}})
    discussion_id = discussion['child']['id']
    research = engine.call('run.call', {'run': discussion_id, 'revision': 1, 'connection': 'research',
                                       'input': {'question': 'Which guarantees apply?'}})
    worker = engine.call('run.context', {'run': research['child']['id']})['run']
    destination = worker['input']['destination']
    assert (worker['instance'], destination['instance']) == ('research-code', 'portal')
    to = str(Path(destination['directory']) / destination['subfolders'][0] / 'Гарантии повтора.md')
    result = publish(portal, '---\ntype: research.report@0.4.1\n---\n# Research findings\n', to)
    exact = {'id': result['id'], 'version': result['version']}
    engine.call('run.finish', {'run': worker['id'], 'revision': 1, 'result': {'report': exact},
                               'materials': [exact]})
    resumed = engine.call('run.context', {'run': discussion_id})
    assert resumed['run']['status'] == 'active'
    assert resumed['children'][0]['materials'] == [exact]
    assert (root / result['path']).is_file()


def test_plain_markdown_and_new_subfolder(portal):
    engine, root = portal
    result = publish(portal, '# Результат\n', 'Research/Уведомления/Формат события.md')
    assert result['type'] == 'core.note@0.1.3'
    assert (root / result['path']).is_file()
    scope = engine.call('placement.context', {'instance': 'portal', 'role': 'research_reports'})
    assert scope['subfolders'] == ['Request creation', 'Уведомления']


def test_plain_typed_markdown_uses_command_metadata_and_infers_revision_id(portal):
    engine, root = portal
    to = 'Research/Request creation/Typed command note.md'
    metadata = {'attributes': {'evidence_origin': 'illustrative'}}
    first = publish(portal, '# Lean draft\n', to, type='research.report',
                    metadata=metadata, request_id='typed-command-note')
    assert first['type'] == 'research.report@0.4.1'
    assert publish(portal, '# Lean draft\n', to, type='research.report', metadata=metadata) == first
    assert engine.call('material.get', {'id': first['id'], 'revision': 1})['header']['attributes'] == metadata['attributes']
    with pytest.raises(FlowError, match='already reserved'):
        publish(portal, '# Lean draft\n', to, type='research.report')
    with pytest.raises(FlowError, match='Conflicting placement type'):
        publish(portal, '---\ntype: core.note\n---\nA body.\n', to, type='research.report')
    revision = {'based_on': 1, **metadata}
    second = publish(portal, '# Second draft\n', to, metadata=revision)
    assert (second['id'], second['version'], second['type']) == (first['id'], 2, first['type'])
    with pytest.raises(FlowError, match='Current version is 2'):
        publish(portal, '# A stale second draft\n', to, metadata=revision)
    assert '# Second draft' in (root / to).read_text()


def test_instance_layout_override_controls_placement_and_bindings(portal):
    engine, root = portal
    config = root / 'instance.yaml'
    config.write_text(dump({**load(config.read_text()), 'layout': 'layout.yaml'}))
    (root / 'layout.yaml').write_text(dump({'roles': {'research_reports': {'directory': 'Notes/Research/'}}}))
    (root / 'project.md').write_text('Repository: ../application')
    description = engine.call('instance.context', {'instance': 'portal'})
    assert description['instance_files'][0]['text'] == 'Repository: ../application'
    direct = engine.call('skill.context', {'instance': 'portal', 'skill': 'flowkit-slate'})
    assert direct['instance_files'][0]['text'] == 'Repository: ../application'
    context = engine.call('placement.context', {'instance': 'portal', 'role': 'research_reports'})
    assert context['directory'] == 'Notes/Research/'
    assert 'Name the file' in context['instructions']['text']
    parent = engine.call('run.start', {'instance': 'portal', 'skill': 'flowkit-slate', 'input': 'Retry'})
    assert engine.call('run.context', {'run': parent['id']})['instance_files'][0]['text'] == 'Repository: ../application'
    discussion = engine.call('run.call', {'run': parent['id'], 'revision': 1,
                                         'connection': 'slate-discuss',
                                         'input': {'question': 'What should we verify?', 'context': 'Portal'}})
    research = engine.call('run.call', {'run': discussion['child']['id'], 'revision': 1, 'connection': 'research',
                                       'input': {'question': 'How should retries be handled?'}})
    worker = engine.call('run.context', {'run': research['child']['id']})
    assert worker['run']['input']['destination']['directory'] == 'Notes/Research/'
    placed = publish(portal, '# New placement\n', 'Notes/Research/New.md')
    assert (root / placed['path']).is_file()


@pytest.mark.parametrize('to', [
    'Discussions/Новый.md',
    'Research/../Новый.md',
    'Research/Новый.txt',
    '/Research/Новый.md',
    'Research/Request creation/Record created before timeout.md',
    'Research/Ссылка/Новый.md',
    'Research/Ссылка.md',
])
def test_refuses_escape_symlinks_and_existing_paths(portal, to):
    engine, root = portal
    outside = root.parent / 'outside'
    outside.mkdir()
    section = root / 'Research'
    (section / 'Ссылка').symlink_to(outside, target_is_directory=True)
    (section / 'Ссылка.md').symlink_to(outside / 'Новый.md')
    before = (root / 'map.yaml').read_bytes()
    with pytest.raises(FlowError):
        publish(portal, 'A draft', to, role='research_reports')
    assert list(outside.iterdir()) == []
    assert (root / 'map.yaml').read_bytes() == before
    assert engine.call('material.list', {'instance': 'portal'}) == {'materials': []}


@pytest.mark.parametrize('revise', [False, True])
def test_pending_publication_recovers_after_map_write_failure(portal, monkeypatch, revise):
    engine, root = portal
    original = placement._write
    draft = 'A draft'
    if revise:
        first = publish(portal, 'First version')
        draft = f"---\nid: {first['id']}\nbased_on: 1\n---\nA revised draft\n"

    def fail_map(directory, name, content, **kwargs):
        if name == 'map.yaml':
            raise OSError('Simulated map write failure')
        return original(directory, name, content, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(placement, '_write', fail_map)
        response = publish(portal, draft, request_id='pending')
        assert response['committed']
        assert 'Simulated map write failure' in response['view_errors'][0]
    result = response['result']
    assert (root / result['path']).is_file()
    assert engine.call('workspace.sync') == {'view_errors': []}
    assert publish(portal, draft, request_id='pending') == result
    index = load((root / 'map.yaml').read_text(encoding='utf-8'))
    versions = [entry['note']['version'] for entry in index['files'] if entry['path'] == result['path']]
    assert versions == [2 if revise else 1]


def test_revision_updates_map_and_preserves_exact_previous_version(portal):
    engine, root = portal
    first = publish(portal, '# First version\n')
    draft = f"---\nid: {first['id']}\nbased_on: 1\n---\n# Revised version\n"
    add_draft = root.parent / 'add.md'
    add_draft.write_text(draft, encoding='utf-8')
    with pytest.raises(FlowError, match='material.place'):
        engine.call('material.add', {'instance': 'portal', 'path': str(add_draft)})
    second = publish(portal, draft, request_id='revision-2')
    assert second['id'] == first['id']
    assert second['version'] == 2
    assert publish(portal, draft, request_id='revision-2') == second
    assert publish(portal, draft) == second
    assert 'Revised version' in (root / second['path']).read_text(encoding='utf-8')
    index = load((root / 'map.yaml').read_text(encoding='utf-8'))
    entries = [entry['note'] for entry in index['files'] if entry['path'] == second['path']]
    assert len(entries) == 1
    assert entries[0]['version'] == 2
    old = engine.call('material.get', {'id': first['id'], 'revision': 1})
    assert 'First version' in old['markdown']
    with pytest.raises(FlowError, match='stale'):
        publish(portal, draft.replace('Revised', 'Stale'))
    (root / second['path']).write_text('Human edit', encoding='utf-8')
    with pytest.raises(FlowError, match='changed or is missing'):
        publish(portal, draft.replace('based_on: 1', 'based_on: 2'))
    assert (root / second['path']).read_text(encoding='utf-8') == 'Human edit'


def test_competing_writers_do_not_overwrite(portal):
    from concurrent.futures import ThreadPoolExecutor

    engine, root = portal
    drafts = [root.parent / 'one.md', root.parent / 'two.md']
    for draft in drafts:
        draft.write_text(f'# Draft {draft.stem}', encoding='utf-8')
    path = 'Research/Request creation/Отчёт.md'

    def attempt(draft):
        competing = Engine(engine.store.root)
        try:
            args = {'instance': 'portal', 'path': str(draft), 'to': path}
            try:
                return competing.call('material.place', args)
            except FlowError as exc:
                return str(exc)
        finally:
            competing.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(attempt, drafts))
    assert sum(isinstance(result, dict) for result in results) == 1
    assert any(isinstance(result, str) and 'already reserved' in result for result in results)
    winner = next(result for result in results if isinstance(result, dict))
    stored = engine.call('material.get', {'id': winner['id'], 'revision': 1})
    assert (root / path).read_text(encoding='utf-8') == stored['markdown']


def test_archive_and_revision_of_mapped_standalone_note(portal):
    engine, root = portal
    document = load((root / 'map.yaml').read_text())
    entry = next(item for item in document['files'] if item['path'].endswith('/Record created before timeout.md'))
    identifier = entry['note']['id']
    path = root / entry['path']
    before = path.read_text()
    result = publish(portal, f'---\nid: {identifier}\nbased_on: 1\n---\nУточнённое наблюдение.', entry['path'])
    assert result['id'] == identifier and result['version'] == 2
    assert result['type'] == 'core.note@0.1.1'
    archive = root / 'archive' / identifier
    assert (archive / 'v1' / path.name).read_text() == before
    assert (archive / 'v2' / path.name).read_text() == path.read_text()
    assert engine.call('material.get', {'id': identifier, 'revision': 1})['markdown'] == before
    assert not (engine.store.root / 'materials').exists()
