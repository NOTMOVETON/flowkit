from pathlib import Path
import shutil

import pytest

from flowkit.runtime.contracts import Scope
from flowkit.runtime.errors import FlowError
from flowkit.runtime.resolver import Resolver
from flowkit.runtime.state import Snapshot, get_state, replace_state
from flowkit.runtime.work import create_work

from test_v2_registry import install, local_registry, register, write


FIXTURES = Path(__file__).parent / 'fixtures' / 'v2'
CORE = Path(__file__).parents[1] / 'flowkit' / 'bundled' / 'core'


@pytest.fixture
def alpha(local_registry, tmp_path):
    instances = tmp_path / 'instances'
    shutil.copytree(FIXTURES / 'instances', instances)
    for package in (CORE, FIXTURES / 'mock-beta', FIXTURES / 'mock-alpha'):
        install(local_registry, package)
    for key in ('mock-root', 'mock-branch', 'beta-mirror', 'beta-local', 'alpha'):
        register(local_registry, instances / key)
    return local_registry, instances / 'alpha'


def test_managed_state_cannot_gain_an_ordinary_writer(alpha, tmp_path):
    registry, project = alpha
    with registry.store.transaction():
        work = create_work(Snapshot(registry), 'alpha', workflow='create-marker', skill='create-marker',
                           work_id='blue-1', state_id='mark-blue', revision=1,
                           input={'path': str(tmp_path / 'blue.txt'), 'marker': 'BLUE'})
    with registry.store.transaction():
        registry.store.synchronize()
    assert work['revision'] == 2 and work['status'] == 'ready'
    state = project / 'work' / 'mark-blue.yaml'
    original = state.read_bytes()

    shadow = project / 'shadow.yaml'
    write(project, shadow.name, {'id': 'shadow', 'extension': 'core@0.2.0', 'resources': {
        'states': {'shadow': {'type': 'ordinary', 'path': 'work/./mark-blue.yaml'}},
    }})
    with pytest.raises(FlowError) as rejected:
        register(registry, shadow)
    assert rejected.value.code == 'resource_overlap'
    assert rejected.value.details['other_instance'] == 'alpha'
    assert rejected.value.details['other'] == 'states/mark-blue'
    with pytest.raises(FlowError) as missing:
        registry.instance('shadow')
    assert missing.value.code == 'unknown_instance'
    assert state.read_bytes() == original


def test_nested_dynamic_claims_preserve_independent_writes_and_connected_reads(alpha, tmp_path):
    registry, project = alpha
    with registry.store.transaction():
        dynamic = create_work(Snapshot(registry), 'alpha', workflow='create-marker', skill='create-marker',
                              work_id='blue-1', new_state='marker',
                              input={'path': str(tmp_path / 'blue.txt'), 'marker': 'BLUE'})
    with registry.store.transaction():
        registry.store.synchronize()
    assert get_state(Snapshot(registry), 'alpha', dynamic['state'])['revision'] == 1

    conflict = project / 'work/generated-markers/nested'
    write(conflict, 'instance.yaml', {'id': 'conflict', 'extension': 'core@0.2.0'})
    with pytest.raises(FlowError) as rejected:
        register(registry, conflict)
    assert rejected.value.code == 'resource_overlap'
    assert rejected.value.details['other'] == 'state_types/marker'

    separate = project / 'work' / 'separate'
    write(separate, 'instance.yaml', {'id': 'separate', 'extension': 'core@0.2.0',
          'connections': {'owner': 'alpha'}, 'resources': {
              'states': {'queue': {'type': 'queue', 'path': 'queue.yaml'}},
          }})
    write(separate, 'queue.yaml', {'revision': 1, 'pending': ['initial']})
    register(registry, separate)
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        shared = Resolver(registry).resolve('connection:owner/work/mark-blue.yaml#/revision', None,
                                            Scope('separate', 'separate'), snapshot)
        replaced = replace_state(snapshot, 'separate', 'queue', revision=1, value={'pending': ['next']})
    assert shared.value == 1 and replaced['revision'] == 2

    # A registered index is rechecked even when its configuration digest is unchanged.
    write(project, 'work/index.yaml', {'revision': 2, 'states': {
        'alias': {'type': 'marker', 'path': 'work/separate/queue.yaml', 'workflows': ['create-marker']},
    }})
    for check in (lambda: Snapshot(registry).resources('alpha'), lambda: register(registry, project)):
        with pytest.raises(FlowError) as rejected:
            check()
        assert rejected.value.code == 'resource_overlap'
        assert rejected.value.details['other'] == 'states/queue'


@pytest.mark.parametrize(('path', 'resource'), [
    ('instance.yaml', 'config'),
    ('map.yaml', 'material_map'),
    ('work/index.yaml', 'state_index'),
    ('plans/release.yaml', 'roadmaps/release'),
])
def test_static_paths_cannot_alias_registered_files(alpha, path, resource):
    registry, project = alpha
    write(project, 'extra.yaml', {'id': 'extra', 'extension': 'core@0.2.0', 'resources': {
        'states': {'queue': {'type': 'queue', 'path': path}},
    }})
    with pytest.raises(FlowError) as rejected:
        register(registry, project / 'extra.yaml')
    assert rejected.value.code == 'resource_overlap'
    assert rejected.value.details['other'] == resource


def test_resource_aliases_within_new_registration_are_rejected(local_registry, tmp_path):
    registry = local_registry
    install(registry, CORE)
    project = tmp_path / 'project'
    write(project, 'instance.yaml', {'id': 'project', 'extension': 'core@0.2.0',
          'resources': {'material_map': './instance.yaml'}})
    with pytest.raises(FlowError) as rejected:
        register(registry, project)
    assert rejected.value.code == 'resource_overlap'
    assert rejected.value.details['other'] == 'config'
