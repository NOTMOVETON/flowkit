"""Independent CLI regressions for semantic automatic project snapshots."""

from pathlib import Path
import shutil
import sys

import pytest

from flowkit import cli
from flowkit.engine import Engine
from flowkit.tracing import Trace
from flowkit.yamlio import dump, load


@pytest.fixture
def projection_project(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('XDG_STATE_HOME', str(tmp_path / 'traces'))
    root = tmp_path / 'project with spaces'
    shutil.copytree(Path(__file__).parents[1] / 'examples/portal', root)
    workspace = tmp_path / 'workspace'
    paths = {
        'active': 'data/decisions.yaml',
        'map': 'data/knowledge.yaml',
        'discussion_plan': 'data/topics.yaml',
        'implementation_plan': 'data/deliveries.yaml',
    }
    (root / 'data').mkdir()
    values = {
        'active': {'format_version': 1, 'work': [
            {'id': 'projection-work', 'entry': 'slate-discuss', 'status': 'waiting',
             'stage': 'review-architecture', 'waiting_for': 'external-research',
             'custom-note': 'current-state-only-marker'}]},
        'map': {'format_version': 1, 'files': [
            {'path': f'notes/entry-{index:04d}.md'} for index in range(800)]},
        'discussion_plan': {'items': [{'id': 'projection-topic', 'title': 'Discuss retry scope', 'status': 'planned'}]},
        'implementation_plan': {'items': [{'id': 'projection-delivery', 'title': 'Implement an accepted slice', 'status': 'planned'}]},
    }
    for role, value in values.items():
        (root / paths[role]).write_text(dump(value))
    (root / 'declared-layout.yaml').write_text(dump({
        'format_version': 1, 'id': 'projection',
        'roles': {role: {'reference': path} for role, path in paths.items()},
    }))
    instructions = '# Exact project rules\n\nPreserve the user example:\n\n```yaml\npolicy:\n  key: exact-instruction-example\n```\n'
    narrative = '# A narrative with a familiar filename\n\n```yaml\nkeep: exact-narrative-example\n```\n'
    (root / 'rules.md').write_text(instructions)
    # Semantics follow declared roles, not a filename such as state.yaml.
    (root / 'state.yaml').write_text(narrative)
    config = load((root / 'instance.yaml').read_text())
    config.update(instructions='rules.md', layout='declared-layout.yaml',
                  context_files=[*paths.values(), 'state.yaml'])
    (root / 'instance.yaml').write_text(dump(config))
    engine = Engine(workspace, create=True)
    engine.call('extension.install', {'path': str(root / 'extension')})
    engine.call('instance.register', {'path': str(root / 'instance.yaml')})
    assignment = 'Assess retry semantics.\n\n```yaml\nrequest:\n  value: exact-user-input\n```\n'
    run = engine.call('run.start', {'instance': 'portal', 'skill': 'slate-discuss', 'input': assignment})

    def invoke(*arguments):
        monkeypatch.setattr(sys, 'argv', ['flowkit', '--workspace', str(workspace), *arguments])
        cli.main()
        return capsys.readouterr().out

    yield {'root': root, 'workspace': workspace, 'paths': paths, 'values': values,
           'engine': engine, 'run': run, 'invoke': invoke,
           'instructions': instructions, 'narrative': narrative, 'assignment': assignment}
    engine.close()


@pytest.mark.parametrize('query', ['skill', 'resume', 'project'])
def test_default_queries_project_declared_data_without_raw_yaml(projection_project, query):
    p = projection_project
    arguments = {
        'skill': ('context', 'portal', '--skill', 'slate-discuss'),
        'resume': ('resume', p['run']['id']),
        'project': ('context', 'portal', '--section', 'project'),
    }[query]
    text = p['invoke'](*arguments)
    for role, relative in p['paths'].items():
        assert str(p['root'] / relative) in text
        assert (p['root'] / relative).read_text().rstrip() not in text
    assert 'projection-work' in text and 'external-research' in text
    assert 'projection-topic' in text and 'projection-delivery' in text
    assert '800' in text and 'entry-0000.md' in text
    assert 'entry-0799.md' not in text
    assert '--source' in text and 'state portal' in text
    assert p['narrative'].rstrip() in text
    if query != 'project':
        assert p['instructions'].rstrip() in text
    # Growth in a declared map cannot grow the automatic response with every row.
    large_size = len(text)
    small = dict(p['values']['map'], files=p['values']['map']['files'][:8])
    (p['root'] / p['paths']['map']).write_text(dump(small))
    small_text = p['invoke'](*arguments)
    assert abs(large_size - len(small_text)) < 500


def test_exact_input_instructions_source_and_diagnostics_remain_available(projection_project):
    p = projection_project
    text = p['invoke']('resume', p['run']['id'])
    assert p['assignment'].rstrip() in text
    assert p['instructions'].rstrip() in text
    assert p['narrative'].rstrip() in text
    source = str(p['root'] / p['paths']['map'])
    exact = p['invoke']('context', 'portal', '--source', source)
    assert (p['root'] / p['paths']['map']).read_text() in exact
    full = load(p['invoke']('--full-context', 'resume', p['run']['id']))['result']
    assert full['run']['input'] == p['assignment']
    snapshots = {item['source']: item['text'] for item in full['instance_files']}
    assert snapshots[source] == (p['root'] / p['paths']['map']).read_text()


@pytest.mark.parametrize('invalid', ['work: [\n', 'work: wrong-type\n'])
def test_invalid_declared_state_is_an_error_with_exact_source_recovery(projection_project, invalid):
    p = projection_project
    source = p['root'] / p['paths']['active']
    source.write_text(invalid)
    text = p['invoke']('resume', p['run']['id'])
    assert 'Unavailable:' in text and '--source' in text
    assert invalid.rstrip() not in text
    assert p['instructions'].rstrip() in text and p['assignment'].rstrip() in text
    exact = p['invoke']('context', 'portal', '--source', str(source))
    assert invalid in exact


def test_resume_reads_current_project_data_and_keeps_pinned_instructions(projection_project):
    p = projection_project
    first = p['invoke']('resume', p['run']['id'])
    assert 'projection-work' in first
    changed = {'work': [{'id': 'changed-current-work', 'status': 'active'}]}
    (p['root'] / p['paths']['active']).write_text(dump(changed))
    (p['root'] / 'rules.md').write_text('An instruction edit after the run started.')
    second = p['invoke']('resume', p['run']['id'])
    assert 'changed-current-work' in second and 'projection-work' not in second
    assert p['instructions'].rstrip() in second
    assert 'An instruction edit after the run started.' not in second
    assert p['engine'].call('run.get', {'run': p['run']['id']})['revision'] == 1


def test_report_retains_historical_raw_output_but_does_not_invent_new_delivery(projection_project):
    p = projection_project
    source = p['root'] / p['paths']['active']
    historical = 'work: []\ncustom-note: old-state-only-marker\n'
    tracer = Trace(p['workspace'], create=True)
    try:
        identifier = tracer.start(None, None, 'run.context', {'run': 'historical-run'},
                                  command='flowkit resume historical-run')
        tracer.finish(identifier, {'ok': True, 'result': {
            'instance_files': [{'source': str(source), 'text': historical}]},
            'rendered_output': 'Historical ordinary response\n\n' + historical},
            operation='run.context', files={})
    finally:
        tracer.db.close()
    (p['workspace'] / 'flowkit.yaml').write_text('instruction_report: report.md\n')
    output = p['invoke']('resume', p['run']['id'])
    report = (p['workspace'] / 'report.md').read_text()
    assert 'custom-note: old-state-only-marker' in report
    assert 'custom-note: current-state-only-marker' not in report
    assert p['instructions'].rstrip() in output
    assert 'exact-instruction-example' in report and 'exact-user-input' in report
    assert all(line in report for line in output.splitlines() if line.strip())
