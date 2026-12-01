from flowkit.runtime import cli

from test_v2_ownership import alpha, local_registry, register, write
from test_v2_registry import install, package


def test_default_state_response_reads_ordinary_values_and_summarizes_managed_work(alpha, tmp_path):
    registry, _ = alpha
    separate = tmp_path / 'queue'
    write(separate, 'instance.yaml', {'id': 'queue', 'extension': 'core@0.2.0',
          'resources': {'states': {'review': {'type': 'queue', 'path': 'review.yaml'}}}})
    write(separate, 'review.yaml', {
        'revision': 1,
        'pending': [{'id': 'second-pass', 'checks': ['shape', 'archive']}],
        'work': {'id': 'queue-snapshot', 'status': 'waiting'},
    })
    register(registry, separate)

    def run(*args):
        response = cli.execute('flowkit', ['--workspace', str(registry.store.root), *args])
        assert response.exit_code == 0, (response.stdout, response.stderr)
        return response

    ordinary = run('state', 'queue', '--state', 'review')
    assert 'Pending' in ordinary.stdout
    assert all(value in ordinary.stdout for value in ('second-pass', 'Checks', 'shape', 'archive', 'queue-snapshot',
                                                     'waiting'))
    assert 'work show' not in ordinary.stdout
    assert ordinary.stdout.count('revision') == 1

    assert 'Slot is available.' in run('state', 'alpha', '--state', 'mark-blue').stdout
    assignment = tmp_path / 'assignment.yaml'
    write(tmp_path, assignment.name, {'path': str(tmp_path / 'blue.txt'), 'marker': 'BLUE'})
    run('work', 'create', 'alpha', '--workflow', 'create-marker', '--skill', 'create-marker',
        '--id', 'blue-1', '--state', 'mark-blue', '--revision', '1', '--input-file', str(assignment))
    managed = run('state', 'alpha', '--state', 'mark-blue')
    assert 'Work `blue-1` · ready.' in managed.stdout
    assert 'work show alpha blue-1 --state mark-blue' in managed.stdout
    assert 'selection' not in managed.stdout
    assert 'mock-alpha@' not in managed.stdout


def test_state_exposes_declared_slot_workflows_and_creatable_types(alpha):
    registry, _ = alpha

    def run(*args, output='markdown'):
        response = cli.execute('flowkit', ['--workspace', str(registry.store.root), *args], output)
        assert response.exit_code == 0, (response.stdout, response.stderr)
        return response

    beta = run('state', 'beta-local')
    assert 'verify-blue' in beta.stdout and 'workflows `verify-marker`' in beta.stdout
    assert 'No new state types are configured.' in beta.stdout
    beta_data = run('state', 'beta-local', output='yaml').envelope['result']
    assert beta_data['state_types'] == {}
    assert {row['id']: row['workflows'] for row in beta_data['states']}['verify-green'] == ['verify-copy']

    alpha_slot = run('state', 'alpha', '--state', 'mark-blue')
    assert 'Allowed workflows — `create-marker`.' in alpha_slot.stdout
    assert 'New state types (`--new-state`)' in alpha_slot.stdout
    assert '- `marker` · workflows `create-marker`' in alpha_slot.stdout
    alpha_data = run('state', 'alpha', '--state', 'mark-blue', output='yaml').envelope['result']
    assert alpha_data['state'] == 'mark-blue' and alpha_data['workflows'] == ['create-marker']
    assert alpha_data['state_types'] == {'marker': ['create-marker']}


def test_work_show_renders_saved_fields_using_the_actual_stage_binding(local_registry, tmp_path):
    registry = local_registry
    extension = tmp_path / 'reader'
    package(extension, 'reader@1.0.0', process='process.yaml')
    write(extension, 'process.yaml', {
        'workflows': {'review': 'review.yaml'},
        'skills': {'review': {'source': 'review.md',
                              'views': {view: {'text': 'Review the task.'} for view in ('header', 'brief', 'full')}}},
    })
    write(extension, 'review.md', b'---\nname: Review\ndescription: Review a change\n---\nReview the task.\n')
    write(extension, 'review.yaml', {
        'id': 'review', 'initial': 'ready', 'binding': {'status': 'phase'},
        'transitions': {'prepare': {
            'operation': 'work.advance', 'from': 'ready', 'to': 'reviewing',
            'effects': {
                'work.prepared': 'argument.input',
                'work.submission': {'checks': ['shape', 'archive']},
                'work.feedback': {'message': 'Check exact bytes'},
                'work.status': 'review-note',
            },
        }},
    })
    install(registry, extension)
    project = tmp_path / 'project'
    write(project, 'instance.yaml', {'id': 'project', 'extension': 'reader@1.0.0', 'resources': {
        'states': {'review': {'type': 'review', 'path': 'state.yaml', 'workflows': ['review']}},
    }})
    write(project, 'state.yaml', {'revision': 1, 'work': None})
    register(registry, project)

    def run(*args, output='markdown'):
        response = cli.execute('flowkit', ['--workspace', str(registry.store.root), *args], output)
        assert response.exit_code == 0, (response.stdout, response.stderr)
        return response

    assignment = tmp_path / 'assignment.yaml'
    request = tmp_path / 'prepare.yaml'
    write(tmp_path, assignment.name, {'purpose': 'Read source'})
    write(tmp_path, request.name, {'task': {'plan': ['read', 'verify'], 'base_commit': 'abc123'}})
    run('work', 'create', 'project', '--workflow', 'review', '--skill', 'review',
        '--id', 'work-1', '--state', 'review', '--revision', '1', '--input-file', str(assignment))
    run('work', 'advance', 'project', 'work-1', 'prepare',
        '--revision', '2', '--input-file', str(request))
    shown = run('work', 'show', 'project', 'work-1')
    assert 'work-1`** · reviewing' in shown.stdout and 'Read source' in shown.stdout
    assert '### Additional saved fields' in shown.stdout
    assert all(text in shown.stdout for text in ('Prepared', 'abc123', 'verify', 'Submission', 'archive',
                                                'Feedback', 'Check exact bytes', '**Status** — review-note'))
    assert '**Phase**' not in shown.stdout and 'pkg:reader' not in shown.stdout
    assert 'work instructions project work-1 --state review' in shown.stdout

    saved = run('work', 'show', 'project', 'work-1', output='yaml').envelope['result']
    assert saved['value']['phase'] == saved['status'] == 'reviewing'
    assert 'additional' not in saved and saved['value']['prepared']['task']['base_commit'] == 'abc123'
    single = run('state', 'project', output='yaml').envelope['result']
    assert single['state'] == 'review' and 'states' not in single
