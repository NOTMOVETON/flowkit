from pathlib import Path

import pytest

from flowkit.runtime.errors import FlowError
from flowkit.runtime.materials import _target_path
from flowkit.runtime.roadmaps import update_item
from flowkit.runtime.state import Snapshot
from flowkit.runtime.work import create_work as create_legacy_work
from flowkit.runtime.work import mutate_work as mutate_legacy_work
from flowkit.runtime.work_tree import (
    change_work_status, create_work, list_works, migrate_works, show_work, update_work, work_history,
)
from flowkit.runtime.yamlio import load

from test_v2_ownership import alpha as alpha
from test_v2_registry import local_registry as local_registry, register, write


def _enable_tree(registry, project):
    manifest = project / 'instance.yaml'
    config = load(manifest.read_bytes())
    config['resources']['work_tree'] = 'work/tree.yaml'
    write(project, manifest.name, config)
    register(registry, project, expected_config=registry.instance('alpha')['config_digest'])
    return config


def test_a_migration_keeps_original_state_and_survives_removal_of_the_legacy_slot(alpha, tmp_path):
    registry, project = alpha
    with registry.store.transaction():
        create_legacy_work(Snapshot(registry), 'alpha', workflow='create-marker', skill='create-marker',
                           work_id='blue-1', state_id='mark-blue', revision=1,
                           input={'path': str(tmp_path / 'blue.txt'), 'marker': 'BLUE'},
                           plan='release', item='blue', plan_revision=1)
    source = project / 'work' / 'mark-blue.yaml'
    config = _enable_tree(registry, project)
    assert show_work(Snapshot(registry), 'alpha', 'blue-1')['status'] == 'open'
    assert not (project / 'work' / 'tree.yaml').exists()
    with registry.store.transaction(), pytest.raises(FlowError) as import_required:
        update_work(Snapshot(registry), 'alpha', 'blue-1', revision=1, input={'title': 'Updated legacy work'})
    assert import_required.value.code == 'work_migration_required'
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        create_work(snapshot, 'alpha', input={'title': 'New work', 'current_state': 'Ready.'})
        original_work = mutate_legacy_work(snapshot, 'alpha', 'blue-1', operation='work.begin',
                                           revision=2, argument={})
    assert original_work['status'] == 'executing'
    original = source.read_bytes()
    assert show_work(Snapshot(registry), 'alpha', 'blue-1')['status'] == 'in_progress'
    with registry.store.transaction():
        migrated = migrate_works(Snapshot(registry), 'alpha')
    assert migrated['imported'] == ['blue-1']
    assert source.read_bytes() == original
    with registry.store.transaction():
        assert migrate_works(Snapshot(registry), 'alpha')['imported'] == []
    with registry.store.transaction(), pytest.raises(FlowError) as retired:
        mutate_legacy_work(Snapshot(registry), 'alpha', 'blue-1', operation='work.finish',
                           revision=3, argument={})
    assert retired.value.code == 'work_migrated'
    with registry.store.transaction(), pytest.raises(FlowError) as protected:
        update_item(Snapshot(registry), 'alpha', 'release', 'blue', revision=2, value={'status': 'done'})
    assert protected.value.code == 'managed_plan_item'

    del config['resources']['states']['mark-blue']
    write(project, 'instance.yaml', config)
    register(registry, project, expected_config=registry.instance('alpha')['config_digest'])
    saved = show_work(Snapshot(registry), 'alpha', 'blue-1')
    assert saved['legacy']['value'] == load(original)
    assert saved['legacy']['value']['work']['plan_item'] == {'plan': 'release', 'item': 'blue'}
    assert work_history(Snapshot(registry), 'alpha', 'blue-1')['revisions'][0]['action'] == 'migrate'

    with registry.store.transaction():
        updated = update_item(Snapshot(registry), 'alpha', 'release', 'blue', revision=2, value={'status': 'done'})
    assert updated['value']['work'] == 'blue-1'
    assert updated['value']['status'] == 'done'


def test_named_children_and_independent_roadmap_links(alpha):
    registry, project = alpha
    _enable_tree(registry, project)
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        root = create_work(snapshot, 'alpha', input={'name': 'marker', 'title': 'Marker', 'current_state': 'Ready.'})
        child = create_work(snapshot, 'alpha', parent='marker', input={
            'name': 'read-back', 'title': 'Read back', 'current_state': 'Waiting.',
        })
        update_item(snapshot, 'alpha', 'release', 'blue', revision=1, value={'work': child['id']})
    assert root['id'] != root['name']
    assert child['path'] == 'marker/read-back'

    with registry.store.transaction(), pytest.raises(FlowError) as blocked:
        change_work_status(Snapshot(registry), 'alpha', root['id'], revision=1, status='cancelled', outcome='Stop.')
    assert blocked.value.details['children'] == [child['id']]
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        update_work(snapshot, 'alpha', 'marker', revision=1, input={'title': 'Renamed marker'})
        change_work_status(snapshot, 'alpha', 'marker/read-back', revision=1, status='done', outcome='Checked.')
        update_work(snapshot, 'alpha', child['id'], revision=2, input={'title': 'Read-back check'})
        plan = update_item(snapshot, 'alpha', 'release', 'blue', revision=2, value={'status': 'done'})
    assert plan['value']['status'] == 'done'
    view = list_works(Snapshot(registry), 'alpha')['works'][0]
    assert view['title'] == 'Renamed marker'
    assert view['children'][0]['outcome'] == 'Checked.'
    assert view['children'][0]['title'] == 'Read-back check'
    assert view['status'] == 'open'

    with pytest.raises(FlowError) as protected:
        _target_path(Snapshot(registry), 'alpha', Path('work'), 'work/tree.yaml')
    assert protected.value.code == 'placement_not_allowed'
