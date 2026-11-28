"""Acceptance checks for the public prose contract and its structured escape hatch."""

from pathlib import Path
import shlex
import shutil
import sys

import pytest

from flowkit import cli, instruction_report, packages
from flowkit.engine import Engine
from flowkit.context_output import compact_worker_context
from flowkit.response_output import overview_text, render_response, structured_text
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump, load


@pytest.fixture
def project(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('XDG_STATE_HOME', str(tmp_path / 'traces'))
    root = tmp_path / 'project with spaces'
    shutil.copytree(Path(__file__).parents[1] / 'examples/portal', root)
    workspace = tmp_path / 'workspace'
    engine = Engine(workspace, create=True)
    engine.call('extension.install', {'path': str(root / 'extension')})
    engine.call('instance.register', {'path': str(root / 'instance.yaml')})

    def invoke(*arguments, ok=True):
        monkeypatch.setattr(sys, 'argv', ['flowkit', '--workspace', str(workspace), *arguments])
        if ok:
            cli.main()
        else:
            with pytest.raises(SystemExit) as failure:
                cli.main()
            assert failure.value.code == 1
        return capsys.readouterr().out

    yield engine, root, workspace, invoke
    engine.close()


def test_overview_separates_work_runtime_and_plans_and_names_project(project):
    engine, root, workspace, invoke = project
    config = load((root / 'instance.yaml').read_text())
    config['description'] = 'A portal for invitation based registration.'
    (root / 'instance.yaml').write_text(dump(config))
    started = engine.call('run.start', {'instance': 'portal', 'skill': 'flowkit-slate', 'input': 'Review retry behavior.'})
    child = engine.call('run.call', {'run': started['id'], 'revision': 1, 'connection': 'slate-discuss'})
    text = invoke('context', 'portal')
    assert config['description'] in text
    assert '## Project work' in text and 'discussion-07' in text
    assert '## Runtime runs' in text and started['id'] in text and 'waiting' in text
    assert '## Plans' in text and 'retry' in text
    assert '4e7095f9' not in text  # unrelated material dumps do not fill discovery output
    assert '## Sources and common rules' in text
    assert 'configuration_digest' not in text and '```yaml' not in text
    assert len(text.splitlines()) <= 75
    direct = invoke('call', 'instance.context', '--args', '{instance: portal}')
    assert direct == text
    state = invoke('state', 'portal')
    assert state == invoke('call', 'state.read', '--args', '{instance: portal, roles: [active]}')
    assert 'Save concurrency token' in state and 'discussion-07' in state
    structured = load(invoke('--format', 'yaml', 'context', 'portal'))
    assert structured['ok'] and structured['result']['project_state'][0]['value']['work']
    assert child['child']['id'] != 'discussion-07'


def test_source_lookup_preserves_exact_text_and_shell_quotes_ids(project):
    engine, root, workspace, invoke = project
    source_file = root / 'rules # quoted.md'
    source_text = '# Style\n\nKeep `literal` punctuation.  \n\n'
    source_file.write_text(source_text)
    config = load((root / 'instance.yaml').read_text())
    config['instructions'] = source_file.name
    (root / 'instance.yaml').write_text(dump(config))
    full = engine.call('instance.context', {'instance': 'portal'})
    source = next(item['id'] for item in full['source_catalog'] if item['id'].endswith(source_file.name))
    text = invoke('context', 'portal', '--source', source)
    assert source_text in text
    assert 'Open source file' in text and '%23' in text and '%20' in text
    catalog = invoke('context', 'portal', '--section', 'project')
    command_line = next(line for line in catalog.splitlines() if '--source' in line and 'rules' in line)
    assert shlex.split(command_line)[-1] == source
    assert text == invoke('call', 'instance.context', '--args', dump({'instance': 'portal', 'source': source}))
    diagnostic = load(invoke('--full-context', 'context', 'portal', '--source', source))
    assert diagnostic['result']['sources'][0]['text'] == source_text
    rejected = invoke('context', 'portal', '--source', '../secret.md', ok=False)
    assert 'Action failed' in rejected and 'Unknown context source' in rejected
    with pytest.raises(FlowError, match='section or a source'):
        engine.call('instance.context', {'instance': 'portal', 'section': 'project', 'source': source})
    assert list(instruction_report.instruction_sections('instance.context', full)) == []
    selected = engine.call('instance.context', {'instance': 'portal', 'source': source})
    assert any(item[3] == source_text for item in instruction_report.instruction_sections('instance.context', selected))


def test_resume_retains_revision_waiting_and_terminal_context_has_no_checkpoint(project):
    engine, root, workspace, invoke = project
    run = engine.call('run.start', {'instance': 'portal', 'skill': 'slate-execute', 'input': 'Implement the copy.'})
    paused = engine.call('run.pause', {'run': run['id'], 'revision': 1, 'question': 'Which wording?'})
    text = invoke('resume', run['id'])
    assert run['id'] in text and 'waiting' in text and 'revision' in text and 'Which wording?' in text
    compact = load(invoke('--format', 'yaml', 'resume', run['id']))['result']
    assert compact['run_id'] == run['id'] and compact['revision'] == paused['revision']
    assert compact['status'] == 'waiting' and compact['parent'] is None
    engine.call('run.resume', {'run': run['id'], 'revision': compact['revision'], 'answer': 'Use retry.'})
    engine.call('run.finish', {'run': run['id'], 'revision': 3, 'result': {'result': 'Copy updated.'}})
    completed = invoke('resume', run['id'])
    assert 'completed' in completed and 'Copy updated' in completed
    assert '## Continue this run' not in completed


def test_next_is_a_candidate_and_errors_trace_exact_output(project):
    engine, root, workspace, invoke = project
    next_text = invoke('call', 'roadmap.context', '--args', '{instance: portal, entry: slate-discuss, mode: next}')
    assert 'next unlinked plan item in document order' in next_text
    assert 'readiness have not been evaluated' in next_text
    assert 'Exact task' in next_text and 'Invitation-based' in next_text
    (workspace / 'flowkit.yaml').write_text('instruction_report: report.md\n')
    failed = invoke('--trace', 'resume', 'missing-run', ok=False)
    assert 'Action failed: run.context' in failed and 'Trace: ' in failed
    trace_id = failed.split('Trace: ')[1].strip()
    trace = load(invoke('--format', 'yaml', 'trace', trace_id, '--details'))['result']['calls'][0]
    assert trace['response']['rendered_output'] == failed
    report = (workspace / 'report.md').read_text()
    assert 'Action failed: run.context' in report


def test_install_receipt_and_explicit_worker_trace_continuity(project):
    engine, root, workspace, invoke = project
    receipt = invoke('install', str(root / 'extension'))
    assert 'slate@0.5.1' in receipt and 'Action failed' not in receipt
    started_text = invoke('--trace', 'start', 'portal', 'flowkit-slate', '--input', 'Review retry.')
    assert 'Trace: ' in started_text and '--trace-parent' in started_text
    listed = engine.call('run.list', {'instance': 'portal'})['runs']
    run = listed[-1]
    child_text = invoke('--trace', 'delegate', run['id'], 'slate-discuss', '--revision', str(run['revision']))
    assert '--trace-parent' in child_text and 'Worker command' in child_text


def test_default_command_lifecycle_uses_actual_receipt_shapes(project):
    engine, root, workspace, invoke = project
    assert 'workspace' in invoke('init', str(workspace))
    extension = Path(__file__).parents[1] / 'examples/prototyping/extension'
    for _ in range(2):
        installed = invoke('install', str(extension))
        assert 'prototyping@0.1.1' in installed and 'installed' in installed
    assert 'created' in invoke('create', 'prototyping@0.1.1', 'created', str(root / 'created'))
    assert 'created' in invoke('register', str(root / 'created'))
    started = invoke('start', 'created', 'prototype', '--input', 'Observe a sequential retry.')
    run = engine.call('run.list', {'instance': 'created'})['runs'][0]
    assert run['id'] in started and 'revision' in started
    assert 'Observe a sequential retry.' in invoke('resume', run['id'])
    assert '## Common instructions' in invoke('context', 'created', '--section', 'instructions')
    assert 'Project state' in invoke('state', 'portal')
    doc = engine.call('state.read', {'instance': 'portal'})['documents'][0]
    changes = root / 'changes.yaml'
    changes.write_text(dump([{'role': 'active', 'expected': doc['digest'], 'value': doc['value']}]))
    saved = invoke('state', 'portal', '--save', str(changes))
    assert 'Project state saved' in saved and 'Save concurrency token' in saved
    finished = invoke('finish', run['id'], '--revision', str(run['revision']), '--result', 'Two retries produced one record.')
    assert 'completed' in finished and 'Two retries produced one record.' in finished
    assert 'Action failed' not in finished and 'input_snapshot' not in finished


def test_bounded_overview_and_neutral_unknown_data():
    context = {'instance': 'large', 'package': 'sample@1.0.0', 'instance_directory': '/project',
               'runs': [{'id': f'run-{index}', 'state': 'execute', 'status': 'active', 'revision': 1,
                         'input': 'A' * 500} for index in range(200)],
               'materials': [{'id': f'note-{index}', 'digest': 'secret-digest'} for index in range(400)],
               'mapped_materials': [{'note': {'id': f'note-{index}', 'version': 1}} for index in range(400)],
               'source_catalog': [], 'entries': {}, 'connections': {}, 'plans': [], 'project_state': []}
    text = overview_text(context, '/workspace')
    assert '200 recorded; 200 active or waiting; showing 3' in text
    assert '400 workspace-store materials; 400 mapped files' in text
    assert 'run-3' not in text and 'secret-digest' not in text
    assert len(text.splitlines()) <= 70 and len(text) < 6000
    assert '120/500 characters' in text
    unknown = structured_text({'extension_field': [None, False, {'nested': '001'}], 'empty': {}})
    assert 'extension_field' in unknown and 'null' in unknown and 'false (boolean)' in unknown
    assert '"001"' in unknown and '(empty mapping)' in unknown and '```yaml' not in unknown


def test_absent_documents_do_not_imply_an_empty_project_and_description_validates():
    text = overview_text({'instance': 'mock', 'package': 'mock@1.0.0'}, '.')
    assert 'No description declared' in text and '0 project work records' in text
    assert 'empty project' not in text.lower()
    document = {'id': 'mock', 'extension': 'mock@1.0.0', 'description': 'A mock integration workflow.'}
    packages.validate(document, packages.schema('instance'), 'Instance')
    with pytest.raises(FlowError):
        packages.validate(dict(document, description=7), packages.schema('instance'), 'Instance')


def test_isolated_graph_identifies_selected_endpoint_and_direction():
    text = render_response('graph', {'ok': True, 'result': {'nodes': [], 'edges': []}},
                           {'id': 'note', 'revision': 2, 'direction': 'incoming'}, '/work')
    assert 'note@2' in text and 'incoming' in text and '0 directed edges' in text


def test_worker_project_data_views_are_bounded_and_keep_exact_source_access(project):
    engine, root, workspace, invoke = project
    narrative = '# Project rules\n\nKeep this literal example:\n```yaml\nwork: user prose example\n```\n'
    (root / 'AGENTS.md').write_text(narrative)
    config = load((root / 'instance.yaml').read_text())
    config['context_files'] = ['AGENTS.md', 'state.yaml', 'map.yaml',
                               'roadmaps/discussions.yaml', 'roadmaps/implementation.yaml']
    (root / 'instance.yaml').write_text(dump(config))
    mapped = {'format_version': 1, 'files': [
        {'path': f'notes/Note {index}.md', 'note': {'id': f'note-{index}', 'version': 2}}
        for index in range(500)]}
    map_text = dump(mapped)
    (root / 'map.yaml').write_text(map_text)
    run = engine.call('run.start', {'instance': 'portal', 'skill': 'slate-execute', 'input': 'Preserve the exact assignment.'})
    state_text = (root / 'state.yaml').read_text()
    for text in (invoke('context', 'portal', '--skill', 'slate-execute'), invoke('resume', run['id']),
                 invoke('context', 'portal', '--section', 'project')):
        assert narrative in text
        assert 'discussion-07' in text and 'review-architecture' in text
        assert 'c88a42c5-f0fd-4c52-9ca5-062339bdaf83@1' in text
        assert '500 files records captured for this response; showing 3' in text
        assert 'note-0@2' in text and 'note-499' not in text
        assert state_text not in text and map_text not in text
        assert '\nfiles:\n- path:' not in text and '\nwork:\n- id:' not in text
        assert 'Read current state:' in text and 'Read current exact source:' in text
        assert len(text) < 25000
    resumed = invoke('resume', run['id'])
    assert run['id'] in resumed and 'Preserve the exact assignment.' in resumed and '**revision:**' in resumed
    for operation, arguments in (('run.context', {'run': run['id']}),
                                 ('skill.context', {'instance': 'portal', 'skill': 'slate-execute'})):
        full = engine.call(operation, arguments)
        compact = compact_worker_context(full)
        data_sources = [item for item in compact['instance_files'] if item.get('project_data')]
        assert len(data_sources) == 4
        assert all(item['text'] not in [layer[3] for layer in instruction_report.instruction_sections(operation, compact)]
                   for item in data_sources)
        assert all(item['text'] in [layer[3] for layer in instruction_report.instruction_sections(operation, full, rendered=False)]
                   for item in data_sources)
    source = str(root / 'map.yaml')
    assert map_text in invoke('context', 'portal', '--source', source)
    full_cli = load(invoke('--full-context', 'resume', run['id']))['result']
    assert next(item['text'] for item in full_cli['instance_files'] if item['source'] == source) == map_text
    captured = compact_worker_context(engine.call('run.context', {'run': run['id']}))
    (root / 'map.yaml').write_text(dump({'format_version': 1, 'files': []}))
    historical = render_response('run.context', {'ok': True, 'result': captured}, workspace=workspace)
    assert '500 files records captured' in historical  # Never reread to render an existing response.


def test_invalid_declared_data_and_unsafe_layout_preserve_worker_instructions(project):
    engine, root, workspace, invoke = project
    run = engine.call('run.start', {'instance': 'portal', 'skill': 'slate-execute', 'input': 'Keep this assignment.'})
    broken = 'work: malformed-not-a-list\n'
    (root / 'state.yaml').write_text(broken)
    text = invoke('resume', run['id'])
    assert 'Unavailable: work must be a list' in text and broken not in text
    assert 'Keep this assignment.' in text and 'Read current exact source:' in text
    assert broken in invoke('context', 'portal', '--source', str(root / 'state.yaml'))
    config = load((root / 'instance.yaml').read_text())
    config['layout'] = 'unsafe-layout.yaml'
    (root / 'unsafe-layout.yaml').write_text(dump({'roles': {'active': {'reference': '../secret'}}}))
    (root / 'instance.yaml').write_text(dump(config))
    text = invoke('resume', run['id'])
    assert 'Keep this assignment.' in text and 'Cannot resolve project data roles' in text


def test_reports_distinguish_project_views_from_original_and_historical_sources(project):
    engine, root, workspace, invoke = project
    (workspace / 'flowkit.yaml').write_text('instruction_report: report.md\n')
    state_text = (root / 'state.yaml').read_text()
    printed = invoke('context', 'portal', '--skill', 'slate-execute')
    report = (workspace / 'report.md').read_text()
    assert state_text not in report and 'Project work snapshot' in report
    full = engine.call('skill.context', {'instance': 'portal', 'skill': 'slate-execute'})
    old = dict(full, instance_files=[{key: value for key, value in item.items() if key != 'project_data'}
                                    for item in full['instance_files']])
    assert state_text in [item[3] for item in instruction_report.instruction_sections('skill.context', old)]
    # Marking a context snapshot never suppresses an actual applicable instruction.
    as_instruction = dict(full, instructions=[{'source': str(root / 'state.yaml'), 'text': state_text}])
    assert state_text in [item[3] for item in instruction_report.instruction_sections('skill.context', as_instruction)]
    assert state_text in render_response('skill.context', {'ok': True, 'result': compact_worker_context(as_instruction)})
    raw = invoke('--full-context', 'context', 'portal', '--skill', 'slate-execute')
    assert load(raw)['result']['instance_files'][0]['text'] == state_text
    raw_report = (workspace / 'report.md').read_text()
    assert '<summary>instance_files · ' in raw_report and 'waiting_for: research-07' in raw_report
