from flowkit.runtime import cli

from test_v2_ownership import alpha, local_registry, register, write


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
